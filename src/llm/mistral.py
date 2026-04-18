"""Mistral AI adapter."""

from __future__ import annotations

import os
from typing import Any

from .base import BaseLLMAdapter, LLMResponse, Message


class MistralAdapter(BaseLLMAdapter):
    provider_name = "mistral"

    def __init__(self, api_key: str | None = None, **kwargs: Any) -> None:
        self._api_key = api_key or os.getenv("MISTRAL_API_KEY", "")
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                from mistralai.async_client import MistralAsyncClient

                self._client = MistralAsyncClient(api_key=self._api_key)
            except ImportError as e:
                raise RuntimeError("mistralai not installed. Run: pip install mistralai") from e
        return self._client

    def default_model(self) -> str:
        return "mistral-large-latest"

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
        from mistralai.models.chat_completion import ChatMessage

        client = self._get_client()
        model_name = model or self.default_model()

        mistral_messages = [ChatMessage(role=m.role, content=m.content) for m in messages]

        response = await client.chat(
            model=model_name,
            messages=mistral_messages,
            temperature=temperature,
            max_tokens=max_tokens,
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
