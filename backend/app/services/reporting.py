"""
Grounded LLM reporting service (Explain layer — README Section 12).
- Strictly pseudonymizes payloads (no names, no raw video, no raw landmarks).
- Uses placeholder-first contract ({cmj.height.v1}, {cmj.height.v1.direction}).
- Resolves numbers and direction labels deterministically in Python.
- Runs field-level verifier (blocks unbound numbers, forbidden clinical/injury/ranking claims).
- Automatically falls back to deterministic template on any provider or verification failure.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.schemas.reporting import BoundMetricSummary, GroundedReportResponse, LLMPlaceholderDraft
from app.services.analytics import deterministic_direction_label
from app.services.llm.base import get_llm_client
from app.services.llm.template_client import TemplateLLMClient

FORBIDDEN_CLAIM_PATTERNS = [
    r"\binjury\s+(risk|prediction|diagnosis)\b",
    r"\b(acl|meniscus|ligament)\s+(tear|rupture|injury)\b",
    r"\breturn[- ]to[- ]sport\s+clear(ance|ed)\b",
    r"\bdiagnos(is|ed|tic)\b",
    r"\bcoach\s+rank(ing|ed)?\b",
    r"\btop\s+coach\b",
]

# Detects unbound standalone numeric figures (excluding version tags like v1 or v0.1 and placeholders)
_PLACEHOLDER_RE = re.compile(r"\{[a-zA-Z0-9_.-]+\}")
_UNBOUND_NUMBER_RE = re.compile(r"(?<![a-zA-Z0-9_.])\d+(?:\.\d+)?(?:\s*(?:cm|deg|°|s|sec|ms|%))?(?![a-zA-Z0-9_.])")

DEVANAGARI_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")


def to_devanagari_display(text: str) -> str:
    """Apply Devanagari digit display formatting ONLY AFTER numeric verification."""
    return text.translate(DEVANAGARI_DIGITS)


def build_pseudonymized_payload(
    pseudonym_id: str,
    protocol_version: str,
    quality_status: str,
    quality_reasons: List[str],
    metrics_data: List[Dict[str, Any]],
    coach_cues: List[str],
) -> Dict[str, Any]:
    """
    Build minimized, pseudonymized payload for LLM narration.
    Guarantees NO athlete name, NO video URI, and NO raw pose landmarks enter LLM context.
    """
    safe_metrics = [
        {
            "metric_id": m["metric_id"],
            "units": m["units"],
            "quality_status": m["quality_status"],
            "direction_placeholder": f"{{{m['metric_id']}.direction}}",
            "value_placeholder": f"{{{m['metric_id']}}}",
        }
        for m in metrics_data
    ]
    return {
        "pseudonym_id": pseudonym_id,
        "protocol_version": protocol_version,
        "quality_status": quality_status,
        "quality_reasons": list(quality_reasons),
        "metrics": safe_metrics,
        "approved_coach_cues": list(coach_cues),
    }


def verify_placeholder_draft(
    draft: LLMPlaceholderDraft,
    allowed_metric_ids: List[str],
    pseudonym_id: str,
) -> Tuple[bool, List[str]]:
    """
    Field-level verifier BEFORE deterministic substitution:
      1. Rejects forbidden injury/clinical/ranking claims.
      2. Rejects any unbound raw numeric values in LLM-authored templates.
      3. Rejects unknown placeholder keys not in approved metric list.
    """
    issues: List[str] = []
    combined_texts = [
        draft.summary_template,
        draft.limitations_note,
        draft.coach_follow_up_prompt,
        *draft.metric_commentary_templates.values(),
    ]
    full_text = "\n".join(combined_texts)

    # 1. Check forbidden claims
    for pat in FORBIDDEN_CLAIM_PATTERNS:
        if re.search(pat, full_text, flags=re.IGNORECASE):
            issues.append(f"forbidden_claim_matched:{pat}")

    # 2. Check placeholders are strictly from allowed metrics
    allowed_tokens = set()
    for mid in allowed_metric_ids:
        allowed_tokens.add(mid)
        allowed_tokens.add(f"{mid}.direction")

    for match in _PLACEHOLDER_RE.findall(full_text):
        token = match.strip("{}")
        if token not in allowed_tokens:
            issues.append(f"unknown_placeholder:{match}")

    # 3. Strip valid placeholders, pseudonym_id, and explicit "2D" before checking for unbound numbers
    scrubbed = _PLACEHOLDER_RE.sub("", full_text)
    scrubbed = scrubbed.replace(pseudonym_id, "").replace("2D", "").replace("3D", "")
    # Strip protocol version tokens like cmj_v0.1 or v1
    scrubbed = re.sub(r"\b[a-zA-Z0-9_]+_v\d+(?:\.\d+)*\b", "", scrubbed)
    scrubbed = re.sub(r"\bv\d+(?:\.\d+)*\b", "", scrubbed)
    unbound = _UNBOUND_NUMBER_RE.findall(scrubbed)
    if unbound:
        issues.append(f"unbound_numbers_detected:{','.join(unbound[:5])}")

    return len(issues) == 0, issues


def bind_placeholders_deterministically(
    draft: LLMPlaceholderDraft,
    bound_metrics: List[BoundMetricSummary],
    language: str = "en",
) -> Tuple[str, Dict[str, str]]:
    """Substitute `{metric_id}` and `{metric_id.direction}` deterministically from verified Python structs."""
    substitutions: Dict[str, str] = {}
    for bm in bound_metrics:
        substitutions[f"{{{bm.metric_id}}}"] = bm.formatted_display
        substitutions[f"{{{bm.metric_id}.direction}}"] = bm.direction_label

    def _apply(text: str) -> str:
        out = text
        for key, val in substitutions.items():
            out = out.replace(key, val)
        if language == "hi":
            out = to_devanagari_display(out)
        return out

    rendered_summary = _apply(draft.summary_template)
    rendered_notes = {mid: _apply(tpl) for mid, tpl in draft.metric_commentary_templates.items()}
    return rendered_summary, rendered_notes


def generate_grounded_report(
    report_id: str,
    session_id: str,
    pseudonym_id: str,
    protocol_version: str,
    quality_status: str,
    quality_reasons: List[str],
    metrics_data: List[Dict[str, Any]],
    coach_cues: List[str],
    language: str = "en",
    provider_override: Optional[str] = None,
) -> GroundedReportResponse:
    """
    Full grounded reporting pipeline:
      1. Build bound metric summaries with deterministic direction labels.
      2. Build pseudonymized payload (no PII, no video, no raw landmarks).
      3. Request placeholder-first draft from selected LLMClient (or template).
      4. Verify draft; on failure or exception, fall back to deterministic TemplateLLMClient.
      5. Bind numbers and direction labels deterministically.
    """
    bound_metrics: List[BoundMetricSummary] = []
    for m in metrics_data:
        direction = deterministic_direction_label(
            current_value=m.get("value"),
            reference_value=m.get("reference_value"),
            uncertainty=m.get("uncertainty"),
            comparable=bool(m.get("comparable", quality_status != "not_comparable")),
            quality_status=str(m.get("quality_status", quality_status)),
        )
        if m.get("value") is None or m.get("quality_status") == "insufficient_evidence":
            formatted = f"withheld ({m.get('quality_status', 'insufficient_evidence')})"
        else:
            val_str = f"{float(m['value']):.2f} {m['units']}"
            if m.get("uncertainty") is not None:
                val_str += f" (±{float(m['uncertainty']):.2f} {m['units']})"
            formatted = val_str

        bound_metrics.append(
            BoundMetricSummary(
                metric_id=m["metric_id"],
                value=m.get("value"),
                units=m["units"],
                uncertainty=m.get("uncertainty"),
                quality_status=str(m.get("quality_status", quality_status)),
                direction_label=direction,
                formatted_display=formatted,
            )
        )

    payload = build_pseudonymized_payload(
        pseudonym_id=pseudonym_id,
        protocol_version=protocol_version,
        quality_status=quality_status,
        quality_reasons=quality_reasons,
        metrics_data=metrics_data,
        coach_cues=coach_cues,
    )
    allowed_ids = [m["metric_id"] for m in metrics_data]

    client = get_llm_client(provider_override=provider_override)
    verification_issues: List[str] = []
    verification_status = "verified"
    used_provider = client.provider_name
    used_model = client.model_version

    try:
        draft = client.generate_placeholder_draft(payload, language=language)
        ok, issues = verify_placeholder_draft(draft, allowed_ids, pseudonym_id)
        if not ok:
            verification_issues = issues
            raise ValueError(f"Verification failed: {issues}")
    except Exception as exc:
        if not verification_issues:
            verification_issues = [f"provider_error:{type(exc).__name__}"]
        fallback = TemplateLLMClient()
        draft = fallback.generate_placeholder_draft(payload, language=language)
        verification_status = "template_fallback"
        used_provider = fallback.provider_name
        used_model = fallback.model_version

    rendered_summary, rendered_notes = bind_placeholders_deterministically(
        draft=draft,
        bound_metrics=bound_metrics,
        language=language,
    )

    return GroundedReportResponse(
        report_id=report_id,
        session_id=session_id,
        pseudonym_id=pseudonym_id,
        language=language,
        provider=used_provider,
        model_version=used_model,
        verification_status=verification_status,  # type: ignore[arg-type]
        verification_issues=verification_issues,
        rendered_summary=rendered_summary,
        rendered_metric_notes=rendered_notes,
        limitations_note=draft.limitations_note,
        coach_follow_up_prompt=draft.coach_follow_up_prompt,
        bound_metrics=bound_metrics,
        created_at=datetime.now(timezone.utc),
    )
