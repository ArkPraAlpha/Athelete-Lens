"""Gemini API client using strict placeholder-first JSON output over pseudonymized payloads."""

from __future__ import annotations

import json
from typing import Any, Dict

import httpx

from app.schemas.reporting import LLMPlaceholderDraft

SYSTEM_PROMPT = (
    "You are a sports-science documentation assistant for AthleteLens AI. "
    "RULES: (1) NEVER write raw numbers or units for metrics; ALWAYS use exact placeholders "
    "like {cmj.height.v1} and {cmj.height.v1.direction}. "
    "(2) NEVER make injury, medical, diagnostic, return-to-sport, or ranking claims. "
    "(3) Return valid JSON matching keys: summary_template, metric_commentary_templates, "
    "limitations_note, coach_follow_up_prompt."
)


class GeminiLLMClient:
    provider_name = "gemini"

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash") -> None:
        self.api_key = api_key
        self.model_version = model

    def generate_placeholder_draft(
        self,
        pseudonymized_payload: Dict[str, Any],
        language: str = "en",
    ) -> LLMPlaceholderDraft:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model_version}:generateContent?key={self.api_key}"
        )
        prompt = (
            f"{SYSTEM_PROMPT}\nLanguage: {language}\n"
            f"Structured pseudonymized input:\n{json.dumps(pseudonymized_payload)}"
        )
        body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
        }
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(url, json=body)
            resp.raise_for_status()
            data = resp.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return LLMPlaceholderDraft.model_validate_json(text)
