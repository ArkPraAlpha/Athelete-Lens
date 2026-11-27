"""
Section 17.2 Validation Script 1: Repeated-Measures / Athlete-Level Bland-Altman, TE, CV, and ICC.
NOTE: Treats repeated jumps as nested within athletes (never as 60 independent participants).
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Dict, Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats


def _icc_2_1_point(x: np.ndarray, y: np.ndarray) -> float:
    n = len(x)
    data = np.column_stack([x, y])
    k = 2
    grand_mean = np.mean(data)
    row_means = np.mean(data, axis=1)
    col_means = np.mean(data, axis=0)

    ss_rows = k * np.sum((row_means - grand_mean) ** 2)
    ss_cols = n * np.sum((col_means - grand_mean) ** 2)
    ss_total = np.sum((data - grand_mean) ** 2)
    ss_err = ss_total - ss_rows - ss_cols

    ms_r = ss_rows / (n - 1)
    ms_c = ss_cols / (k - 1)
    ms_e = ss_err / ((n - 1) * (k - 1))

    denom = ms_r + (k - 1) * ms_e + (k * (ms_c - ms_e) / n)
    return float((ms_r - ms_e) / denom) if abs(denom) > 1e-12 else float("nan")


def compute_icc_2_1(x: np.ndarray, y: np.ndarray) -> Dict[str, Any]:
    """
    Two-way random-effects, single-measure, absolute agreement ICC(2,1) (McGraw & Wong 1996)
    with cluster-level percentile bootstrap 95% CI (resampling athletes).
    """
    n = len(x)
    if n < 3:
        return {"model": "ICC(2,1) absolute agreement, single measure", "icc": None, "ci_95": [None, None]}

    icc = _icc_2_1_point(x, y)
    rng = np.random.default_rng(42)
    boot_vals = []
    for _ in range(1000):
        idx = rng.integers(0, n, size=n)
        if len(np.unique(idx)) < 2:
            continue
        val = _icc_2_1_point(x[idx], y[idx])
        if np.isfinite(val):
            boot_vals.append(val)
    ci_low, ci_high = (
        (float(np.percentile(boot_vals, 2.5)), float(np.percentile(boot_vals, 97.5)))
        if boot_vals
        else (float("nan"), float("nan"))
    )
    return {
        "model": "ICC(2,1) two-way random, single-measure, absolute agreement (athlete-level means)",
        "n_athletes": n,
        "icc": round(icc, 3),
        "ci_95": [round(max(-1.0, ci_low), 3), round(min(1.0, ci_high), 3)],
    }


def evaluate_bland_altman(df: pd.DataFrame, out_dir: Path) -> Dict[str, Any]:
    """Compute athlete-level Bland-Altman bias, 95% LoA with CIs, TE, CV, and ICC."""
    covered = df[
        (df["quality_status"] == "within_protocol")
        & df["pose_cmj_cm"].notna()
        & df["jump_mat_cm"].notna()
    ].copy()

    ath_df = (
        covered.groupby("athlete_id", as_index=False)
        .agg(
            jump_mat_cm=("jump_mat_cm", "mean"),
            pose_cmj_cm=("pose_cmj_cm", "mean"),
            n_trials=("pose_cmj_cm", "count"),
        )
    )

    n = len(ath_df)
    if n < 3:
        raise ValueError(f"Need at least 3 athletes with covered pairs; found {n}.")

    ref = ath_df["jump_mat_cm"].to_numpy(dtype=np.float64)
    est = ath_df["pose_cmj_cm"].to_numpy(dtype=np.float64)
    means = 0.5 * (ref + est)
    diffs = est - ref

    bias = float(np.mean(diffs))
    sd_diff = float(np.std(diffs, ddof=1))
    loa_lower = bias - 1.96 * sd_diff
    loa_upper = bias + 1.96 * sd_diff

    t_crit = float(stats.t.ppf(0.975, df=n - 1))
    se_bias = sd_diff / math.sqrt(n)
    se_loa = sd_diff * math.sqrt(3.0 / n)

    trial_sds = covered.groupby(["athlete_id", "session_id"])["pose_cmj_cm"].std(ddof=1).dropna()
    te_cm = float(np.sqrt(np.mean(trial_sds ** 2))) if len(trial_sds) > 0 else float("nan")
    cv_pct = float((te_cm / np.mean(est)) * 100.0) if np.isfinite(te_cm) else float("nan")
    icc_info = compute_icc_2_1(ref, est)

    is_synthetic = bool(df["is_synthetic"].any()) if "is_synthetic" in df.columns else False

    out_dir.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(7.5, 4.8), dpi=150)
    ax.scatter(means, diffs, color="#0f766e", s=55, alpha=0.85, label=f"Athlete means (n={n})")
    ax.axhline(bias, color="#0f172a", lw=1.6, label=f"Bias: {bias:+.2f} cm")
    ax.axhline(loa_upper, color="#dc2626", ls="--", lw=1.2, label=f"+1.96 SD LoA: {loa_upper:+.2f} cm")
    ax.axhline(loa_lower, color="#dc2626", ls="--", lw=1.2, label=f"-1.96 SD LoA: {loa_lower:+.2f} cm")
    ax.fill_between(
        [means.min() - 1, means.max() + 1],
        bias - t_crit * se_bias,
        bias + t_crit * se_bias,
        color="#94a3b8",
        alpha=0.22,
        label="95% CI of bias",
    )
    title_prefix = "[SYNTHETIC DEMO] " if is_synthetic else ""
    ax.set_title(f"{title_prefix}Bland-Altman Agreement: 2D Pose vs Jump Mat (Athlete-Level Means)")
    ax.set_xlabel("Mean of Pose & Jump Mat CMJ Height (cm)")
    ax.set_ylabel("Difference: Pose - Jump Mat (cm)")
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.legend(fontsize=8, loc="best")
    fig.tight_layout()
    plot_path = out_dir / "bland_altman.png"
    fig.savefig(plot_path)
    plt.close(fig)

    summary = {
        "is_synthetic_data": is_synthetic,
        "n_athletes": n,
        "n_covered_trials": int(len(covered)),
        "bias_cm": round(bias, 3),
        "bias_ci_95_cm": [round(bias - t_crit * se_bias, 3), round(bias + t_crit * se_bias, 3)],
        "loa_lower_cm": round(loa_lower, 3),
        "loa_lower_ci_95_cm": [round(loa_lower - t_crit * se_loa, 3), round(loa_lower + t_crit * se_loa, 3)],
        "loa_upper_cm": round(loa_upper, 3),
        "loa_upper_ci_95_cm": [round(loa_upper - t_crit * se_loa, 3), round(loa_upper + t_crit * se_loa, 3)],
        "typical_error_cm": round(te_cm, 3) if np.isfinite(te_cm) else None,
        "cv_percent": round(cv_pct, 2) if np.isfinite(cv_pct) else None,
        "icc": icc_info,
        "plot_path": str(plot_path),
        "caution": "Athlete-level cluster aggregation used; small-sample LoA CIs remain wide.",
    }
    (out_dir / "bland_altman_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run cluster-aware Bland-Altman & ICC evaluation.")
    parser.add_argument("--csv", type=Path, default=Path("eval/sample_pilot_data.csv"))
    parser.add_argument("--out", type=Path, default=Path("eval/outputs"))
    args = parser.parse_args()

    df = pd.read_csv(args.csv)
    summary = evaluate_bland_altman(df, args.out)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
