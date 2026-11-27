"""Temporal signal processing: visibility gating, short-gap interpolation, and smoothing."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

import numpy as np
from scipy.signal import savgol_filter


@dataclass
class SignalCleanReport:
    interpolated_fraction: float
    max_gap_frames: int
    per_landmark_interpolated_fraction: Dict[int, float]


def clean_and_smooth_landmarks(
    landmarks_px: np.ndarray,
    visibility: np.ndarray,
    min_visibility: float = 0.6,
    max_interp_gap: int = 5,
    savgol_window: int = 7,
    savgol_polyorder: int = 2,
) -> Tuple[np.ndarray, SignalCleanReport]:
    """
    Mask low-visibility landmarks, interpolate ONLY short gaps (<= max_interp_gap),
    record exact interpolated fraction, and apply Savitzky-Golay smoothing on contiguous valid segments.
    """
    t_len, n_lm, dims = landmarks_px.shape
    cleaned = landmarks_px.astype(np.float64).copy()
    valid_mask = (visibility >= min_visibility) & np.all(np.isfinite(cleaned), axis=2)

    cleaned[~valid_mask] = np.nan

    per_lm_frac: Dict[int, float] = {}
    total_interp = 0
    total_points = t_len * n_lm
    overall_max_gap = 0

    for j in range(n_lm):
        valid = valid_mask[:, j]
        interp_count = 0
        # Identify contiguous invalid runs
        i = 0
        while i < t_len:
            if not valid[i]:
                start = i
                while i < t_len and not valid[i]:
                    i += 1
                end = i  # exclusive
                gap_len = end - start
                overall_max_gap = max(overall_max_gap, gap_len)
                # Interpolate only interior gaps within max_interp_gap
                if start > 0 and end < t_len and gap_len <= max_interp_gap:
                    for d in range(dims):
                        y0 = cleaned[start - 1, j, d]
                        y1 = cleaned[end, j, d]
                        cleaned[start:end, j, d] = np.linspace(y0, y1, gap_len + 2)[1:-1]
                    interp_count += gap_len
            else:
                i += 1
        per_lm_frac[j] = interp_count / max(t_len, 1)
        total_interp += interp_count

    # Apply Savitzky-Golay smoothing only to finite contiguous segments long enough
    win = savgol_window if savgol_window % 2 == 1 else savgol_window + 1
    smoothed = cleaned.copy()
    if t_len >= win and win > savgol_polyorder:
        for j in range(n_lm):
            finite = np.all(np.isfinite(cleaned[:, j, :]), axis=1)
            i = 0
            while i < t_len:
                if finite[i]:
                    start = i
                    while i < t_len and finite[i]:
                        i += 1
                    seg_len = i - start
                    if seg_len >= win:
                        for d in range(dims):
                            smoothed[start:i, j, d] = savgol_filter(
                                cleaned[start:i, j, d],
                                window_length=win,
                                polyorder=savgol_polyorder,
                            )
                else:
                    i += 1

    report = SignalCleanReport(
        interpolated_fraction=round(total_interp / max(total_points, 1), 4),
        max_gap_frames=overall_max_gap,
        per_landmark_interpolated_fraction=per_lm_frac,
    )
    return smoothed, report
