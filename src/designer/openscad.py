"""
OpenSCAD designer — prompts an LLM to generate OpenSCAD parametric scripts.
"""

from __future__ import annotations

import re
from pathlib import Path

from ..llm.base import BaseLLMAdapter, LLMResponse

_SYSTEM_PROMPT_PATH = Path(__file__).parent / "prompts" / "openscad_system.txt"
_SYSTEM_PROMPT = _SYSTEM_PROMPT_PATH.read_text(encoding="utf-8")


class OpenSCADDesigner:
    """
    Generates OpenSCAD scripts from natural language descriptions.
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
        Generate an OpenSCAD script for the described part.

        Args:
            prompt: Natural language description of the part.
            model: Optional model override.
            temperature: LLM temperature.
            max_tokens: Max tokens for the response.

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
        """
        Strip any markdown fences or leading prose that the LLM may have added
        despite instructions not to.
        """
        # Remove ```openscad ... ``` or ``` ... ``` fences
        raw = re.sub(r"```(?:openscad|scad)?\s*", "", raw, flags=re.IGNORECASE)
        raw = re.sub(r"```\s*", "", raw)

        # Trim leading blank lines / prose before the first comment or statement
        lines = raw.splitlines()
        start = 0
        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith("//") or stripped.startswith("$") or stripped.startswith("module"):
                start = i
                break
            # Also accept a line that looks like an assignment or function call
            if re.match(r"^[a-zA-Z_$]", stripped):
                start = i
                break

        return "\n".join(lines[start:]).strip()

    @staticmethod
    def validate_syntax(script: str) -> list[str]:
        """
        Basic static validation — catches obvious problems before rendering.
        Returns a list of warning strings (empty = looks fine).
        """
        warnings = []

        if "$fn" not in script:
            warnings.append("$fn not set — circular geometry may be faceted")

        if "module" not in script and "cube" not in script and "cylinder" not in script:
            warnings.append("Script contains no recognisable OpenSCAD geometry primitives")

        # Check braces are balanced
        opens = script.count("{")
        closes = script.count("}")
        if opens != closes:
            warnings.append(f"Unbalanced braces: {opens} '{{' vs {closes} '}}'")

        return warnings
