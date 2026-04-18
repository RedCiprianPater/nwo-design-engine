"""
Example: Register a custom LLM provider adapter.

This shows how to integrate any LLM not built into the registry
— for example, a private deployment, a fine-tuned model, or a
provider not yet supported natively.
"""

from __future__ import annotations

import asyncio
from typing import Any

from src.llm.base import BaseLLMAdapter, LLMResponse, Message
from src.llm.registry import get_adapter, register_provider


# ── 1. Implement BaseLLMAdapter ───────────────────────────────────────────────

class MyCustomAdapter(BaseLLMAdapter):
    """
    Example adapter for a hypothetical private model endpoint.
    Replace the complete() body with your actual API call.
    """

    provider_name = "my-custom-llm"

    def __init__(self, base_url: str, api_key: str, **kwargs: Any) -> None:
        self._base_url = base_url
        self._api_key = api_key

    def default_model(self) -> str:
        return "my-model-v1"

    def is_available(self) -> bool:
        return bool(self._base_url and self._api_key)

    async def complete(
        self,
        messages: list[Message],
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
        **kwargs: Any,
    ) -> LLMResponse:
        import httpx

        model_name = model or self.default_model()
        payload = {
            "model": model_name,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{self._base_url}/v1/chat/completions",
                json=payload,
                headers={"Authorization": f"Bearer {self._api_key}"},
            )
            response.raise_for_status()
            data = response.json()

        content = data["choices"][0]["message"]["content"]
        return LLMResponse(
            content=content,
            provider=self.provider_name,
            model=model_name,
            usage=data.get("usage", {}),
            raw=data,
        )


# ── 2. Register it ────────────────────────────────────────────────────────────

register_provider("my-custom-llm", MyCustomAdapter)


# ── 3. Use it ─────────────────────────────────────────────────────────────────

async def main():
    adapter = get_adapter(
        "my-custom-llm",
        base_url="https://my-llm-server.example.com",
        api_key="my-secret-key",
    )

    from src.designer.openscad import OpenSCADDesigner

    designer = OpenSCADDesigner(adapter)
    script, response = await designer.generate(
        "A simple 10mm cube with a 3mm hole through the centre"
    )

    print(f"Provider : {response.provider}")
    print(f"Model    : {response.model}")
    print(f"Script   :\n{script}")


if __name__ == "__main__":
    asyncio.run(main())
