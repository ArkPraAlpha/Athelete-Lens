"""Deterministic offline template client (always available with zero API keys)."""

from __future__ import annotations

from typing import Any, Dict

from app.schemas.reporting import LLMPlaceholderDraft


class TemplateLLMClient:
    provider_name = "template"
    model_version = "deterministic-template-v1"

    def generate_placeholder_draft(
        self,
        pseudonymized_payload: Dict[str, Any],
        language: str = "en",
    ) -> LLMPlaceholderDraft:
        pseudonym = pseudonymized_payload["pseudonym_id"]
        protocol = pseudonymized_payload["protocol_version"]
        q_status = pseudonymized_payload["quality_status"]
        metrics = pseudonymized_payload.get("metrics", [])

        metric_notes: Dict[str, str] = {}
        for m in metrics:
            mid = m["metric_id"]
            if language == "hi":
                metric_notes[mid] = (
                    f"{mid} माप: {{{mid}}} | तुलना स्थिति: {{{mid}.direction}} | "
                    f"गुणवत्ता स्थिति: {m['quality_status']}."
                )
            else:
                metric_notes[mid] = (
                    f"{mid} recorded at {{{mid}}} ({m['quality_status']}); "
                    f"same-athlete comparison status: {{{mid}.direction}}."
                )

        has_height = any(m["metric_id"] == "cmj.height.v1" for m in metrics)
        if language == "hi":
            summary = (
                f"एथलीट {pseudonym} के लिए प्रोटोकॉल {protocol} सत्र सारांश "
                f"(गुणवत्ता स्थिति: {q_status})। "
                + (
                    "प्राथमिक छलांग ऊंचाई {cmj.height.v1} दर्ज की गई और तुलना स्थिति {cmj.height.v1.direction} है।"
                    if has_height
                    else "इस सत्र के लिए प्राथमिक छलांग ऊंचाई उपलब्ध नहीं है।"
                )
            )
            limitations = (
                "यह 2D साइड-व्यू वीडियो आधारित पायलट माप है। यह चिकित्सा निदान या चोट की भविष्यवाणी नहीं करता; "
                "अंतिम व्याख्या कोच के समीक्षा अधिकार में रहती है।"
            )
            follow_up = "कोच समीक्षा: अनुशंसित फ़्रेमों की जांच करें और यदि उपलब्ध हो तो जंप-मैट संदर्भ से मिलान करें।"
        else:
            summary = (
                f"Session summary for {pseudonym} under protocol {protocol} "
                f"(recording quality: {q_status}). "
                + (
                    "Primary flight-time jump height is {cmj.height.v1} with longitudinal status {cmj.height.v1.direction}."
                    if has_height
                    else "Primary flight-time jump height could not be emitted for this session."
                )
            )
            limitations = (
                "Measurements derive from single-camera 2D side-view pose estimation and remain subject to "
                "capture-protocol comparability and timing uncertainty. No injury or clinical claim is made."
            )
            follow_up = (
                "Coach review step: inspect linked evidence frames and confirm whether a re-record or "
                "independent jump-mat cross-check is needed."
            )

        return LLMPlaceholderDraft(
            summary_template=summary,
            metric_commentary_templates=metric_notes,
            limitations_note=limitations,
            coach_follow_up_prompt=follow_up,
        )
