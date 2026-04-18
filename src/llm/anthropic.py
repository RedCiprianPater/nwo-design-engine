"""Anthropic Claude adapter."""

from __future__ import annotations

import os
from typing import Any

from .base import BaseLLMAdapter, LLMResponse, Message


class AnthropicAdapter(BaseLLMAdapter):
    provider_name = "anthropic"

    def __init__(self, api_key: str | None = None, **kwargs: Any) -> None:
        self._api_key = api_key or os.getenv("ANTHROPIC_API_KEY", "")
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                import anthropic

                self._client = anthropic.AsyncAnthropic(api_key=self._api_key)
            except ImportError as e:
                raise RuntimeError("anthropic package not installed. Run: pip install anthropic") from e
        return self._client

    def default_model(self) -> str:
        return "claude-opus-4-5"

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

        # Separate system message (Anthropic uses a top-level system param)
        system_content = ""
        chat_messages = []
        for msg in messages:
            if msg.role == "system":
                system_content = msg.content
            else:
                chat_messages.append({"role": msg.role, "content": msg.content})

        response = await client.messages.create(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system_content or None,
            messages=chat_messages,
            **kwargs,
        )

        content = response.content[0].text if response.content else ""
        usage = {
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        }

        return LLMResponse(
            content=content,
            provider=self.provider_name,
            model=model,
            usage=usage,
            raw=response,
        )
