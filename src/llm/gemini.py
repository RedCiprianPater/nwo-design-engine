"""Google Gemini adapter."""

from __future__ import annotations

import os
from typing import Any

from .base import BaseLLMAdapter, LLMResponse, Message


class GeminiAdapter(BaseLLMAdapter):
    provider_name = "gemini"

    def __init__(self, api_key: str | None = None, **kwargs: Any) -> None:
        self._api_key = api_key or os.getenv("GEMINI_API_KEY", "")

    def default_model(self) -> str:
        return "gemini-1.5-pro"

    def is_available(self) -> bool:
        return bool(self._api_key)

    async def complete(
        self,
        messages: list[Message],
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
        **kwargs: Any,
    ) -> LLMResponse:
        try:
            import google.generativeai as genai
        except ImportError as e:
            raise RuntimeError("google-generativeai not installed. Run: pip install google-generativeai") from e

        genai.configure(api_key=self._api_key)
        model_name = model or self.default_model()
        gem_model = genai.GenerativeModel(model_name)

        # Build prompt — Gemini uses a simple turn-based format
        parts = []
        for msg in messages:
            parts.append(f"[{msg.role.upper()}]\n{msg.content}")
        full_prompt = "\n\n".join(parts)

        generation_config = genai.GenerationConfig(
            temperature=temperature,
            max_output_tokens=max_tokens,
        )

        import asyncio

        response = await asyncio.get_event_loop().run_in_executor(
            None, lambda: gem_model.generate_content(full_prompt, generation_config=generation_config)
        )

        content = response.text or ""
        return LLMResponse(
            content=content,
            provider=self.provider_name,
            model=model_name,
            usage={},
            raw=response,
        )
