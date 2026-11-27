"""Session, metric, flag, and coach action schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class MetricRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    metric_id: str
    value: Optional[float] = None
    units: str
    uncertainty: Optional[float] = None
    quality_status: str
    algorithm_version: str
    evidence_frames: List[int] = Field(default_factory=list)


class CoachActionCreate(BaseModel):
    action: Literal["accept", "override", "dismiss", "request_rerecord"]
    note: Optional[str] = Field(None, max_length=1000)


class CoachActionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    flag_id: str
    coach_id: str
    action: str
    note: Optional[str] = None
    created_at: datetime


class FlagRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    session_id: str
    metric_id: str
    rubric_id: str
    rubric_version: str
    result: str
    reason_codes: List[str] = Field(default_factory=list)
    evidence_frames: List[int] = Field(default_factory=list)
    coach_cue: str
    status: str
    created_at: datetime
    actions: List[CoachActionRead] = Field(default_factory=list)


class SessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    athlete_id: str
    coach_id: str
    recorded_at: datetime
    movement: str
    protocol_version: str
    status: str
    quality_status: Optional[str] = None
    quality_reasons: List[str] = Field(default_factory=list)
    capture_metadata: Dict[str, Any] = Field(default_factory=dict)
    session_log: Dict[str, Any] = Field(default_factory=dict)
    annotated_available: bool = False
    metrics: List[MetricRead] = Field(default_factory=list)
    flags: List[FlagRead] = Field(default_factory=list)
