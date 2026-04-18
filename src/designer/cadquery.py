"""
CadQuery designer — prompts an LLM to generate CadQuery Python scripts.
"""

from __future__ import annotations

import re
from pathlib import Path

from ..llm.base import BaseLLMAdapter, LLMResponse

_SYSTEM_PROMPT_PATH = Path(__file__).parent / "prompts" / "cadquery_system.txt"
_SYSTEM_PROMPT = _SYSTEM_PROMPT_PATH.read_text(encoding="utf-8")


class CadQueryDesigner:
    """
    Generates CadQuery Python scripts from natural language descriptions.
    LLM-agnostic: pass any adapter from src.llm.
    """

    def __init__(self, adapter: BaseLLMAdapter) -> None:
        self.adapter = adapter

    async def generate(
        self,
        prompt: str,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> tuple[str, LLMResponse]:
        """
        Generate a CadQuery Python script for the described part.

        Returns:
            Tuple of (cleaned_script, raw_llm_response).
        """
        response = await self.adapter.complete_simple(
            system_prompt=_SYSTEM_PROMPT,
            user_prompt=prompt,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        script = self._clean_script(response.content)
        return script, response

    @staticmethod
    def _clean_script(raw: str) -> str:
        """Strip markdown fences and leading prose."""
        raw = re.sub(r"```(?:python|py)?\s*", "", raw, flags=re.IGNORECASE)
        raw = re.sub(r"```\s*", "", raw)

        lines = raw.splitlines()
        start = 0
        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith("#") or stripped.startswith("import") or stripped.startswith("output_path"):
                start = i
                break

        return "\n".join(lines[start:]).strip()

    @staticmethod
    def validate_syntax(script: str) -> list[str]:
        """Basic static checks before running the script."""
        warnings = []

        if "import cadquery" not in script and "import cadquery as cq" not in script:
            warnings.append("Missing cadquery import")

        if "output_path" not in script:
            warnings.append("output_path variable not found — exporter may fail")

        if "exporters.export" not in script and "cq.exporters" not in script:
            warnings.append("No export call found in script")

        return warnings
