"""
Ollama adapter — runs any local model via the Ollama API.
Ollama exposes an OpenAI-compatible endpoint so this is a thin wrapper.
Default base URL: http://localhost:11434
"""

from __future__ import annotations

import os
from typing import Any

import httpx

from .base import BaseLLMAdapter, LLMResponse, Message


class OllamaAdapter(BaseLLMAdapter):
    provider_name = "ollama"

    def __init__(
        self,
        base_url: str | None = None,
        default_model: str | None = None,
        **kwargs: Any,
    ) -> None:
        self._base_url = (base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")).rstrip("/")
        self._default_model = default_model or os.getenv("OLLAMA_DEFAULT_MODEL", "llama3")

    def default_model(self) -> str:
        return self._default_model

    def is_available(self) -> bool:
        # Assume available if a base URL is set — no network check
        return bool(self._base_url)

    async def complete(
        self,
        messages: list[Message],
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
        **kwargs: Any,
    ) -> LLMResponse:
        model_name = model or self.default_model()
        url = f"{self._base_url}/api/chat"

        payload = {
            "model": model_name,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()

        content = data.get("message", {}).get("content", "")
        return LLMResponse(
            content=content,
            provider=self.provider_name,
            model=model_name,
            usage={},
            raw=data,
        )
