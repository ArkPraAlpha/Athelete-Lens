"""CMJ phase segmentation, dual-cue takeoff/landing detection, and flight-time jump height."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

import numpy as np

from cv.geometry import angle_2d_deg, trunk_inclination_deg
from cv.pose import LANDMARK_INDEX

GRAVITY_M_S2 = 9.81


@dataclass
class CMJEvents:
    descent_start_frame: Optional[int]
    nadir_frame: Optional[int]
    takeoff_frame: Optional[int]
    landing_frame: Optional[int]
    flight_time_sec: Optional[float]
    descent_time_sec: Optional[float]
    propulsion_time_sec: Optional[float]
    event_disagreement_frames: int
    events_reliable: bool


def compute_flight_time_jump_height_cm(flight_time_sec: float, g: float = GRAVITY_M_S2) -> float:
    """Compute CMJ jump height in cm from flight time t: h = g * t^2 / 8."""
    if flight_time_sec <= 0 or not np.isfinite(flight_time_sec):
        return float("nan")
    h_meters = (g * (flight_time_sec ** 2)) / 8.0
    return float(h_meters * 100.0)


def estimate_timing_uncertainty_cm(
    flight_time_sec: float,
    fps: float,
    frame_error_frames: float = 2.0,
    g: float = GRAVITY_M_S2,
) -> float:
    """
    Illustrative local timing uncertainty approximation from README Section 7.2:
        delta_h ~= (g * t / 4) * delta_t
    Returned in centimeters.
    """
    if flight_time_sec <= 0 or fps <= 0:
        return float("nan")
    delta_t = frame_error_frames / fps
    delta_h_m = (g * flight_time_sec / 4.0) * delta_t
    return round(float(delta_h_m * 100.0), 2)


def detect_cmj_events(
    landmarks_px: np.ndarray,
    timestamps_ms: np.ndarray,
    max_disagreement_frames: int = 4,
) -> CMJEvents:
    """
    Dual-cue CMJ event detector:
      Cue A: Ankle/heel vertical elevation above quiet-stance baseline.
      Cue B: Hip vertical velocity zero-crossing / peak upward-downward inflection.
    If Cue A and Cue B disagree beyond `max_disagreement_frames`, marks events unreliable
    so quality gates can abstain rather than guess.
    """
    t_len = len(landmarks_px)
    if t_len < 15:
        return CMJEvents(None, None, None, None, None, None, None, 999, False)

    t_sec = (timestamps_ms - timestamps_ms[0]) / 1000.0

    # Average left/right ankles and hips in pixel space (y increases downward)
    l_ak, r_ak = LANDMARK_INDEX["left_ankle"], LANDMARK_INDEX["right_ankle"]
    l_hp, r_hp = LANDMARK_INDEX["left_hip"], LANDMARK_INDEX["right_hip"]

    ankle_y = np.nanmean(np.stack([landmarks_px[:, l_ak, 1], landmarks_px[:, r_ak, 1]], axis=1), axis=1)
    hip_y = np.nanmean(np.stack([landmarks_px[:, l_hp, 1], landmarks_px[:, r_hp, 1]], axis=1), axis=1)

    if np.isnan(ankle_y).mean() > 0.25 or np.isnan(hip_y).mean() > 0.25:
        return CMJEvents(None, None, None, None, None, None, None, 999, False)

    # Baseline quiet stance from first 12% of clip
    quiet_end = max(5, int(0.12 * t_len))
    ankle_baseline = float(np.nanmedian(ankle_y[:quiet_end]))
    hip_baseline = float(np.nanmedian(hip_y[:quiet_end]))

    # Lift above ground is positive when y < baseline
    ankle_lift = ankle_baseline - ankle_y
    peak_lift = float(np.nanmax(ankle_lift))
    if not np.isfinite(peak_lift) or peak_lift < 8.0:  # < 8 px lift = no detectable jump
        return CMJEvents(None, None, None, None, None, None, None, 999, False)

    # Cue A: threshold crossing at 12% of peak ankle lift
    thresh = max(4.0, 0.12 * peak_lift)
    peak_idx = int(np.nanargmax(ankle_lift))
    airborne_a = np.where(ankle_lift >= thresh)[0]
    # Pick contiguous airborne block containing peak_idx
    takeoff_a = peak_idx
    while takeoff_a > 0 and ankle_lift[takeoff_a - 1] >= thresh:
        takeoff_a -= 1
    landing_a = peak_idx
    while landing_a < t_len - 1 and ankle_lift[landing_a + 1] >= thresh:
        landing_a += 1

    # Cue B: Hip lift above quiet-stance hip baseline (independent of ankle marker)
    hip_lift = hip_baseline - hip_y
    hip_peak = float(np.nanmax(hip_lift))
    hip_thresh = max(4.0, 0.12 * max(hip_peak, 1.0))
    hip_peak_idx = int(np.nanargmax(hip_lift))
    takeoff_b = hip_peak_idx
    while takeoff_b > 0 and hip_lift[takeoff_b - 1] >= hip_thresh:
        takeoff_b -= 1
    landing_b = hip_peak_idx
    while landing_b < t_len - 1 and hip_lift[landing_b + 1] >= hip_thresh:
        landing_b += 1

    disagreement = max(abs(takeoff_a - takeoff_b), abs(landing_a - landing_b))
    reliable = disagreement <= max_disagreement_frames and landing_a > takeoff_a + 2

    # Nadir = maximum hip_y (lowest body position) prior to takeoff
    search_slice = hip_y[: max(takeoff_a, 1)]
    nadir_frame = int(np.nanargmax(search_slice)) if len(search_slice) > 0 and np.any(np.isfinite(search_slice)) else None

    # Descent start = last frame before nadir where hip_y was within 3 px of baseline
    descent_start = None
    if nadir_frame is not None and nadir_frame > 1:
        before_nadir = np.where(hip_y[:nadir_frame] <= hip_baseline + 3.0)[0]
        descent_start = int(before_nadir[-1]) if len(before_nadir) > 0 else 0

    flight_time = float(t_sec[landing_a] - t_sec[takeoff_a]) if landing_a > takeoff_a else None
    descent_time = (
        float(t_sec[nadir_frame] - t_sec[descent_start])
        if nadir_frame is not None and descent_start is not None and nadir_frame > descent_start
        else None
    )
    propulsion_time = (
        float(t_sec[takeoff_a] - t_sec[nadir_frame])
        if nadir_frame is not None and takeoff_a > nadir_frame
        else None
    )

    return CMJEvents(
        descent_start_frame=descent_start,
        nadir_frame=nadir_frame,
        takeoff_frame=takeoff_a,
        landing_frame=landing_a,
        flight_time_sec=round(flight_time, 4) if flight_time is not None else None,
        descent_time_sec=round(descent_time, 4) if descent_time is not None else None,
        propulsion_time_sec=round(propulsion_time, 4) if propulsion_time is not None else None,
        event_disagreement_frames=int(disagreement),
        events_reliable=bool(reliable),
    )


def compute_cmj_candidate_metrics(
    landmarks_px: np.ndarray,
    events: CMJEvents,
    effective_fps: float,
) -> Dict[str, Dict[str, object]]:
    """Compute the Section 7.3 candidate CMJ metric set from pixel-space landmarks and events."""
    l_sh, l_hp, l_kn, l_ak = (
        LANDMARK_INDEX["left_shoulder"],
        LANDMARK_INDEX["left_hip"],
        LANDMARK_INDEX["left_knee"],
        LANDMARK_INDEX["left_ankle"],
    )

    metrics: Dict[str, Dict[str, object]] = {}

    # 1. Primary validation metric: cmj.height.v1
    if events.flight_time_sec is not None and events.events_reliable:
        height_cm = round(compute_flight_time_jump_height_cm(events.flight_time_sec), 2)
        unc_cm = estimate_timing_uncertainty_cm(events.flight_time_sec, max(effective_fps, 1.0))
        metrics["cmj.height.v1"] = {
            "value": height_cm,
            "units": "cm",
            "uncertainty": unc_cm,
            "evidence_frames": [f for f in [events.takeoff_frame, events.landing_frame] if f is not None],
        }

    # 2. Exploratory: cmj.depth.v1 (min knee angle during descent)
    if events.nadir_frame is not None:
        start = events.descent_start_frame or 0
        end = min(len(landmarks_px) - 1, (events.takeoff_frame or events.nadir_frame) + 1)
        angles = [
            angle_2d_deg(landmarks_px[i, l_hp], landmarks_px[i, l_kn], landmarks_px[i, l_ak])
            for i in range(start, max(start + 1, end))
        ]
        valid_angles = [a for a in angles if np.isfinite(a)]
        if valid_angles:
            min_idx = start + int(np.argmin([a if np.isfinite(a) else 999.0 for a in angles]))
            metrics["cmj.depth.v1"] = {
                "value": round(float(min(valid_angles)), 1),
                "units": "deg",
                "uncertainty": None,
                "evidence_frames": [min_idx],
            }

        # 3. Exploratory: cmj.trunk.v1 (trunk inclination at lowest point)
        trunk_deg = trunk_inclination_deg(
            landmarks_px[events.nadir_frame, l_sh],
            landmarks_px[events.nadir_frame, l_hp],
        )
        if np.isfinite(trunk_deg):
            metrics["cmj.trunk.v1"] = {
                "value": round(float(trunk_deg), 1),
                "units": "deg",
                "uncertainty": None,
                "evidence_frames": [events.nadir_frame],
            }

    # 4. Exploratory: cmj.landing.v1 (landing knee flexion at first ground contact)
    if events.landing_frame is not None:
        land_deg = angle_2d_deg(
            landmarks_px[events.landing_frame, l_hp],
            landmarks_px[events.landing_frame, l_kn],
            landmarks_px[events.landing_frame, l_ak],
        )
        if np.isfinite(land_deg):
            metrics["cmj.landing.v1"] = {
                "value": round(float(land_deg), 1),
                "units": "deg",
                "uncertainty": None,
                "evidence_frames": [events.landing_frame],
            }

    # 5. Exploratory: cmj.timing.v1 (descent + propulsion duration in seconds)
    if events.descent_time_sec is not None and events.propulsion_time_sec is not None:
        metrics["cmj.timing.v1"] = {
            "value": round(events.descent_time_sec + events.propulsion_time_sec, 3),
            "units": "s",
            "uncertainty": None,
            "evidence_frames": [
                f for f in [events.descent_start_frame, events.nadir_frame, events.takeoff_frame] if f is not None
            ],
        }

    return metrics
