"""Provider-agnostic LLMClient protocol and factory."""

from __future__ import annotations

from typing import Any, Dict, Optional, Protocol

from app.core.config import settings
from app.schemas.reporting import LLMPlaceholderDraft


class LLMClient(Protocol):
    provider_name: str
    model_version: str

    def generate_placeholder_draft(
        self,
        pseudonymized_payload: Dict[str, Any],
        language: str = "en",
    ) -> LLMPlaceholderDraft: ...


def get_llm_client(provider_override: Optional[str] = None) -> LLMClient:
    provider = (provider_override or settings.llm_provider or "template").lower()
    if provider == "gemini" and settings.gemini_api_key:
        from app.services.llm.gemini_client import GeminiLLMClient

        return GeminiLLMClient(api_key=settings.gemini_api_key, model=settings.llm_model)
    if provider == "nvidia" and settings.nvidia_api_key:
        from app.services.llm.nvidia_client import NvidiaNIMClient

        return NvidiaNIMClient(api_key=settings.nvidia_api_key, model=settings.llm_model)
    if provider == "ollama":
        from app.services.llm.ollama_client import OllamaLLMClient

        return OllamaLLMClient(host=settings.ollama_host, model=settings.llm_model)

    from app.services.llm.template_client import TemplateLLMClient

    return TemplateLLMClient()
