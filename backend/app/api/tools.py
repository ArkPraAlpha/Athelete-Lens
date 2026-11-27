"""Interactive deterministic sports-science tools router (CMJ flight-time & comparability checks)."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.services.analytics import check_protocol_comparability
from cv.segmentation import compute_flight_time_jump_height_cm, estimate_timing_uncertainty_cm

router = APIRouter(prefix="/tools", tags=["tools"])


class CMJCalcRequest(BaseModel):
    flight_time_sec: float = Field(..., gt=0.1, lt=1.5)
    fps: float = Field(default=120.0, ge=24.0, le=480.0)


class CMJCalcResponse(BaseModel):
    flight_time_sec: float
    fps: float
    jump_height_cm: float
    timing_uncertainty_cm: float
    fps_quality_status: str
    note: str


class ComparabilityCheckRequest(BaseModel):
    baseline_surface: str = "indoor_track"
    current_surface: str = "indoor_track"
    camera_view: str = "side_90deg"
    camera_angle_deviation_deg: float = 0.0


class ComparabilityCheckResponse(BaseModel):
    comparable: bool
    status: str
    reasons: List[str]


@router.post("/cmj-calculator", response_model=CMJCalcResponse)
def calculate_cmj_height(req: CMJCalcRequest) -> CMJCalcResponse:
    h_cm = round(compute_flight_time_jump_height_cm(req.flight_time_sec), 2)
    unc_cm = estimate_timing_uncertainty_cm(req.flight_time_sec, req.fps)
    fps_status = "within_protocol" if req.fps >= 60.0 else "insufficient_evidence"
    note = (
        "Calculated via h = g * t^2 / 8 (g = 9.81 m/s^2) with illustrative 2-frame local timing uncertainty. "
        "Validate against an independent jump mat before clinical or selection use."
    )
    return CMJCalcResponse(
        flight_time_sec=req.flight_time_sec,
        fps=req.fps,
        jump_height_cm=h_cm,
        timing_uncertainty_cm=unc_cm,
        fps_quality_status=fps_status,
        note=note,
    )


@router.post("/comparability-check", response_model=ComparabilityCheckResponse)
def check_comparability_tool(req: ComparabilityCheckRequest) -> ComparabilityCheckResponse:
    ok, reasons = check_protocol_comparability(
        baseline_protocol="cmj_v0.1",
        baseline_meta={"surface": req.baseline_surface},
        current_protocol="cmj_v0.1",
        current_meta={
            "surface": req.current_surface,
            "camera_view": req.camera_view,
            "camera_angle_deviation_deg": req.camera_angle_deviation_deg,
        },
        current_quality_status="within_protocol",
    )
    return ComparabilityCheckResponse(
        comparable=ok,
        status="within_protocol" if ok else "not_comparable",
        reasons=reasons,
    )
