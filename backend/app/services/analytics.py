"""
Athlete development analytics (Section 10) & non-ranking coach process monitoring (Section 11).
Prioritizes same-athlete, same-protocol comparisons; emits `not_comparable` when setup differs.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from statistics import median
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from app.schemas.analytics import (
    AlertItem,
    AthleteProgressResponse,
    CoachProcessDashboardResponse,
    CohortAthleteSummary,
    CohortDashboardResponse,
    ProgressPoint,
)

REQUIRED_SESSION_LOG_FIELDS = ("surface", "camera_view", "trials_completed", "rest_interval_sec")
MAX_COMPARABLE_CAMERA_DEV_DEG = 10.0


# ---------------------------------------------------------------------------
# Pure statistical & comparability helpers (directly unit-testable)
# ---------------------------------------------------------------------------


def check_protocol_comparability(
    baseline_protocol: str,
    baseline_meta: Dict[str, Any],
    current_protocol: str,
    current_meta: Dict[str, Any],
    current_quality_status: Optional[str],
) -> Tuple[bool, List[str]]:
    """Verify whether two sessions of the SAME athlete are protocol-comparable."""
    reasons: List[str] = []
    if current_quality_status == "not_comparable":
        reasons.append("session_quality_marked_not_comparable")
    if baseline_protocol != current_protocol:
        reasons.append(f"protocol_version_mismatch:{baseline_protocol}!={current_protocol}")

    base_surface = str(baseline_meta.get("surface", "")).strip().lower()
    curr_surface = str(current_meta.get("surface", "")).strip().lower()
    if base_surface and curr_surface and base_surface != curr_surface:
        reasons.append(f"surface_mismatch:{base_surface}!={curr_surface}")

    curr_view = str(current_meta.get("camera_view", "side_90deg"))
    if curr_view != "side_90deg":
        reasons.append(f"camera_view_mismatch:{curr_view}")

    try:
        dev = abs(float(current_meta.get("camera_angle_deviation_deg", 0.0) or 0.0))
    except (TypeError, ValueError):
        dev = 0.0
    if dev > MAX_COMPARABLE_CAMERA_DEV_DEG:
        reasons.append(f"camera_angle_deviation:{dev:.1f}deg>{MAX_COMPARABLE_CAMERA_DEV_DEG:.0f}deg")

    return len(reasons) == 0, reasons


def deterministic_direction_label(
    current_value: Optional[float],
    reference_value: Optional[float],
    uncertainty: Optional[float],
    comparable: bool,
    quality_status: str,
) -> str:
    """
    Deterministic direction-of-change logic per README Section 12.
    LLMs NEVER compute this label; application code owns it.
    """
    if not comparable or quality_status == "not_comparable":
        return "not comparable"
    if current_value is None or quality_status == "insufficient_evidence":
        return "insufficient evidence"
    if reference_value is None:
        return "baseline"

    delta = current_value - reference_value
    band = max(float(uncertainty or 0.0), 1e-6)
    if abs(delta) <= band:
        return "unchanged within measurement uncertainty"
    return "increased" if delta > 0 else "decreased"


def compute_typical_error(trial_pairs_or_values: Sequence[float]) -> Optional[float]:
    """
    Estimate Typical Error (TE) from consecutive differences: TE = SD(diff) / sqrt(2).
    Requires at least 3 comparable observations.
    """
    arr = np.asarray([v for v in trial_pairs_or_values if v is not None and np.isfinite(v)], dtype=np.float64)
    if len(arr) < 3:
        return None
    diffs = np.diff(arr)
    if len(diffs) < 2:
        return None
    te = float(np.std(diffs, ddof=1) / math.sqrt(2.0))
    return round(te, 3)


def compute_cv_percent(values: Sequence[float]) -> Optional[float]:
    arr = np.asarray([v for v in values if v is not None and np.isfinite(v)], dtype=np.float64)
    if len(arr) < 2:
        return None
    mean = float(np.mean(arr))
    if abs(mean) < 1e-9:
        return None
    return round(float((np.std(arr, ddof=1) / mean) * 100.0), 2)


def compute_exploratory_swc(between_athlete_values: Sequence[float]) -> Optional[float]:
    """Exploratory SWC heuristic = 0.2 * between-athlete SD (requires >= 3 athletes)."""
    arr = np.asarray([v for v in between_athlete_values if v is not None and np.isfinite(v)], dtype=np.float64)
    if len(arr) < 3:
        return None
    return round(float(0.2 * np.std(arr, ddof=1)), 3)


def compute_rci(current_val: float, previous_val: float, typical_error: Optional[float]) -> Optional[float]:
    """
    Reliable Change Index (Jacobson-Truax style using typical error):
        RCI = (x_current - x_previous) / (sqrt(2) * TE)
    """
    if typical_error is None or typical_error <= 1e-9:
        return None
    return round(float((current_val - previous_val) / (math.sqrt(2.0) * typical_error)), 2)


# ---------------------------------------------------------------------------
# ORM-backed analytics views
# ---------------------------------------------------------------------------


def build_athlete_progress(
    athlete: Any,
    sessions: Sequence[Any],
    metric_id: str = "cmj.height.v1",
    cohort_latest_values: Optional[Sequence[float]] = None,
) -> AthleteProgressResponse:
    ordered = sorted(sessions, key=lambda s: s.recorded_at)
    series: List[ProgressPoint] = []

    baseline_session = None
    baseline_val: Optional[float] = athlete.baseline_cmj_cm
    prev_comparable_val: Optional[float] = None
    comparable_values: List[float] = []

    for sess in ordered:
        metric = next((m for m in sess.metrics if m.metric_id == metric_id), None)
        val = metric.value if metric else None
        unc = metric.uncertainty if metric else None
        units = metric.units if metric else "cm"
        q_status = metric.quality_status if metric else (sess.quality_status or "insufficient_evidence")

        if baseline_session is None and q_status != "not_comparable":
            baseline_session = sess
            if baseline_val is None and val is not None:
                baseline_val = val

        if baseline_session is None:
            comp_ok, comp_reasons = False, ["no_valid_baseline_session"]
        else:
            comp_ok, comp_reasons = check_protocol_comparability(
                baseline_protocol=baseline_session.protocol_version,
                baseline_meta=baseline_session.capture_metadata or {},
                current_protocol=sess.protocol_version,
                current_meta=sess.capture_metadata or {},
                current_quality_status=sess.quality_status,
            )

        direction = deterministic_direction_label(
            current_value=val,
            reference_value=prev_comparable_val if prev_comparable_val is not None else baseline_val,
            uncertainty=unc,
            comparable=comp_ok,
            quality_status=q_status,
        )

        delta_prev = round(val - prev_comparable_val, 2) if (comp_ok and val is not None and prev_comparable_val is not None) else None
        delta_base = round(val - baseline_val, 2) if (comp_ok and val is not None and baseline_val is not None) else None

        if comp_ok and val is not None and q_status != "insufficient_evidence":
            prev_comparable_val = val
            comparable_values.append(val)

        series.append(
            ProgressPoint(
                session_id=sess.id,
                recorded_at=sess.recorded_at,
                protocol_version=sess.protocol_version,
                surface=(sess.capture_metadata or {}).get("surface"),
                camera_view=(sess.capture_metadata or {}).get("camera_view"),
                value=val,
                units=units,
                uncertainty=unc,
                quality_status=q_status,
                comparable_to_baseline=comp_ok,
                comparison_state=direction.replace(" ", "_"),
                delta_from_previous=delta_prev,
                delta_from_baseline=delta_base,
                non_comparable_reasons=comp_reasons,
            )
        )

    te = compute_typical_error(comparable_values)
    cv = compute_cv_percent(comparable_values)
    swc = compute_exploratory_swc(cohort_latest_values or [])
    rci = (
        compute_rci(comparable_values[-1], comparable_values[-2], te)
        if len(comparable_values) >= 2 and te is not None
        else None
    )

    stat_note = (
        "Same-athlete, same-protocol series. SWC (0.2 * between-athlete SD) is exploratory in small cohorts; "
        "no trend model is fit to fewer than 10 comparable sessions."
    )
    return AthleteProgressResponse(
        athlete_id=athlete.id,
        pseudonym_id=athlete.pseudonym_id,
        metric_id=metric_id,
        baseline_value=baseline_val,
        baseline_date=athlete.baseline_date,
        typical_error_cm=te,
        cv_percent=cv,
        swc_exploratory_cm=swc,
        rci_latest=rci,
        statistical_note=stat_note,
        series=series,
    )


def build_cohort_dashboard(athletes: Sequence[Any]) -> CohortDashboardResponse:
    summaries: List[CohortAthleteSummary] = []
    for ath in athletes:
        ordered = sorted(ath.sessions, key=lambda s: s.recorded_at)
        comparable_vals: List[Tuple[float, Optional[float]]] = []
        pending_flags = 0
        for s in ordered:
            pending_flags += sum(1 for f in s.flags if f.status == "pending")
            if s.quality_status == "not_comparable":
                continue
            m = next((x for x in s.metrics if x.metric_id == "cmj.height.v1" and x.value is not None), None)
            if m is not None:
                comparable_vals.append((float(m.value), m.uncertainty))

        latest_val, latest_unc = comparable_vals[-1] if comparable_vals else (None, None)
        base = ath.baseline_cmj_cm
        delta = round(latest_val - base, 2) if (latest_val is not None and base is not None) else None
        exposure = (ath.context_metadata or {}).get("weekly_training_sessions", "n/a")
        summaries.append(
            CohortAthleteSummary(
                athlete_id=ath.id,
                pseudonym_id=ath.pseudonym_id,
                display_name=ath.display_name,
                sport=ath.sport,
                age_category=ath.age_category,
                training_age_years=ath.training_age_years,
                baseline_cmj_cm=base,
                latest_comparable_cmj_cm=latest_val,
                latest_uncertainty_cm=latest_unc,
                delta_from_baseline_cm=delta,
                comparable_session_count=len(comparable_vals),
                pending_flag_count=pending_flags,
                context_note=f"Age band {ath.age_category}; weekly sessions: {exposure}; do not infer biological maturity from age band alone.",
            )
        )

    n = len(summaries)
    small_warn = (
        f"Small cohort (n={n} < 10): descriptive context only; cross-athlete averages are suppressed."
        if n < 10
        else None
    )
    return CohortDashboardResponse(
        cohort_size=n,
        small_cohort_warning=small_warn,
        non_ranking_notice=(
            "Descriptive context view only. Athletes and coaches are NOT ranked; interpret changes "
            "against each athlete's own baseline, training exposure, and measurement uncertainty."
        ),
        athletes=summaries,
    )


def build_coach_process_dashboard(
    athletes: Sequence[Any],
    sessions: Sequence[Any],
    flags: Sequence[Any],
    period_days: int = 30,
) -> CoachProcessDashboardResponse:
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=period_days)

    eligible_ids = {a.id for a in athletes}
    recent_sessions = [
        s for s in sessions
        if s.recorded_at.replace(tzinfo=timezone.utc) >= cutoff
        if s.athlete_id in eligible_ids
    ]
    assessed_athletes = {s.athlete_id for s in recent_sessions}
    denom = len(eligible_ids)
    numer = len(assessed_athletes)
    coverage = round(numer / denom, 3) if denom > 0 else None

    # Median cadence days between comparable sessions per athlete
    cadence_gaps: List[float] = []
    non_comparable_count = 0
    by_athlete: Dict[str, List[Any]] = {}
    for s in sessions:
        if s.quality_status == "not_comparable":
            non_comparable_count += 1
            continue
        by_athlete.setdefault(s.athlete_id, []).append(s)
    for ath_sessions in by_athlete.values():
        ath_sessions.sort(key=lambda x: x.recorded_at)
        for a, b in zip(ath_sessions, ath_sessions[1:]):
            gap_days = (b.recorded_at - a.recorded_at).total_seconds() / 86400.0
            if gap_days >= 0:
                cadence_gaps.append(gap_days)
    med_cadence = round(float(median(cadence_gaps)), 1) if cadence_gaps else None

    # Flag review turnaround & action breakdown
    turnaround_hours: List[float] = []
    unresolved = 0
    action_counts: Dict[str, int] = {"accept": 0, "override": 0, "dismiss": 0, "request_rerecord": 0}
    for fl in flags:
        if fl.status == "pending":
            unresolved += 1
        if fl.actions:
            first_action = min(fl.actions, key=lambda act: act.created_at)
            hrs = (first_action.created_at - fl.created_at).total_seconds() / 3600.0
            if hrs >= 0:
                turnaround_hours.append(hrs)
            for act in fl.actions:
                action_counts[act.action] = action_counts.get(act.action, 0) + 1
    med_turnaround = round(float(median(turnaround_hours)), 2) if turnaround_hours else None

    # Session-log completeness
    total_fields = len(sessions) * len(REQUIRED_SESSION_LOG_FIELDS)
    completed_fields = 0
    missing_breakdown: Dict[str, int] = {k: 0 for k in REQUIRED_SESSION_LOG_FIELDS}
    for s in sessions:
        merged = {**(s.capture_metadata or {}), **(s.session_log or {})}
        for field_name in REQUIRED_SESSION_LOG_FIELDS:
            val = merged.get(field_name)
            if val is not None and str(val).strip() != "":
                completed_fields += 1
            else:
                missing_breakdown[field_name] += 1
    log_completeness = round(completed_fields / total_fields, 3) if total_fields > 0 else None

    return CoachProcessDashboardResponse(
        period_days=period_days,
        non_ranking_notice=(
            "Operational workflow indicators only. AthleteLens AI does NOT rank coaches or infer "
            "causal coaching effectiveness from athlete score averages."
        ),
        assessment_coverage_numerator=numer,
        assessment_coverage_denominator=denom,
        assessment_coverage_rate=coverage,
        median_cadence_days=med_cadence,
        non_comparable_session_count=non_comparable_count,
        median_flag_turnaround_hours=med_turnaround,
        flag_turnaround_sample_count=len(turnaround_hours),
        unresolved_flag_count=unresolved,
        session_log_completeness_rate=log_completeness,
        missing_log_fields_breakdown=missing_breakdown,
        override_action_breakdown=action_counts,
    )


def build_alerts(
    athletes: Sequence[Any],
    sessions: Sequence[Any],
    flags: Sequence[Any],
    missing_days_threshold: int = 21,
) -> List[AlertItem]:
    now = datetime.now(timezone.utc)
    ath_map = {a.id: a for a in athletes}
    alerts: List[AlertItem] = []

    # 1. Pending coach review flags
    for fl in flags:
        if fl.status == "pending":
            sess = next((s for s in sessions if s.id == fl.session_id), None)
            ath = ath_map.get(sess.athlete_id) if sess else None
            if ath and sess:
                alerts.append(
                    AlertItem(
                        alert_type="pending_review",
                        severity="action_required",
                        athlete_id=ath.id,
                        pseudonym_id=ath.pseudonym_id,
                        session_id=sess.id,
                        flag_id=fl.id,
                        message=f"Pending coach review for {fl.metric_id} ({fl.result}) under rubric {fl.rubric_id} v{fl.rubric_version}.",
                        created_at=fl.created_at,
                    )
                )

    # 2. Non-comparable sessions
    for s in sessions:
        if s.quality_status == "not_comparable":
            ath = ath_map.get(s.athlete_id)
            if ath:
                alerts.append(
                    AlertItem(
                        alert_type="not_comparable",
                        severity="warning",
                        athlete_id=ath.id,
                        pseudonym_id=ath.pseudonym_id,
                        session_id=s.id,
                        message=f"Session {s.id[:8]} marked not_comparable ({', '.join(s.quality_reasons or ['protocol mismatch'])}).",
                        created_at=s.recorded_at,
                    )
                )

    # 3. Missing recent assessment
    cutoff = now - timedelta(days=missing_days_threshold)
    for ath in athletes:
        ath_sessions = [s for s in sessions if s.athlete_id == ath.id]
        if not ath_sessions:
            alerts.append(
                AlertItem(
                    alert_type="missing_assessment",
                    severity="info",
                    athlete_id=ath.id,
                    pseudonym_id=ath.pseudonym_id,
                    message=f"No CMJ assessment recorded yet for {ath.pseudonym_id}.",
                    created_at=ath.created_at,
                )
            )
        else:
            latest = max(ath_sessions, key=lambda s: s.recorded_at)
            if latest.recorded_at.replace(tzinfo=timezone.utc) < cutoff:
                alerts.append(
                    AlertItem(
                        alert_type="missing_assessment",
                        severity="info",
                        athlete_id=ath.id,
                        pseudonym_id=ath.pseudonym_id,
                        session_id=latest.id,
                        message=f"No assessment in the last {missing_days_threshold} days for {ath.pseudonym_id}.",
                        created_at=latest.recorded_at,
                    )
                )

    return sorted(alerts, key=lambda a: a.created_at, reverse=True)
