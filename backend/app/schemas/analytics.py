"""Analytics, longitudinal progress, cohort, coach-process, and alert schemas."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ProgressPoint(BaseModel):
    session_id: str
    recorded_at: datetime
    protocol_version: str
    surface: Optional[str] = None
    camera_view: Optional[str] = None
    value: Optional[float] = None
    units: str = "cm"
    uncertainty: Optional[float] = None
    quality_status: str
    comparable_to_baseline: bool
    comparison_state: str  # increased | decreased | unchanged_within_uncertainty | baseline | not_comparable | insufficient_evidence
    delta_from_previous: Optional[float] = None
    delta_from_baseline: Optional[float] = None
    non_comparable_reasons: List[str] = Field(default_factory=list)


class AthleteProgressResponse(BaseModel):
    athlete_id: str
    pseudonym_id: str
    metric_id: str
    baseline_value: Optional[float] = None
    baseline_date: Optional[date] = None
    typical_error_cm: Optional[float] = None
    cv_percent: Optional[float] = None
    swc_exploratory_cm: Optional[float] = None
    rci_latest: Optional[float] = None
    statistical_note: str
    series: List[ProgressPoint] = Field(default_factory=list)


class CohortAthleteSummary(BaseModel):
    athlete_id: str
    pseudonym_id: str
    display_name: str
    sport: str
    age_category: str
    training_age_years: Optional[float] = None
    baseline_cmj_cm: Optional[float] = None
    latest_comparable_cmj_cm: Optional[float] = None
    latest_uncertainty_cm: Optional[float] = None
    delta_from_baseline_cm: Optional[float] = None
    comparable_session_count: int
    pending_flag_count: int
    context_note: str


class CohortDashboardResponse(BaseModel):
    cohort_size: int
    small_cohort_warning: Optional[str] = None
    non_ranking_notice: str
    athletes: List[CohortAthleteSummary] = Field(default_factory=list)


class CoachProcessDashboardResponse(BaseModel):
    period_days: int
    non_ranking_notice: str
    assessment_coverage_numerator: int
    assessment_coverage_denominator: int
    assessment_coverage_rate: Optional[float] = None
    median_cadence_days: Optional[float] = None
    non_comparable_session_count: int
    median_flag_turnaround_hours: Optional[float] = None
    flag_turnaround_sample_count: int
    unresolved_flag_count: int
    session_log_completeness_rate: Optional[float] = None
    missing_log_fields_breakdown: Dict[str, int] = Field(default_factory=dict)
    override_action_breakdown: Dict[str, int] = Field(default_factory=dict)


class AlertItem(BaseModel):
    alert_type: str  # pending_review | missing_assessment | not_comparable | incomplete_log
    severity: str  # info | warning | action_required
    athlete_id: str
    pseudonym_id: str
    session_id: Optional[str] = None
    flag_id: Optional[str] = None
    message: str
    created_at: datetime
