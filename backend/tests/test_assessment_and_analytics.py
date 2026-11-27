"""Tests for versioned rubric evaluation, strict abstention, analytics stats, and ML gating."""

from __future__ import annotations

from assessment.engine import RubricEngine
from assessment.ml import check_per_athlete_anomaly
from app.services.analytics import (
    check_protocol_comparability,
    compute_cv_percent,
    compute_exploratory_swc,
    compute_rci,
    compute_typical_error,
    deterministic_direction_label,
)


def test_experimental_rubric_with_null_tolerances_refuses_judgement():
    engine = RubricEngine()
    ev = engine.evaluate_metric(
        rule_id="cmj.landing.v1",
        metric_payload={"value": 145.0, "units": "deg", "quality_status": "within_protocol", "evidence_frames": [100]},
        quality_diagnostics={"effective_fps": 120.0, "required_visibility_mean": 0.92, "interpolated_fraction": 0.0},
        session_quality_status="within_protocol",
        session_reason_codes=[],
    )
    assert ev.result == "insufficient_evidence"
    assert "experimental_rubric_tolerances_unestablished" in ev.reason_codes


def test_coach_reviewed_height_rubric_enforces_quality_gate_first():
    engine = RubricEngine()
    # Low FPS fails quality gate -> insufficient_evidence even when value is in range
    ev_low_fps = engine.evaluate_metric(
        rule_id="cmj.height.v1",
        metric_payload={"value": 32.0, "units": "cm", "uncertainty": 2.0, "quality_status": "within_protocol"},
        quality_diagnostics={"effective_fps": 30.0, "required_visibility_mean": 0.95, "interpolated_fraction": 0.0},
        session_quality_status="within_protocol",
        session_reason_codes=[],
    )
    assert ev_low_fps.result == "insufficient_evidence"
    assert ev_low_fps.metric_value is None

    # Valid capture -> within_protocol
    ev_ok = engine.evaluate_metric(
        rule_id="cmj.height.v1",
        metric_payload={"value": 32.0, "units": "cm", "uncertainty": 2.0, "quality_status": "within_protocol"},
        quality_diagnostics={"effective_fps": 120.0, "required_visibility_mean": 0.95, "interpolated_fraction": 0.02},
        session_quality_status="within_protocol",
        session_reason_codes=[],
    )
    assert ev_ok.result == "within_protocol"


def test_comparability_and_deterministic_direction():
    ok, reasons = check_protocol_comparability(
        "cmj_v0.1", {"surface": "indoor_track"},
        "cmj_v0.1", {"surface": "grass", "camera_view": "side_90deg"},
        "within_protocol",
    )
    assert not ok
    assert any("surface_mismatch" in r for r in reasons)

    assert deterministic_direction_label(33.0, 32.0, 2.0, True, "within_protocol") == "unchanged within measurement uncertainty"
    assert deterministic_direction_label(36.5, 32.0, 2.0, True, "within_protocol") == "increased"
    assert deterministic_direction_label(36.5, 32.0, 2.0, False, "not_comparable") == "not comparable"


def test_stats_and_ml_sample_gate():
    te = compute_typical_error([30.0, 31.2, 30.8, 32.1])
    assert te is not None and te > 0
    assert compute_cv_percent([30.0, 31.2, 30.8]) is not None
    assert compute_exploratory_swc([28.0, 32.0, 36.0]) is not None
    assert compute_rci(34.0, 30.0, te) is not None

    ml_res = check_per_athlete_anomaly([[30.0, 140.0], [31.0, 142.0]], [32.0, 141.0])
    assert ml_res.status == "insufficient_evidence"
