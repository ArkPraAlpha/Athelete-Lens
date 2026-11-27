"""End-to-end CMJ video processing orchestrator (Measure layer)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from cv.geometry import normalized_to_pixel
from cv.pose import PoseExtractor
from cv.quality import QualityGateReport, evaluate_quality_gates
from cv.segmentation import CMJEvents, compute_cmj_candidate_metrics, detect_cmj_events
from cv.signals import clean_and_smooth_landmarks
from cv.video import VideoProbe, probe_video, read_normalized_frames, render_annotated_video


@dataclass
class CMJPipelineResult:
    probe: VideoProbe
    model_version: str
    used_pose_fallback: bool
    events: CMJEvents
    quality: QualityGateReport
    metrics: Dict[str, Dict[str, object]] = field(default_factory=dict)
    annotated_video_path: Optional[str] = None
    landmarks_parquet_path: Optional[str] = None


def _save_landmarks_parquet(
    landmarks_px: np.ndarray,
    visibility: np.ndarray,
    timestamps_ms: np.ndarray,
    output_path: Path,
) -> Optional[str]:
    """Persist frame-level landmarks so rubrics can be rerun without repeating pose extraction."""
    rows: List[Dict[str, float | int]] = []
    for f_idx in range(len(timestamps_ms)):
        for lm_idx in range(landmarks_px.shape[1]):
            rows.append(
                {
                    "frame": f_idx,
                    "timestamp_ms": float(timestamps_ms[f_idx]),
                    "landmark_id": lm_idx,
                    "x_px": float(landmarks_px[f_idx, lm_idx, 0]),
                    "y_px": float(landmarks_px[f_idx, lm_idx, 1]),
                    "visibility": float(visibility[f_idx, lm_idx]),
                }
            )
    df = pd.DataFrame(rows)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        df.to_parquet(output_path, index=False)
        return str(output_path)
    except Exception:
        # Graceful fallback to compressed CSV if pyarrow/fastparquet is not installed
        csv_path = output_path.with_suffix(".csv.gz")
        df.to_csv(csv_path, index=False, compression="gzip")
        return str(csv_path)


def run_cmj_pipeline(
    video_path: str | Path,
    output_dir: str | Path,
    protocol_metadata: Optional[Dict[str, object]] = None,
    pose_model_path: Optional[str] = None,
    skeleton_only: bool = False,
    allow_pose_fallback: bool = True,
) -> CMJPipelineResult:
    """
    Execute the Section 6 processing pipeline:
      1. Probe video (FPS, timestamps, resolution, rotation)
      2. Normalize orientation & decode frames
      3. Run MediaPipe Pose Landmarker (or deterministic local fallback)
      4. Convert normalized landmarks to pixel space (x_px, y_px)
      5. Visibility gate, short-gap interpolation, and Savitzky-Golay smoothing
      6. Dual-cue CMJ event detection and candidate metrics
      7. Quality gates (suppress metrics on failure; never guess)
      8. Export neutral annotated video and frame-level landmarks
    """
    meta = protocol_metadata or {}
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    probe = probe_video(video_path)
    frames, timestamps_ms = read_normalized_frames(video_path, rotation_deg=probe.rotation_deg)

    extractor = PoseExtractor(model_path=pose_model_path, allow_fallback=allow_pose_fallback)
    pose_res = extractor.extract(frames, timestamps_ms)

    landmarks_px_raw = normalized_to_pixel(pose_res.landmarks_norm, probe.width, probe.height)
    landmarks_px, clean_report = clean_and_smooth_landmarks(landmarks_px_raw, pose_res.visibility)

    events = detect_cmj_events(landmarks_px, pose_res.timestamps_ms)
    quality = evaluate_quality_gates(
        probe=probe,
        landmarks_norm=pose_res.landmarks_norm,
        landmarks_px=landmarks_px,
        visibility=pose_res.visibility,
        clean_report=clean_report,
        events=events,
        person_count_max=pose_res.person_count_max,
        protocol_metadata=meta,
    )

    raw_metrics = compute_cmj_candidate_metrics(
        landmarks_px=landmarks_px,
        events=events,
        effective_fps=probe.effective_fps,
    )

    # Apply quality gate suppression
    final_metrics: Dict[str, Dict[str, object]] = {}
    for metric_id, payload in raw_metrics.items():
        if metric_id in quality.metrics_suppressed:
            final_metrics[metric_id] = {
                "value": None,
                "units": payload["units"],
                "uncertainty": None,
                "quality_status": "insufficient_evidence",
                "evidence_frames": payload.get("evidence_frames", []),
                "suppression_reasons": quality.reason_codes,
            }
        else:
            final_metrics[metric_id] = {
                **payload,
                "quality_status": quality.status,
                "suppression_reasons": [] if quality.passed else quality.reason_codes,
            }

    event_markers: Dict[int, str] = {}
    if events.descent_start_frame is not None:
        event_markers[events.descent_start_frame] = "descent_start"
    if events.nadir_frame is not None:
        event_markers[events.nadir_frame] = "nadir"
    if events.takeoff_frame is not None:
        event_markers[events.takeoff_frame] = "takeoff"
    if events.landing_frame is not None:
        event_markers[events.landing_frame] = "landing"

    annotated_path = render_annotated_video(
        frames=frames,
        landmarks_px=landmarks_px,
        visibility=pose_res.visibility,
        output_path=out_dir / "annotated.mp4",
        fps=probe.effective_fps or probe.nominal_fps or 60.0,
        event_markers=event_markers,
        skeleton_only=skeleton_only,
    )
    parquet_path = _save_landmarks_parquet(
        landmarks_px=landmarks_px,
        visibility=pose_res.visibility,
        timestamps_ms=pose_res.timestamps_ms,
        output_path=out_dir / "landmarks.parquet",
    )

    return CMJPipelineResult(
        probe=probe,
        model_version=pose_res.model_version,
        used_pose_fallback=pose_res.used_fallback,
        events=events,
        quality=quality,
        metrics=final_metrics,
        annotated_video_path=annotated_path,
        landmarks_parquet_path=parquet_path,
    )
