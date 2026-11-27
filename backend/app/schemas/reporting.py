"""Grounded report schemas enforcing placeholder-first binding and deterministic verification."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class ReportRequest(BaseModel):
    language: Literal["en", "hi"] = "en"
    provider_override: Optional[Literal["template", "gemini", "nvidia", "ollama"]] = None


class LLMPlaceholderDraft(BaseModel):
    """
    Contract returned by any LLM client: MUST use metric placeholders like `{cmj.height.v1}`
    and `{cmj.height.v1.direction}` rather than inventing raw numeric values or directions.
    """
    summary_template: str
    metric_commentary_templates: Dict[str, str] = Field(default_factory=dict)
    limitations_note: str
    coach_follow_up_prompt: str


class BoundMetricSummary(BaseModel):
    metric_id: str
    value: Optional[float] = None
    units: str
    uncertainty: Optional[float] = None
    quality_status: str
    direction_label: str
    formatted_display: str


class GroundedReportResponse(BaseModel):
    report_id: str
    session_id: str
    pseudonym_id: str
    language: str
    provider: str
    model_version: str
    verification_status: Literal["verified", "template_fallback"]
    verification_issues: List[str] = Field(default_factory=list)
    rendered_summary: str
    rendered_metric_notes: Dict[str, str] = Field(default_factory=dict)
    limitations_note: str
    coach_follow_up_prompt: str
    bound_metrics: List[BoundMetricSummary] = Field(default_factory=list)
    created_at: datetime
