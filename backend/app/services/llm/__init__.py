"""Provider-agnostic LLM client abstraction (template, Gemini, NVIDIA NIM, Ollama)."""

from app.services.llm.base import LLMClient, get_llm_client

__all__ = ["LLMClient", "get_llm_client"]
