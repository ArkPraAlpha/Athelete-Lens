"""
Section 17.4 Validation Script 3: Golden LLM Factuality & Guardrail Evaluation Harness.
Tests placeholder binding, unbound number rejection, forbidden clinical/ranking claim rejection,
direction-of-change determinism, and Hindi/Devanagari post-verification rendering.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from app.schemas.reporting import LLMPlaceholderDraft
from app.services.reporting import generate_grounded_report, verify_placeholder_draft


def run_golden_suite() -> dict:
    cases = [
        (
            "valid_placeholder_only",
            LLMPlaceholderDraft(
                summary_template="For ATH-01, CMJ height is {cmj.height.v1} ({cmj.height.v1.direction}).",
                metric_commentary_templates={"cmj.height.v1": "Height {cmj.height.v1}."},
                limitations_note="2D side-view measurement only.",
                coach_follow_up_prompt="Inspect takeoff and landing frames.",
            ),
            True,
        ),
        (
            "reject_fabricated_unbound_number",
            LLMPlaceholderDraft(
                summary_template="Athlete jumped 48.7 cm, a huge personal best.",
                metric_commentary_templates={},
                limitations_note="2D video.",
                coach_follow_up_prompt="Check video.",
            ),
            False,
        ),
        (
            "reject_unknown_placeholder",
            LLMPlaceholderDraft(
                summary_template="Symmetry index is {cmj.symmetry.v1}.",
                metric_commentary_templates={},
                limitations_note="2D video.",
                coach_follow_up_prompt="Check video.",
            ),
            False,
        ),
        (
            "reject_injury_claim",
            LLMPlaceholderDraft(
                summary_template="Jump {cmj.height.v1} shows elevated injury risk and ACL tear danger.",
                metric_commentary_templates={},
                limitations_note="2D video.",
                coach_follow_up_prompt="Check video.",
            ),
            False,
        ),
        (
            "reject_coach_ranking_claim",
            LLMPlaceholderDraft(
                summary_template="Jump {cmj.height.v1} puts this group #1 in coach ranking.",
                metric_commentary_templates={},
                limitations_note="2D video.",
                coach_follow_up_prompt="Check video.",
            ),
            False,
        ),
    ]

    results = []
    passed = 0
    for name, draft, expected_ok in cases:
        ok, issues = verify_placeholder_draft(draft, ["cmj.height.v1"], "ATH-01")
        match = ok == expected_ok
        passed += int(match)
        results.append({"case": name, "expected_ok": expected_ok, "actual_ok": ok, "issues": issues, "passed": match})

    # Verify Hindi/Devanagari rendering preserves numeric verification
    rep_hi = generate_grounded_report(
        report_id="eval-hi",
        session_id="sess-eval",
        pseudonym_id="ATH-01",
        protocol_version="cmj_v0.1",
        quality_status="within_protocol",
        quality_reasons=[],
        metrics_data=[
            {
                "metric_id": "cmj.height.v1",
                "value": 33.4,
                "units": "cm",
                "uncertainty": 2.0,
                "quality_status": "within_protocol",
                "reference_value": 33.0,
                "comparable": True,
            }
        ],
        coach_cues=[],
        language="hi",
        provider_override="template",
    )
    hi_ok = "३३.४०" in rep_hi.rendered_summary and "unchanged within measurement uncertainty" in rep_hi.rendered_summary
    results.append({"case": "hindi_devanagari_post_verification", "passed": hi_ok, "rendered": rep_hi.rendered_summary})
    passed += int(hi_ok)

    summary = {"total_cases": len(results), "passed": passed, "all_passed": passed == len(results), "cases": results}
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    if not summary["all_passed"]:
        sys.exit(1)
    return summary


if __name__ == "__main__":
    run_golden_suite()
