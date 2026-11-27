"""Versioned YAML/JSON rubric engine enforcing quality gates and strict abstention."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml


VALID_OUTPUT_STATES = {
    "within_protocol",
    "review_indicated",
    "insufficient_evidence",
    "not_comparable",
}


@dataclass
class RubricDefinition:
    rule_id: str
    version: str
    sport: str
    movement: str
    phase: str
    required_landmarks: List[str]
    required_view: str
    metric_name: str
    metric_definition: str
    units: str
    reference_source: str
    reference_population: str
    status: str  # experimental | research_supported | coach_reviewed
    tolerance_lower: Optional[float]
    tolerance_upper: Optional[float]
    measurement_uncertainty: Optional[float]
    quality_gate: Dict[str, Any]
    output_states: List[str]
    coach_cue: str
    reviewed_by: Optional[str]
    reviewed_at: Optional[str] = None
    raw: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_evaluable_for_judgement(self) -> bool:
        """
        Per README Section 8: Null tolerances must NEVER be replaced with invented values.
        The engine must not emit a movement judgement until required references, reviewer
        approval, and tolerances are established.
        """
        has_review = self.status in {"coach_reviewed", "research_supported"} and bool(self.reviewed_by)
        has_bounds = self.tolerance_lower is not None or self.tolerance_upper is not None
        return has_review and has_bounds


@dataclass
class RubricEvaluation:
    rule_id: str
    rubric_version: str
    rubric_status: str
    metric_value: Optional[float]
    units: str
    uncertainty: Optional[float]
    result: str  # within_protocol | review_indicated | insufficient_evidence | not_comparable
    reason_codes: List[str] = field(default_factory=list)
    evidence_frames: List[int] = field(default_factory=list)
    coach_cue: str = ""
    reference_source: str = ""
    reviewed_by: Optional[str] = None
    requires_flag: bool = False


class RubricEngine:
    """Loads versioned YAML rubrics and evaluates quality-gated metrics without fabricating thresholds."""

    def __init__(self, rubrics_dir: Optional[str | Path] = None) -> None:
        default_dir = Path(__file__).resolve().parent / "rubrics"
        self.rubrics_dir = Path(rubrics_dir) if rubrics_dir else default_dir
        self._rubrics: Dict[str, RubricDefinition] = {}
        self.reload()

    def reload(self) -> None:
        self._rubrics.clear()
        if not self.rubrics_dir.exists():
            return
        for path in sorted(self.rubrics_dir.glob("*.y*ml")):
            with path.open("r", encoding="utf-8") as fh:
                data = yaml.safe_load(fh) or {}
            rubric = self._parse_rubric(data)
            self._rubrics[rubric.rule_id] = rubric

    @staticmethod
    def _parse_rubric(data: Dict[str, Any]) -> RubricDefinition:
        metric = data.get("metric", {})
        ref = data.get("reference", {})
        tol = data.get("tolerance", {})
        return RubricDefinition(
            rule_id=str(data["rule_id"]),
            version=str(data.get("version", "1.0.0")),
            sport=str(data.get("sport", "")),
            movement=str(data.get("movement", "")),
            phase=str(data.get("phase", "")),
            required_landmarks=list(data.get("required_landmarks", [])),
            required_view=str(data.get("required_view", "side_90deg")),
            metric_name=str(metric.get("name", "")),
            metric_definition=str(metric.get("definition", "")),
            units=str(metric.get("units", "")),
            reference_source=str(ref.get("source", "")),
            reference_population=str(ref.get("population", "")),
            status=str(ref.get("status", "experimental")),
            tolerance_lower=tol.get("lower"),
            tolerance_upper=tol.get("upper"),
            measurement_uncertainty=tol.get("measurement_uncertainty"),
            quality_gate=dict(data.get("quality_gate", {})),
            output_states=list(data.get("output_states", ["within_protocol", "review_indicated", "insufficient_evidence"])),
            coach_cue=str(data.get("coach_cue", "")),
            reviewed_by=data.get("reviewed_by"),
            reviewed_at=data.get("reviewed_at"),
            raw=data,
        )

    def list_rubrics(self) -> List[RubricDefinition]:
        return list(self._rubrics.values())

    def get_rubric(self, rule_id: str) -> Optional[RubricDefinition]:
        return self._rubrics.get(rule_id)

    def evaluate_metric(
        self,
        rule_id: str,
        metric_payload: Optional[Dict[str, Any]],
        quality_diagnostics: Dict[str, Any],
        session_quality_status: str,
        session_reason_codes: List[str],
    ) -> RubricEvaluation:
        rubric = self._rubrics.get(rule_id)
        if rubric is None:
            raise KeyError(f"Unknown rubric rule_id: {rule_id}")

        value = metric_payload.get("value") if metric_payload else None
        uncertainty = metric_payload.get("uncertainty") if metric_payload else rubric.measurement_uncertainty
        evidence_frames = list(metric_payload.get("evidence_frames", [])) if metric_payload else []

        # 1. Enforce session-level camera/protocol comparability first
        if session_quality_status == "not_comparable":
            return RubricEvaluation(
                rule_id=rubric.rule_id,
                rubric_version=rubric.version,
                rubric_status=rubric.status,
                metric_value=value,
                units=rubric.units,
                uncertainty=uncertainty,
                result="not_comparable",
                reason_codes=list(session_reason_codes),
                evidence_frames=evidence_frames,
                coach_cue="Capture conditions do not match protocol; re-record under standardized setup before comparing.",
                reference_source=rubric.reference_source,
                reviewed_by=rubric.reviewed_by,
                requires_flag=True,
            )

        # 2. Enforce per-rubric quality gates BEFORE any assessment
        gate_failures: List[str] = []
        qg = rubric.quality_gate
        fps = quality_diagnostics.get("effective_fps")
        if qg.get("min_fps") is not None and fps is not None and float(fps) < float(qg["min_fps"]):
            gate_failures.append(f"rubric_gate_low_fps:{fps}<{qg['min_fps']}")
        vis = quality_diagnostics.get("required_visibility_mean")
        if qg.get("min_visibility") is not None and vis is not None and float(vis) < float(qg["min_visibility"]):
            gate_failures.append(f"rubric_gate_low_visibility:{vis}<{qg['min_visibility']}")
        interp = quality_diagnostics.get("interpolated_fraction")
        if (
            qg.get("max_interpolated_fraction") is not None
            and interp is not None
            and float(interp) > float(qg["max_interpolated_fraction"])
        ):
            gate_failures.append(f"rubric_gate_high_interpolation:{interp}>{qg['max_interpolated_fraction']}")
        max_bcv = qg.get("max_bone_length_cv")
        obs_bcv = max(
            quality_diagnostics.get("thigh_bone_cv") or 0.0,
            quality_diagnostics.get("shank_bone_cv") or 0.0,
        )
        if max_bcv is not None and obs_bcv > float(max_bcv):
            gate_failures.append(f"rubric_gate_bone_length_cv:{obs_bcv:.3f}>{max_bcv}")

        if value is None or (metric_payload and metric_payload.get("quality_status") == "insufficient_evidence") or gate_failures:
            reasons = list(dict.fromkeys(session_reason_codes + gate_failures))
            if value is None and not reasons:
                reasons.append("metric_value_unavailable")
            return RubricEvaluation(
                rule_id=rubric.rule_id,
                rubric_version=rubric.version,
                rubric_status=rubric.status,
                metric_value=None,
                units=rubric.units,
                uncertainty=None,
                result="insufficient_evidence",
                reason_codes=reasons,
                evidence_frames=evidence_frames,
                coach_cue="Insufficient evidence to assess this metric; review recording quality or re-record.",
                reference_source=rubric.reference_source,
                reviewed_by=rubric.reviewed_by,
                requires_flag=True,
            )

        # 3. Guardrail: refuse to evaluate judgements on experimental/unreviewed rubrics with null tolerances
        if not rubric.is_evaluable_for_judgement:
            return RubricEvaluation(
                rule_id=rubric.rule_id,
                rubric_version=rubric.version,
                rubric_status=rubric.status,
                metric_value=float(value),
                units=rubric.units,
                uncertainty=uncertainty,
                result="insufficient_evidence",
                reason_codes=["experimental_rubric_tolerances_unestablished"],
                evidence_frames=evidence_frames,
                coach_cue=rubric.coach_cue,
                reference_source=rubric.reference_source,
                reviewed_by=rubric.reviewed_by,
                requires_flag=False,
            )

        # 4. Evaluate reviewed tolerances with uncertainty awareness
        val = float(value)
        unc = float(uncertainty or rubric.measurement_uncertainty or 0.0)
        reasons = []
        out_of_bounds = False
        if rubric.tolerance_lower is not None and (val + unc) < float(rubric.tolerance_lower):
            out_of_bounds = True
            reasons.append(f"below_protocol_lower_bound:{val:.2f}<{rubric.tolerance_lower}")
        if rubric.tolerance_upper is not None and (val - unc) > float(rubric.tolerance_upper):
            out_of_bounds = True
            reasons.append(f"above_protocol_upper_bound:{val:.2f}>{rubric.tolerance_upper}")

        if out_of_bounds:
            return RubricEvaluation(
                rule_id=rubric.rule_id,
                rubric_version=rubric.version,
                rubric_status=rubric.status,
                metric_value=val,
                units=rubric.units,
                uncertainty=unc,
                result="review_indicated",
                reason_codes=reasons,
                evidence_frames=evidence_frames,
                coach_cue=rubric.coach_cue,
                reference_source=rubric.reference_source,
                reviewed_by=rubric.reviewed_by,
                requires_flag=True,
            )

        return RubricEvaluation(
            rule_id=rubric.rule_id,
            rubric_version=rubric.version,
            rubric_status=rubric.status,
            metric_value=val,
            units=rubric.units,
            uncertainty=unc,
            result="within_protocol",
            reason_codes=[],
            evidence_frames=evidence_frames,
            coach_cue=rubric.coach_cue,
            reference_source=rubric.reference_source,
            reviewed_by=rubric.reviewed_by,
            requires_flag=False,
        )
