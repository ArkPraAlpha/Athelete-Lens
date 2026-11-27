"""NVIDIA NIM OpenAI-compatible client for placeholder-first grounded reporting."""

from __future__ import annotations

import json
from typing import Any, Dict

import httpx

from app.schemas.reporting import LLMPlaceholderDraft
from app.services.llm.gemini_client import SYSTEM_PROMPT


class NvidiaNIMClient:
    provider_name = "nvidia"

    def __init__(self, api_key: str, model: str = "qwen/qwen2.5-7b-instruct") -> None:
        self.api_key = api_key
        self.model_version = model

    def generate_placeholder_draft(
        self,
        pseudonymized_payload: Dict[str, Any],
        language: str = "en",
    ) -> LLMPlaceholderDraft:
        url = "https://integrate.api.nvidia.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        body = {
            "model": self.model_version,
            "temperature": 0.1,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"Language: {language}\nPayload: {json.dumps(pseudonymized_payload)}",
                },
            ],
        }
        with httpx.Client(timeout=25.0) as client:
            resp = client.post(url, headers=headers, json=body)
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"]
        return LLMPlaceholderDraft.model_validate_json(text)
