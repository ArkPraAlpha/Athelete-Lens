"""OpenCV video probing, orientation normalization, timestamp tracking, and neutral skeleton overlays."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

# Standard MediaPipe Pose 33-landmark edges for side-view & full-body skeleton rendering
SKELETON_EDGES: List[Tuple[int, int]] = [
    (11, 12), (11, 13), (13, 15), (12, 14), (14, 16),
    (11, 23), (12, 24), (23, 24),
    (23, 25), (25, 27), (27, 29), (27, 31),
    (24, 26), (26, 28), (28, 30), (28, 32),
]


@dataclass
class VideoProbe:
    path: str
    width: int
    height: int
    nominal_fps: float
    effective_fps: float
    frame_count: int
    duration_sec: float
    rotation_deg: int
    timestamps_ms: List[float] = field(default_factory=list)
    non_monotonic_count: int = 0
    duplicate_timestamp_count: int = 0
    is_vfr: bool = False
    codec: str = "unknown"


def _decode_fourcc(fourcc_int: int) -> str:
    if fourcc_int <= 0:
        return "unknown"
    chars = [chr((fourcc_int >> (8 * i)) & 0xFF) for i in range(4)]
    decoded = "".join(c if 32 <= ord(c) < 127 else "" for c in chars).strip()
    return decoded or "unknown"


def normalize_orientation(frame: np.ndarray, rotation_deg: int) -> np.ndarray:
    """Normalize frame orientation based on container rotation metadata."""
    rot = rotation_deg % 360
    if rot == 90:
        return cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
    if rot == 180:
        return cv2.rotate(frame, cv2.ROTATE_180)
    if rot == 270:
        return cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)
    return frame


def probe_video(video_path: str | Path, max_frames: Optional[int] = None) -> VideoProbe:
    """Probe video dimensions, codec, rotation, nominal FPS, and presentation timestamps."""
    path_str = str(video_path)
    cap = cv2.VideoCapture(path_str)
    if not cap.isOpened():
        raise FileNotFoundError(f"Unable to open video file: {path_str}")

    try:
        nominal_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        codec = _decode_fourcc(int(cap.get(cv2.CAP_PROP_FOURCC) or 0))
        rotation_deg = 0
        if hasattr(cv2, "CAP_PROP_ORIENTATION_META"):
            rotation_deg = int(cap.get(cv2.CAP_PROP_ORIENTATION_META) or 0)

        timestamps_ms: List[float] = []
        non_monotonic = 0
        duplicates = 0
        idx = 0
        while True:
            ret, _ = cap.read()
            if not ret:
                break
            ts = float(cap.get(cv2.CAP_PROP_POS_MSEC))
            # OpenCV sometimes returns 0.0 for all frames on certain codecs; fall back cleanly
            if idx > 0 and ts == 0.0 and nominal_fps > 0:
                ts = (idx / nominal_fps) * 1000.0
            if timestamps_ms:
                if ts < timestamps_ms[-1]:
                    non_monotonic += 1
                elif abs(ts - timestamps_ms[-1]) < 1e-6:
                    duplicates += 1
            timestamps_ms.append(ts)
            idx += 1
            if max_frames is not None and idx >= max_frames:
                break

        frame_count = len(timestamps_ms)
        if frame_count >= 2 and timestamps_ms[-1] > timestamps_ms[0]:
            duration_sec = (timestamps_ms[-1] - timestamps_ms[0]) / 1000.0
            effective_fps = (frame_count - 1) / duration_sec if duration_sec > 0 else nominal_fps
            diffs = np.diff(timestamps_ms)
            positive_diffs = diffs[diffs > 0]
            if len(positive_diffs) > 2:
                cv_dt = float(np.std(positive_diffs) / np.mean(positive_diffs))
                is_vfr = cv_dt > 0.05
            else:
                is_vfr = False
        else:
            duration_sec = frame_count / nominal_fps if nominal_fps > 0 else 0.0
            effective_fps = nominal_fps
            is_vfr = False

        if rotation_deg % 360 in (90, 270):
            width, height = height, width

        return VideoProbe(
            path=path_str,
            width=width,
            height=height,
            nominal_fps=round(nominal_fps, 3),
            effective_fps=round(effective_fps, 3),
            frame_count=frame_count,
            duration_sec=round(duration_sec, 4),
            rotation_deg=rotation_deg % 360,
            timestamps_ms=timestamps_ms,
            non_monotonic_count=non_monotonic,
            duplicate_timestamp_count=duplicates,
            is_vfr=is_vfr,
            codec=codec,
        )
    finally:
        cap.release()


def read_normalized_frames(
    video_path: str | Path,
    rotation_deg: int = 0,
    max_frames: Optional[int] = None,
) -> Tuple[List[np.ndarray], List[float]]:
    """Decode frames with orientation normalization and strictly monotonic timestamps (ms)."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise FileNotFoundError(f"Unable to open video file: {video_path}")

    frames: List[np.ndarray] = []
    timestamps_ms: List[float] = []
    nominal_fps = float(cap.get(cv2.CAP_PROP_FPS) or 60.0)
    if nominal_fps <= 0:
        nominal_fps = 60.0
    step_ms = 1000.0 / nominal_fps

    try:
        idx = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            ts = float(cap.get(cv2.CAP_PROP_POS_MSEC))
            if idx == 0:
                ts = max(0.0, ts)
            elif ts <= timestamps_ms[-1]:
                ts = timestamps_ms[-1] + step_ms
            frames.append(normalize_orientation(frame, rotation_deg))
            timestamps_ms.append(ts)
            idx += 1
            if max_frames is not None and idx >= max_frames:
                break
    finally:
        cap.release()
    return frames, timestamps_ms


