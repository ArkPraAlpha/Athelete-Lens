"""Local Ollama client (e.g., qwen3:4b) for offline grounded reporting."""

from __future__ import annotations

import json
from typing import Any, Dict

import httpx

from app.schemas.reporting import LLMPlaceholderDraft
from app.services.llm.gemini_client import SYSTEM_PROMPT


class OllamaLLMClient:
    provider_name = "ollama"

    def __init__(self, host: str = "http://localhost:11434", model: str = "qwen3:4b") -> None:
        self.host = host.rstrip("/")
        self.model_version = model

    def generate_placeholder_draft(
        self,
        pseudonymized_payload: Dict[str, Any],
        language: str = "en",
    ) -> LLMPlaceholderDraft:
        url = f"{self.host}/api/generate"
        body = {
            "model": self.model_version,
            "format": "json",
            "stream": False,
            "prompt": f"{SYSTEM_PROMPT}\nLanguage: {language}\nPayload: {json.dumps(pseudonymized_payload)}",
        }
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, json=body)
            resp.raise_for_status()
            text = resp.json()["response"]
        return LLMPlaceholderDraft.model_validate_json(text)
