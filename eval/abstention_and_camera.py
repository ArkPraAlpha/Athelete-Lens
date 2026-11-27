"""
Section 17.2 & 17.3 Validation Script 2:
  1. Honest Abstention: Coverage-vs-Agreement curve + reason-coded abstention breakdown.
  2. Recording Sensitivity: 0 / 10 / 20 degree camera-angle deviation audit.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def evaluate_abstention_and_camera(df: pd.DataFrame, out_dir: Path) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    is_synthetic = bool(df["is_synthetic"].any()) if "is_synthetic" in df.columns else False

    # 1. Coverage-vs-agreement across visibility thresholds
    eligible = df[df["camera_angle_dev_deg"] <= 10.0].copy()
    thresholds = [0.40, 0.50, 0.60, 0.70, 0.80, 0.90]
    curve: List[Dict[str, Any]] = []
    for thr in thresholds:
        sub = eligible[(eligible["mean_visibility"] >= thr) & eligible["pose_cmj_cm"].notna()]
        cov = len(sub) / max(len(eligible), 1)
        mae = float(np.mean(np.abs(sub["pose_cmj_cm"] - sub["jump_mat_cm"]))) if len(sub) > 0 else None
        curve.append(
            {
                "min_visibility_threshold": thr,
                "covered_trials": int(len(sub)),
                "eligible_trials": int(len(eligible)),
                "coverage": round(cov, 3),
                "mae_cm": round(mae, 3) if mae is not None else None,
            }
        )

    # 2. Reason-coded abstentions
    abstained = df[df["quality_status"] != "within_protocol"]
    reason_counts = abstained["abstention_reason"].fillna("unspecified").value_counts().to_dict()

    # 3. Camera sensitivity (0 / 10 / 20 deg)
    cam_summary = []
    for deg, grp in df.groupby("camera_angle_dev_deg"):
        not_comp_rate = float((grp["quality_status"] == "not_comparable").mean())
        valid = grp[grp["pose_cmj_cm"].notna()]
        mae = float(np.mean(np.abs(valid["pose_cmj_cm"] - valid["jump_mat_cm"]))) if len(valid) > 0 else None
        cam_summary.append(
            {
                "camera_angle_dev_deg": float(deg),
                "n_trials": int(len(grp)),
                "not_comparable_rate": round(not_comp_rate, 3),
                "mae_cm": round(mae, 3) if mae is not None else None,
            }
        )

    # Plot Coverage vs MAE
    fig, ax1 = plt.subplots(figsize=(7.2, 4.4), dpi=150)
    covs = [c["coverage"] * 100 for c in curve]
    maes = [c["mae_cm"] for c in curve]
    ax1.plot(covs, maes, marker="o", color="#0369a1", lw=2)
    for c in curve:
        if c["mae_cm"] is not None:
            ax1.annotate(
                f"vis≥{c['min_visibility_threshold']:.1f}",
                (c["coverage"] * 100, c["mae_cm"]),
                textcoords="offset points",
                xytext=(5, 5),
                fontsize=8,
            )
    prefix = "[SYNTHETIC DEMO] " if is_synthetic else ""
    ax1.set_title(f"{prefix}Honest Abstention: Coverage vs Jump-Height Agreement (MAE)")
    ax1.set_xlabel("Coverage (% of eligible trials emitted)")
    ax1.set_ylabel("Mean Absolute Error vs Jump Mat (cm)")
    ax1.grid(True, linestyle=":", alpha=0.5)
    fig.tight_layout()
    plot_path = out_dir / "coverage_vs_agreement.png"
    fig.savefig(plot_path)
    plt.close(fig)

    result = {
        "is_synthetic_data": is_synthetic,
        "coverage_curve": curve,
        "abstention_reason_counts": reason_counts,
        "camera_sensitivity_0_10_20_deg": cam_summary,
        "plot_path": str(plot_path),
    }
    (out_dir / "abstention_and_camera_summary.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Run abstention coverage curve & camera sensitivity audit.")
    parser.add_argument("--csv", type=Path, default=Path("eval/sample_pilot_data.csv"))
    parser.add_argument("--out", type=Path, default=Path("eval/outputs"))
    args = parser.parse_args()

    df = pd.read_csv(args.csv)
    result = evaluate_abstention_and_camera(df, args.out)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
