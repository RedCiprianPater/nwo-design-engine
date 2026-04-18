"""Tests for the LLM provider registry."""

from __future__ import annotations

import pytest

from src.llm.registry import get_adapter, list_providers, register_provider
from src.llm.base import BaseLLMAdapter, LLMResponse, Message


class MockAdapter(BaseLLMAdapter):
    provider_name = "mock"

    async def complete(self, messages, model=None, temperature=0.2, max_tokens=4096, **kwargs):
        return LLMResponse(
            content="mock response",
            provider="mock",
            model="mock-model",
        )

    def default_model(self):
        return "mock-model"

    def is_available(self):
        return True


def test_register_custom_provider():
    register_provider("mock", MockAdapter)
    adapter = get_adapter("mock")
    assert adapter.provider_name == "mock"
    assert adapter.is_available()


def test_unknown_provider_raises():
    with pytest.raises(ValueError, match="Unknown provider"):
        get_adapter("nonexistent-provider")


def test_list_providers_returns_all():
    providers = list_providers()
    names = [p["name"] for p in providers]
    assert "anthropic" in names
    assert "openai" in names
    assert "ollama" in names
    assert "compatible" in names


@pytest.mark.asyncio
async def test_mock_adapter_complete():
    register_provider("mock", MockAdapter)
    adapter = get_adapter("mock")
    result = await adapter.complete_simple("system", "user")
    assert result.content == "mock response"
    assert result.provider == "mock"
