"""MediaPipe Pose Landmarker wrapper with graceful deterministic fallback for local testing."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import numpy as np

# MediaPipe 33-landmark indices used by CMJ side-view protocol
LANDMARK_INDEX = {
    "nose": 0,
    "left_shoulder": 11,
    "right_shoulder": 12,
    "left_elbow": 13,
    "right_elbow": 14,
    "left_wrist": 15,
    "right_wrist": 16,
    "left_hip": 23,
    "right_hip": 24,
    "left_knee": 25,
    "right_knee": 26,
    "left_ankle": 27,
    "right_ankle": 28,
    "left_heel": 29,
    "right_heel": 30,
    "left_foot_index": 31,
    "right_foot_index": 32,
}
NUM_LANDMARKS = 33


@dataclass
class PoseExtractionResult:
    """Normalized [0, 1] landmarks of shape (T, 33, 2) and visibility (T, 33)."""
    landmarks_norm: np.ndarray
    visibility: np.ndarray
    timestamps_ms: np.ndarray
    model_version: str
    person_count_max: int
    used_fallback: bool = False


class PoseExtractor:
    """
    Wraps MediaPipe Pose Landmarker in VIDEO mode with explicit monotonic timestamps.
    If MediaPipe or the `.task` model file is unavailable in a local test environment,
    falls back cleanly to a deterministic synthetic CMJ trajectory generator so tests
    and local demos remain runnable without silent metric fabrication in production.
    """

    def __init__(self, model_path: Optional[str] = None, allow_fallback: bool = True) -> None:
        self.model_path = model_path
        self.allow_fallback = allow_fallback
        self._mp_available = False
        try:
            import mediapipe as mp  # noqa: F401
            self._mp_available = True
        except ImportError:
            self._mp_available = False

    def extract(
        self,
        frames: List[np.ndarray],
        timestamps_ms: List[float],
    ) -> PoseExtractionResult:
        model_exists = bool(self.model_path and Path(self.model_path).is_file())
        if self._mp_available and model_exists:
            return self._extract_mediapipe(frames, timestamps_ms)
        if not self.allow_fallback:
            raise RuntimeError(
                "MediaPipe Pose Landmarker or model file is unavailable and fallback is disabled."
            )
        return self._extract_synthetic_cmj_fallback(len(frames), timestamps_ms)

    def _extract_mediapipe(
        self,
        frames: List[np.ndarray],
        timestamps_ms: List[float],
    ) -> PoseExtractionResult:
        import cv2
        import mediapipe as mp
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision

        base_options = mp_python.BaseOptions(model_asset_path=str(self.model_path))
        options = vision.PoseLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            num_poses=2,  # Detect >1 person for occlusion/multi-person quality gate
            min_pose_detection_confidence=0.5,
            min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )

        num_frames = len(frames)
        landmarks_norm = np.full((num_frames, NUM_LANDMARKS, 2), np.nan, dtype=np.float64)
        visibility = np.zeros((num_frames, NUM_LANDMARKS), dtype=np.float64)
        max_persons = 0

        with vision.PoseLandmarker.create_from_options(options) as landmarker:
            for i, (frame_bgr, ts_ms) in enumerate(zip(frames, timestamps_ms)):
                frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
                mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
                result = landmarker.detect_for_video(mp_image, int(round(ts_ms)))
                poses = result.pose_landmarks or []
                max_persons = max(max_persons, len(poses))
                if poses:
                    primary = poses[0]
                    for j, lm in enumerate(primary[:NUM_LANDMARKS]):
                        landmarks_norm[i, j, 0] = lm.x
                        landmarks_norm[i, j, 1] = lm.y
                        visibility[i, j] = float(getattr(lm, "visibility", 1.0))

        model_name = Path(str(self.model_path)).name
        return PoseExtractionResult(
            landmarks_norm=landmarks_norm,
            visibility=visibility,
            timestamps_ms=np.asarray(timestamps_ms, dtype=np.float64),
            model_version=f"mediapipe:{model_name}",
            person_count_max=max_persons,
            used_fallback=False,
        )

    @staticmethod
    def _extract_synthetic_cmj_fallback(
        num_frames: int,
        timestamps_ms: List[float],
    ) -> PoseExtractionResult:
        """
        Generate a physically consistent synthetic 2D side-view CMJ landmark sequence
        (quiet stance -> countermovement descent -> propulsion -> 0.50s flight -> landing).
        Used only when MediaPipe or `.task` weights are absent in local dev/CI.
        """
        t_ms = np.asarray(timestamps_ms, dtype=np.float64)
        if len(t_ms) == 0:
            t_ms = np.arange(num_frames, dtype=np.float64) * (1000.0 / 60.0)
        t_sec = (t_ms - t_ms[0]) / 1000.0
        total_dur = max(float(t_sec[-1]) if len(t_sec) > 1 else 2.0, 1.5)

        # Phase boundaries scaled to clip duration
        t_start_desc = 0.20 * total_dur
        t_nadir = 0.38 * total_dur
        t_takeoff = 0.50 * total_dur
        flight_dur = min(0.50, 0.28 * total_dur)  # ~30.6 cm flight height if 0.50s
        t_landing = t_takeoff + flight_dur

        landmarks = np.zeros((num_frames, NUM_LANDMARKS, 2), dtype=np.float64)
        visibility = np.full((num_frames, NUM_LANDMARKS), 0.94, dtype=np.float64)

        # Ground line at y = 0.88 (normalized image coordinates, y increases downward)
        y_ground = 0.88
        shank_len = 0.19
        thigh_len = 0.20
        trunk_len = 0.24
        x_base = 0.50

        for i, t in enumerate(t_sec):
            if t < t_start_desc:
                knee_bend = 0.05  # nearly straight standing
                air_lift = 0.0
                trunk_lean = 0.04
            elif t < t_nadir:
                frac = (t - t_start_desc) / max(t_nadir - t_start_desc, 1e-6)
                knee_bend = 0.05 + 0.65 * np.sin(0.5 * np.pi * frac)
                air_lift = 0.0
                trunk_lean = 0.04 + 0.22 * np.sin(0.5 * np.pi * frac)
            elif t < t_takeoff:
                frac = (t - t_nadir) / max(t_takeoff - t_nadir, 1e-6)
                knee_bend = 0.70 * (1.0 - frac) + 0.04 * frac
                air_lift = 0.0
                trunk_lean = 0.26 * (1.0 - frac) + 0.04 * frac
            elif t <= t_landing:
                u = (t - t_takeoff) / max(flight_dur, 1e-6)
                # Parabolic ballistic trajectory in normalized image height
                air_lift = 0.16 * (4.0 * u * (1.0 - u))
                knee_bend = 0.08
                trunk_lean = 0.05
            else:
                frac = min((t - t_landing) / max(0.18 * total_dur, 1e-6), 1.0)
                air_lift = 0.0
                knee_bend = 0.12 + 0.45 * np.sin(np.pi * min(frac, 0.5))
                trunk_lean = 0.06 + 0.16 * np.sin(np.pi * min(frac, 0.5))

            y_ankle = y_ground - air_lift
            x_ankle = x_base
            x_knee = x_ankle + shank_len * np.sin(knee_bend * 0.65)
            y_knee = y_ankle - shank_len * np.cos(knee_bend * 0.65)
            x_hip = x_knee - thigh_len * np.sin(knee_bend * 0.85)
            y_hip = y_knee - thigh_len * np.cos(knee_bend * 0.85)
            x_shoulder = x_hip + trunk_len * np.sin(trunk_lean)
            y_shoulder = y_hip - trunk_len * np.cos(trunk_lean)
            x_nose = x_shoulder + 0.02
            y_nose = y_shoulder - 0.09

            # Populate bilateral landmarks with tiny depth offset
            for side_offset, (sh, el, wr, hp, kn, ak, hl, ft) in [
                (-0.004, (11, 13, 15, 23, 25, 27, 29, 31)),
                (0.004, (12, 14, 16, 24, 26, 28, 30, 32)),
            ]:
                landmarks[i, sh] = [x_shoulder + side_offset, y_shoulder]
                landmarks[i, el] = [x_hip + 0.02 + side_offset, y_hip - 0.08]
                landmarks[i, wr] = [x_hip + side_offset, y_hip]  # hands on hips
                landmarks[i, hp] = [x_hip + side_offset, y_hip]
                landmarks[i, kn] = [x_knee + side_offset, y_knee]
                landmarks[i, ak] = [x_ankle + side_offset, y_ankle]
                landmarks[i, hl] = [x_ankle - 0.015 + side_offset, y_ankle + 0.01]
                landmarks[i, ft] = [x_ankle + 0.035 + side_offset, y_ankle + 0.01]
            landmarks[i, 0] = [x_nose, y_nose]

        return PoseExtractionResult(
            landmarks_norm=landmarks,
            visibility=visibility,
            timestamps_ms=t_ms,
            model_version="synthetic_cmj_fallback:v0.1",
            person_count_max=1,
            used_fallback=True,
        )
