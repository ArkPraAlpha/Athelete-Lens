"""Golden tests for grounded LLM reporting: pseudonymization, placeholder binding, verifier, and fallback."""

from __future__ import annotations

from app.schemas.reporting import LLMPlaceholderDraft
from app.services.reporting import (
    build_pseudonymized_payload,
    generate_grounded_report,
    verify_placeholder_draft,
)


def test_pseudonymized_payload_excludes_pii_and_raw_media():
    payload = build_pseudonymized_payload(
        pseudonym_id="ATH-991A",
        protocol_version="cmj_v0.1",
        quality_status="within_protocol",
        quality_reasons=[],
        metrics_data=[{"metric_id": "cmj.height.v1", "units": "cm", "quality_status": "within_protocol"}],
        coach_cues=["Review takeoff frame."],
    )
    serialized = str(payload)
    assert "ATH-991A" in serialized
    assert "video" not in serialized
    assert "landmarks" not in serialized
    assert "{cmj.height.v1}" in serialized


def test_verifier_rejects_unbound_numbers_and_injury_claims():
    bad_num = LLMPlaceholderDraft(
        summary_template="Athlete jumped 45.2 cm which is great!",
        metric_commentary_templates={},
        limitations_note="2D video.",
        coach_follow_up_prompt="Check video.",
    )
    ok, issues = verify_placeholder_draft(bad_num, ["cmj.height.v1"], "ATH-991A")
    assert not ok
    assert any("unbound_numbers_detected" in i for i in issues)

    bad_claim = LLMPlaceholderDraft(
        summary_template="Jump height {cmj.height.v1} indicates high ACL tear and injury risk.",
        metric_commentary_templates={},
        limitations_note="2D video.",
        coach_follow_up_prompt="Check video.",
    )
    ok2, issues2 = verify_placeholder_draft(bad_claim, ["cmj.height.v1"], "ATH-991A")
    assert not ok2
    assert any("forbidden_claim_matched" in i for i in issues2)


def test_grounded_report_template_binding_and_hindi_display():
    rep_en = generate_grounded_report(
        report_id="rep-1",
        session_id="sess-1",
        pseudonym_id="ATH-991A",
        protocol_version="cmj_v0.1",
        quality_status="within_protocol",
        quality_reasons=[],
        metrics_data=[
            {
                "metric_id": "cmj.height.v1",
                "value": 34.5,
                "units": "cm",
                "uncertainty": 2.0,
                "quality_status": "within_protocol",
                "reference_value": 31.0,
                "comparable": True,
            }
        ],
        coach_cues=[],
        language="en",
        provider_override="template",
    )
    assert "34.50 cm (±2.00 cm)" in rep_en.rendered_summary
    assert "increased" in rep_en.rendered_summary

    rep_hi = generate_grounded_report(
        report_id="rep-2",
        session_id="sess-1",
        pseudonym_id="ATH-991A",
        protocol_version="cmj_v0.1",
        quality_status="within_protocol",
        quality_reasons=[],
        metrics_data=[
            {
                "metric_id": "cmj.height.v1",
                "value": 34.5,
                "units": "cm",
                "uncertainty": 2.0,
                "quality_status": "within_protocol",
                "reference_value": 31.0,
                "comparable": True,
            }
        ],
        coach_cues=[],
        language="hi",
        provider_override="template",
    )
    # Devanagari digits rendered only after deterministic numeric verification
    assert "३४.५०" in rep_hi.rendered_summary
