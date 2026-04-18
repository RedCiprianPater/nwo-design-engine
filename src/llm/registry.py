"""
LLM provider registry.

Usage:
    from src.llm.registry import get_adapter, list_providers

    adapter = get_adapter("anthropic")
    response = await adapter.complete_simple(system, user)
"""

from __future__ import annotations

from typing import Any

from .anthropic import AnthropicAdapter
from .base import BaseLLMAdapter
from .compatible import CompatibleAdapter
from .gemini import GeminiAdapter
from .mistral import MistralAdapter
from .ollama import OllamaAdapter
from .openai import OpenAIAdapter

_REGISTRY: dict[str, type[BaseLLMAdapter]] = {
    "anthropic": AnthropicAdapter,
    "openai": OpenAIAdapter,
    "gemini": GeminiAdapter,
    "mistral": MistralAdapter,
    "ollama": OllamaAdapter,
    "compatible": CompatibleAdapter,
}

# Singleton cache — one adapter instance per provider
_instances: dict[str, BaseLLMAdapter] = {}


def get_adapter(provider: str, **kwargs: Any) -> BaseLLMAdapter:
    """
    Return a (cached) adapter instance for the given provider name.

    Args:
        provider: One of "anthropic", "openai", "gemini", "mistral",
                  "ollama", "compatible".
        **kwargs: Passed to the adapter constructor (e.g. api_key, base_url).
                  If supplied, a fresh instance is created (no caching).

    Raises:
        ValueError: If provider name is not recognised.
    """
    if provider not in _REGISTRY:
        raise ValueError(
            f"Unknown provider '{provider}'. Available: {list(_REGISTRY.keys())}"
        )

    if kwargs:
        # Custom params → fresh instance, no caching
        return _REGISTRY[provider](**kwargs)

    if provider not in _instances:
        _instances[provider] = _REGISTRY[provider]()

    return _instances[provider]


def list_providers() -> list[dict[str, Any]]:
    """Return all providers with their availability status."""
    result = []
    for name, cls in _REGISTRY.items():
        try:
            adapter = get_adapter(name)
            available = adapter.is_available()
            default_model = adapter.default_model()
        except Exception:
            available = False
            default_model = "unknown"

        result.append(
            {
                "name": name,
                "available": available,
                "default_model": default_model,
            }
        )
    return result


def register_provider(name: str, adapter_class: type[BaseLLMAdapter]) -> None:
    """
    Register a custom provider adapter at runtime.

    Example:
        from src.llm.registry import register_provider
        from mypackage import MyCustomAdapter
        register_provider("my-llm", MyCustomAdapter)
    """
    _REGISTRY[name] = adapter_class
