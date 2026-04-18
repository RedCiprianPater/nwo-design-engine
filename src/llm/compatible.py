"""
Generic OpenAI-compatible adapter.

Works with any provider that implements the OpenAI chat completions API:
  - LM Studio (local)
  - vLLM (self-hosted)
  - Groq
  - Together AI
  - Fireworks AI
  - Perplexity
  - Anyscale
  - Custom deployments

Set OPENAI_COMPATIBLE_BASE_URL and OPENAI_COMPATIBLE_API_KEY in your .env.
"""

from __future__ import annotations

import os
from typing import Any

from .base import BaseLLMAdapter, LLMResponse, Message


class CompatibleAdapter(BaseLLMAdapter):
    provider_name = "compatible"

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        default_model: str | None = None,
        **kwargs: Any,
    ) -> None:
        self._base_url = base_url or os.getenv("OPENAI_COMPATIBLE_BASE_URL", "")
        self._api_key = api_key or os.getenv("OPENAI_COMPATIBLE_API_KEY", "none")
        self._default_model = default_model or os.getenv("OPENAI_COMPATIBLE_DEFAULT_MODEL", "default")
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                from openai import AsyncOpenAI

                self._client = AsyncOpenAI(
                    base_url=self._base_url,
                    api_key=self._api_key,
                )
            except ImportError as e:
                raise RuntimeError("openai package not installed. Run: pip install openai") from e
        return self._client

    def default_model(self) -> str:
        return self._default_model

    def is_available(self) -> bool:
        return bool(self._base_url)

    async def complete(
        self,
        messages: list[Message],
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
        **kwargs: Any,
    ) -> LLMResponse:
        client = self._get_client()
        model_name = model or self.default_model()

        oai_messages = [{"role": m.role, "content": m.content} for m in messages]

        response = await client.chat.completions.create(
            model=model_name,
            messages=oai_messages,
            temperature=temperature,
            max_tokens=max_tokens,
            **kwargs,
        )

        content = response.choices[0].message.content or ""
        usage = {
            "input_tokens": response.usage.prompt_tokens if response.usage else 0,
            "output_tokens": response.usage.completion_tokens if response.usage else 0,
        }

        return LLMResponse(
            content=content,
            provider=self.provider_name,
            model=model_name,
            usage=usage,
            raw=response,
        )
