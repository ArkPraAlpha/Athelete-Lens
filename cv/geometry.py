"""Pixel-space 2D image-plane geometry helpers (never uses equal-scale normalized x/y)."""

from __future__ import annotations

import numpy as np


def normalized_to_pixel(
    landmarks_norm: np.ndarray,
    frame_width: int,
    frame_height: int,
) -> np.ndarray:
    """
    Convert normalized [0, 1] coordinates to image pixel space before Euclidean geometry:
        x_px = x_norm * frame_width
        y_px = y_norm * frame_height
    """
    if frame_width <= 0 or frame_height <= 0:
        raise ValueError("frame_width and frame_height must be positive integers.")
    out = np.asarray(landmarks_norm, dtype=np.float64).copy()
    out[..., 0] = out[..., 0] * float(frame_width)
    out[..., 1] = out[..., 1] * float(frame_height)
    return out


def angle_2d_deg(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> float:
    """
    Compute interior 2D image-plane angle ABC (at vertex b) in degrees [0, 180].
    Returns NaN safely if any coordinate is non-finite or a vector has zero length.
    Note: 2D projected angle, not a 3D anatomical joint angle.
    """
    va = np.asarray(a, dtype=np.float64) - np.asarray(b, dtype=np.float64)
    vc = np.asarray(c, dtype=np.float64) - np.asarray(b, dtype=np.float64)
    if not (np.all(np.isfinite(va)) and np.all(np.isfinite(vc))):
        return float("nan")
    na = float(np.linalg.norm(va))
    nc = float(np.linalg.norm(vc))
    if na < 1e-8 or nc < 1e-8:
        return float("nan")
    cos_val = float(np.clip(np.dot(va, vc) / (na * nc), -1.0, 1.0))
    return float(np.degrees(np.arccos(cos_val)))


def trunk_inclination_deg(shoulder_px: np.ndarray, hip_px: np.ndarray) -> float:
    """
    Compute 2D image-plane angle of the hip->shoulder vector relative to image vertical (upward = [0, -1]).
    Returns degrees in [0, 180] or NaN on invalid/zero-length vectors.
    """
    v = np.asarray(shoulder_px, dtype=np.float64) - np.asarray(hip_px, dtype=np.float64)
    if not np.all(np.isfinite(v)):
        return float("nan")
    norm = float(np.linalg.norm(v))
    if norm < 1e-8:
        return float("nan")
    vertical_up = np.array([0.0, -1.0], dtype=np.float64)
    cos_val = float(np.clip(np.dot(v, vertical_up) / norm, -1.0, 1.0))
    return float(np.degrees(np.arccos(cos_val)))


def segment_length_series(p1_seq: np.ndarray, p2_seq: np.ndarray) -> np.ndarray:
    """Euclidean pixel distance per frame between two landmark trajectories."""
    diff = np.asarray(p1_seq, dtype=np.float64) - np.asarray(p2_seq, dtype=np.float64)
    return np.linalg.norm(diff, axis=-1)


def bone_length_cv(p1_seq: np.ndarray, p2_seq: np.ndarray) -> float:
    """Coefficient of variation (std / mean) of a pixel-space bone segment across valid frames."""
    lengths = segment_length_series(p1_seq, p2_seq)
    finite = lengths[np.isfinite(lengths) & (lengths > 1e-6)]
    if len(finite) < 5:
        return float("nan")
    mean_len = float(np.mean(finite))
    if mean_len < 1e-6:
        return float("nan")
    return float(np.std(finite) / mean_len)
