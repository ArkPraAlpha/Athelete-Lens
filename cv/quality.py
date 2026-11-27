"""Section 9 quality gates and recording integrity checks."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np

from cv.geometry import bone_length_cv
from cv.pose import LANDMARK_INDEX
from cv.segmentation import CMJEvents
from cv.signals import SignalCleanReport
from cv.video import VideoProbe


@dataclass
class QualityGateReport:
    passed: bool
    status: str  # within_protocol | insufficient_evidence | not_comparable
    reason_codes: List[str] = field(default_factory=list)
    metrics_suppressed: List[str] = field(default_factory=list)
    diagnostics: Dict[str, object] = field(default_factory=dict)


def evaluate_quality_gates(
    probe: VideoProbe,
    landmarks_norm: np.ndarray,
    landmarks_px: np.ndarray,
    visibility: np.ndarray,
    clean_report: SignalCleanReport,
    events: CMJEvents,
    person_count_max: int,
    protocol_metadata: Dict[str, object],
    min_visibility: float = 0.6,
    max_interpolated_fraction: float = 0.15,
    max_bone_length_cv: float = 0.15,
    max_jitter_px: float = 28.0,
    min_fps: float = 60.0,
    max_camera_angle_deviation_deg: float = 10.0,
) -> QualityGateReport:
    """
    Run recording integrity and tracking quality checks BEFORE any rubric evaluation.
    Failed checks suppress affected metrics and emit explicit reason codes.
    """
    reasons: List[str] = []
    suppressed: List[str] = []

    # 1. FPS and timestamp integrity
    if probe.effective_fps < min_fps:
        reasons.append(f"low_fps:{probe.effective_fps:.1f}<{min_fps:.0f}")
        suppressed.extend(["cmj.height.v1", "cmj.timing.v1"])
    if probe.non_monotonic_count > 0:
        reasons.append(f"non_monotonic_timestamps:{probe.non_monotonic_count}")
        suppressed.append("cmj.height.v1")
    if probe.is_vfr:
        reasons.append("variable_frame_rate_detected")

    # 2. Occlusion / multiple people
    if person_count_max > 1:
        reasons.append(f"multiple_people_detected:{person_count_max}")
        suppressed.extend(["cmj.height.v1", "cmj.depth.v1", "cmj.trunk.v1", "cmj.landing.v1"])

    # 3. Required lower-body landmark visibility
    required_ids = [
        LANDMARK_INDEX["left_shoulder"],
        LANDMARK_INDEX["left_hip"],
        LANDMARK_INDEX["left_knee"],
        LANDMARK_INDEX["left_ankle"],
    ]
    req_vis_mean = float(np.nanmean(visibility[:, required_ids])) if visibility.size else 0.0
    if req_vis_mean < min_visibility:
        reasons.append(f"low_landmark_visibility:{req_vis_mean:.2f}<{min_visibility:.2f}")
        suppressed.extend(["cmj.height.v1", "cmj.depth.v1", "cmj.trunk.v1", "cmj.landing.v1"])

    # 4. Framing / athlete outside frame
    finite_norm = landmarks_norm[:, required_ids, :]
    valid_coords = finite_norm[np.isfinite(finite_norm)]
    out_of_frame = bool(len(valid_coords) > 0 and (np.min(valid_coords) < 0.01 or np.max(valid_coords) > 0.99))
    if out_of_frame:
        reasons.append("athlete_outside_frame")
        suppressed.extend(["cmj.height.v1", "cmj.depth.v1", "cmj.landing.v1"])

    # 5. Excessive interpolation
    if clean_report.interpolated_fraction > max_interpolated_fraction:
        reasons.append(
            f"excessive_interpolation:{clean_report.interpolated_fraction:.2f}>{max_interpolated_fraction:.2f}"
        )
        suppressed.extend(["cmj.height.v1", "cmj.depth.v1", "cmj.landing.v1"])

    # 6. Temporal jitter (median frame-to-frame second difference on hip/ankle)
    hip_seq = landmarks_px[:, LANDMARK_INDEX["left_hip"], :]
    if len(hip_seq) >= 4:
        accel = np.linalg.norm(np.diff(hip_seq, n=2, axis=0), axis=1)
        finite_accel = accel[np.isfinite(accel)]
        jitter_px = float(np.percentile(finite_accel, 95)) if len(finite_accel) > 0 else 0.0
    else:
        jitter_px = 0.0
    if jitter_px > max_jitter_px:
        reasons.append(f"temporal_jitter:{jitter_px:.1f}px>{max_jitter_px:.1f}px")
        suppressed.extend(["cmj.depth.v1", "cmj.landing.v1"])

    # 7. Bone-length consistency (thigh & shank pixel length CV)
    thigh_cv = bone_length_cv(
        landmarks_px[:, LANDMARK_INDEX["left_hip"], :],
        landmarks_px[:, LANDMARK_INDEX["left_knee"], :],
    )
    shank_cv = bone_length_cv(
        landmarks_px[:, LANDMARK_INDEX["left_knee"], :],
        landmarks_px[:, LANDMARK_INDEX["left_ankle"], :],
    )
    max_seg_cv = float(np.nanmax([thigh_cv, shank_cv])) if np.any(np.isfinite([thigh_cv, shank_cv])) else 0.0
    if np.isfinite(max_seg_cv) and max_seg_cv > max_bone_length_cv:
        reasons.append(f"bone_length_inconsistency:{max_seg_cv:.3f}>{max_bone_length_cv:.2f}")
        suppressed.extend(["cmj.depth.v1", "cmj.landing.v1", "cmj.trunk.v1"])

    # 8. Left/right swap discontinuity (sudden jump in left-right ankle x-sign with large magnitude)
    l_ak_x = landmarks_px[:, LANDMARK_INDEX["left_ankle"], 0]
    r_ak_x = landmarks_px[:, LANDMARK_INDEX["right_ankle"], 0]
    dx_lr = l_ak_x - r_ak_x
    if len(dx_lr) >= 3:
        sign_flips = int(np.sum((np.diff(np.sign(dx_lr)) != 0) & (np.abs(np.diff(dx_lr)) > 35.0)))
    else:
        sign_flips = 0
    if sign_flips > 0:
        reasons.append(f"left_right_swap_detected:{sign_flips}")
        suppressed.extend(["cmj.depth.v1", "cmj.landing.v1"])

    # 9. Takeoff/landing event-detector agreement
    if not events.events_reliable:
        reasons.append(f"event_detector_disagreement:{events.event_disagreement_frames}_frames")
        suppressed.extend(["cmj.height.v1", "cmj.timing.v1", "cmj.landing.v1"])

    # 10. Camera view / angle deviation protocol check (0/10/20 degree sensitivity)
    camera_view = str(protocol_metadata.get("camera_view", "side_90deg"))
    angle_dev_raw = protocol_metadata.get("camera_angle_deviation_deg", 0.0)
    try:
        angle_dev = abs(float(angle_dev_raw or 0.0))
    except (TypeError, ValueError):
        angle_dev = 0.0

    camera_mismatch = camera_view != "side_90deg" or angle_dev > max_camera_angle_deviation_deg
    if camera_mismatch:
        reasons.append(f"camera_mismatch:view={camera_view},dev={angle_dev:.1f}deg")

    suppressed_unique = sorted(set(suppressed))
    if camera_mismatch:
        status = "not_comparable"
        passed = False
    elif suppressed_unique:
        status = "insufficient_evidence"
        passed = False
    else:
        status = "within_protocol"
        passed = True

    return QualityGateReport(
        passed=passed,
        status=status,
        reason_codes=reasons,
        metrics_suppressed=suppressed_unique,
        diagnostics={
            "effective_fps": probe.effective_fps,
            "nominal_fps": probe.nominal_fps,
            "is_vfr": probe.is_vfr,
            "required_visibility_mean": round(req_vis_mean, 3),
            "interpolated_fraction": clean_report.interpolated_fraction,
            "jitter_p95_px": round(jitter_px, 2),
            "thigh_bone_cv": round(thigh_cv, 4) if np.isfinite(thigh_cv) else None,
            "shank_bone_cv": round(shank_cv, 4) if np.isfinite(shank_cv) else None,
            "event_disagreement_frames": events.event_disagreement_frames,
            "camera_angle_deviation_deg": angle_dev,
            "person_count_max": person_count_max,
        },
    )
