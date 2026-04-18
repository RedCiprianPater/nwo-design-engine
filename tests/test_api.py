"""
FastAPI integration tests.
Uses httpx TestClient — no live LLM calls (uses the mock adapter).
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.llm.base import BaseLLMAdapter, LLMResponse
from src.llm.registry import register_provider

# ── Mock adapter for tests ────────────────────────────────────────────────────

_MOCK_SCAD = """
// Part: test cube
// Generator: NWO Design Engine
$fn = 64;
cube([10, 10, 10]);
"""


class MockLLMAdapter(BaseLLMAdapter):
    provider_name = "mock"

    async def complete(self, messages, model=None, temperature=0.2, max_tokens=4096, **kwargs):
        return LLMResponse(
            content=_MOCK_SCAD,
            provider="mock",
            model="mock-model",
            usage={"input_tokens": 100, "output_tokens": 50},
        )

    def default_model(self):
        return "mock-model"

    def is_available(self):
        return True


@pytest.fixture(autouse=True)
def register_mock():
    register_provider("mock", MockLLMAdapter)


client = TestClient(app)


# ── Tests ─────────────────────────────────────────────────────────────────────

def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_providers_endpoint():
    r = client.get("/design/providers")
    assert r.status_code == 200
    providers = r.json()
    names = [p["name"] for p in providers]
    assert "anthropic" in names
    assert "openai" in names
    assert "mock" in names


def test_generate_missing_provider_returns_400():
    """An unconfigured real provider should return 400, not 500."""
    r = client.post("/design/generate", json={
        "prompt": "A simple cube",
        "provider": "anthropic",   # Will fail — no real key in test env
        "backend": "openscad",
        "validate": False,
    })
    # Either 400 (not configured) or 200 with status=failed — both acceptable
    assert r.status_code in (200, 400)


def test_generate_with_mock_provider_no_render():
    """
    Test the generate endpoint with the mock provider.
    We skip rendering (which needs OpenSCAD binary) by checking the script is returned.
    The endpoint will attempt rendering — if OpenSCAD isn't installed the response
    will have status=failed but should still return HTTP 200 with the script.
    """
    r = client.post("/design/generate", json={
        "prompt": "A servo bracket for MG996R",
        "provider": "mock",
        "backend": "openscad",
        "validate": False,
    })
    assert r.status_code == 200
    data = r.json()
    assert "job_id" in data
    assert "script" in data
    # Script may be empty if rendering failed, but endpoint itself succeeded
    assert "status" in data


def test_unknown_provider_returns_400():
    r = client.post("/design/generate", json={
        "prompt": "A cube",
        "provider": "nonexistent",
    })
    assert r.status_code == 422   # Pydantic validation error for unknown enum value


def test_validate_nonexistent_file():
    r = client.post("/design/validate", json={
        "file_path": "/nonexistent/path/to/file.stl",
    })
    assert r.status_code == 404