def render_annotated_video(
    frames: List[np.ndarray],
    landmarks_px: np.ndarray,
    visibility: np.ndarray,
    output_path: str | Path,
    fps: float,
    event_markers: Optional[Dict[int, str]] = None,
    skeleton_only: bool = False,
    min_vis_draw: float = 0.4,
) -> str:
    """
    Render neutral skeleton overlay video with event markers and NO diagnostic language.
    Optionally produces skeleton-only output (black background) for privacy-minimized review.
    """
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    if not frames:
        raise ValueError("Cannot render annotated video with zero frames.")

    h, w = frames[0].shape[:2]
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out), fourcc, max(fps, 1.0), (w, h))
    markers = event_markers or {}

    try:
        for i, frame in enumerate(frames):
            canvas = np.zeros_like(frame) if skeleton_only else frame.copy()
            if i < len(landmarks_px):
                pts = landmarks_px[i]
                vis = visibility[i]
                # Draw edges
                for a, b in SKELETON_EDGES:
                    if vis[a] >= min_vis_draw and vis[b] >= min_vis_draw:
                        pa = (int(round(pts[a, 0])), int(round(pts[a, 1])))
                        pb = (int(round(pts[b, 0])), int(round(pts[b, 1])))
                        cv2.line(canvas, pa, pb, (56, 189, 248), 2, cv2.LINE_AA)
                # Draw joints
                for j in range(pts.shape[0]):
                    if vis[j] >= min_vis_draw:
                        p = (int(round(pts[j, 0])), int(round(pts[j, 1])))
                        cv2.circle(canvas, p, 4, (34, 197, 94), -1, cv2.LINE_AA)

            # Neutral frame & event marker HUD (no diagnostic or technique labels)
            hud = f"Frame {i}"
            if i in markers:
                hud += f" | Event: {markers[i]}"
            cv2.rectangle(canvas, (10, 10), (360, 42), (15, 23, 42), -1)
            cv2.putText(
                canvas,
                hud,
                (18, 32),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (248, 250, 252),
                1,
                cv2.LINE_AA,
            )
            writer.write(canvas)
    finally:
        writer.release()

    return str(out)
