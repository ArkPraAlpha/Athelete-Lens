"""Unit & pipeline tests for pixel-space geometry, CMJ flight-time math, and Section 9 quality gates."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from cv.geometry import angle_2d_deg, normalized_to_pixel
from cv.pipeline import run_cmj_pipeline
from cv.segmentation import compute_flight_time_jump_height_cm, estimate_timing_uncertainty_cm


def test_pixel_space_conversion_prevents_aspect_ratio_distortion():
    # A 45-deg diagonal angle in pixel space (1920x1080) distorts to ~60.6 deg in normalized coords
    pts_norm = np.array([[0.5 + 100 / 1920, 0.5], [0.5, 0.5], [0.5 + 100 / 1920, 0.5 + 100 / 1080]])
    pts_px = normalized_to_pixel(pts_norm, frame_width=1920, frame_height=1080)
    ang_px = angle_2d_deg(pts_px[0], pts_px[1], pts_px[2])
    ang_norm = angle_2d_deg(pts_norm[0], pts_norm[1], pts_norm[2])
    assert abs(ang_px - 45.0) < 1e-6
    assert abs(ang_norm - 45.0) > 10.0  # proves why pixel conversion is mandatory


def test_angle_handles_nan_and_zero_length():
    assert math.isnan(angle_2d_deg(np.array([np.nan, 0.0]), np.array([0.0, 0.0]), np.array([1.0, 0.0])))
    assert math.isnan(angle_2d_deg(np.array([5.0, 5.0]), np.array([5.0, 5.0]), np.array([10.0, 5.0])))


def test_flight_time_jump_height_and_uncertainty():
    # t = 0.50 s -> h = 9.81 * 0.25 / 8 = 0.3065625 m = 30.66 cm
    h = compute_flight_time_jump_height_cm(0.50)
    assert abs(h - 30.65625) < 1e-4
    # 60 fps vs 120 fps illustrative 2-frame timing uncertainty (README Section 7.2)
    u60 = estimate_timing_uncertainty_cm(0.50, fps=60.0)
    u120 = estimate_timing_uncertainty_cm(0.50, fps=120.0)
    assert abs(u60 - 4.09) < 0.05
    assert abs(u120 - 2.04) < 0.05


def test_cmj_pipeline_within_protocol_and_camera_deviation(synthetic_video: Path, tmp_path: Path):
    # 0 deg deviation -> within_protocol
    res_ok = run_cmj_pipeline(
        video_path=synthetic_video,
        output_dir=tmp_path / "run_0deg",
        protocol_metadata={"camera_view": "side_90deg", "camera_angle_deviation_deg": 0.0},
        allow_pose_fallback=True,
    )
    assert res_ok.quality.status == "within_protocol"
    assert res_ok.metrics["cmj.height.v1"]["value"] is not None
    assert Path(str(res_ok.annotated_video_path)).is_file()

    # 20 deg deviation -> not_comparable (README Section 9 camera sensitivity test)
    res_dev = run_cmj_pipeline(
        video_path=synthetic_video,
        output_dir=tmp_path / "run_20deg",
        protocol_metadata={"camera_view": "side_90deg", "camera_angle_deviation_deg": 20.0},
        allow_pose_fallback=True,
    )
    assert res_dev.quality.status == "not_comparable"
    assert any("camera_mismatch" in r for r in res_dev.quality.reason_codes)
