"""OpenAI adapter — works with GPT-4o, GPT-4-turbo, o1, etc."""

from __future__ import annotations

import os
from typing import Any

from .base import BaseLLMAdapter, LLMResponse, Message


class OpenAIAdapter(BaseLLMAdapter):
    provider_name = "openai"

    def __init__(self, api_key: str | None = None, **kwargs: Any) -> None:
        self._api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                from openai import AsyncOpenAI

                self._client = AsyncOpenAI(api_key=self._api_key)
            except ImportError as e:
                raise RuntimeError("openai package not installed. Run: pip install openai") from e
        return self._client

    def default_model(self) -> str:
        return "gpt-4o"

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
        client = self._get_client()
        model = model or self.default_model()

        oai_messages = [{"role": m.role, "content": m.content} for m in messages]

        response = await client.chat.completions.create(
            model=model,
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
            model=model,
            usage=usage,
            raw=response,
        )
