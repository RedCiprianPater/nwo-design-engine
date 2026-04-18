"""
Abstract base class for all LLM provider adapters.
Every provider implements this interface so the rest of the pipeline
is completely provider-agnostic.
"""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Message:
    role: str  # "system" | "user" | "assistant"
    content: str


@dataclass
class LLMResponse:
    content: str
    provider: str
    model: str
    usage: dict[str, int] = field(default_factory=dict)
    raw: Any = None  # The raw provider response, for debugging


class BaseLLMAdapter(abc.ABC):
    """
    All LLM adapters must inherit from this class and implement `complete`.
    Adapters are stateless — instantiate once, call many times.
    """

    provider_name: str = "base"

    @abc.abstractmethod
    async def complete(
        self,
        messages: list[Message],
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
        **kwargs: Any,
    ) -> LLMResponse:
        """
        Send a list of messages to the LLM and return the response.

        Args:
            messages: Conversation history (system + user turns).
            model: Override the default model for this call.
            temperature: Sampling temperature. Low = more deterministic.
                         0.2 is a good default for code generation.
            max_tokens: Maximum tokens to generate.
            **kwargs: Provider-specific extras (passed through as-is).

        Returns:
            LLMResponse with the generated text and metadata.
        """

    @abc.abstractmethod
    def default_model(self) -> str:
        """Return the default model identifier for this provider."""

    @abc.abstractmethod
    def is_available(self) -> bool:
        """
        Return True if this provider is configured and ready.
        Checks for API key presence, reachable base URL, etc.
        Does NOT make a network call — purely local config check.
        """

    # ── Helpers ────────────────────────────────────────────────────────────────

    async def complete_simple(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        """Convenience wrapper for single-turn system+user calls."""
        messages = [
            Message(role="system", content=system_prompt),
            Message(role="user", content=user_prompt),
        ]
        return await self.complete(
            messages=messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
        )
