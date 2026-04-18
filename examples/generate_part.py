"""
Example: End-to-end part generation using the Python API directly.

Run with:
    python examples/generate_part.py

Requires a configured provider in .env (or pass api_key directly).
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


async def main():
    from src.designer.openscad import OpenSCADDesigner
    from src.exporter.openscad_renderer import OpenSCADRenderer
    from src.llm.registry import get_adapter
    from src.validator.pipeline import validate

    # ── Config ────────────────────────────────────────────────────────────────
    provider = os.getenv("DEFAULT_PROVIDER", "anthropic")
    output_dir = Path("./output/examples")
    output_dir.mkdir(parents=True, exist_ok=True)

    prompt = (
        "A servo bracket for MG996R servo motor. "
        "4mm mounting holes on 49.5mm centres, matching the servo ear pattern. "
        "M3 clearance holes for body mounting. "
        "Material: PLA, 30% infill. "
        "Add 0.25mm tolerance to all press-fit dimensions."
    )

    print(f"Provider  : {provider}")
    print(f"Prompt    : {prompt[:80]}...")
    print()

    # ── Step 1: Get LLM adapter ───────────────────────────────────────────────
    adapter = get_adapter(provider)
    if not adapter.is_available():
        print(f"ERROR: Provider '{provider}' is not configured. Set the API key in .env")
        return

    # ── Step 2: Generate parametric script ───────────────────────────────────
    print("Generating OpenSCAD script...")
    designer = OpenSCADDesigner(adapter)
    script, llm_response = await designer.generate(prompt)

    print(f"Script generated ({llm_response.usage.get('output_tokens', '?')} output tokens)")
    print("-" * 60)
    print(script[:500] + ("..." if len(script) > 500 else ""))
    print("-" * 60)
    print()

    # Syntax pre-check
    warnings = OpenSCADDesigner.validate_syntax(script)
    if warnings:
        print(f"Syntax warnings: {warnings}")

    # ── Step 3: Render to STL ─────────────────────────────────────────────────
    print("Rendering to STL...")
    try:
        renderer = OpenSCADRenderer()
        mesh_path = await renderer.render(script, output_format="stl", output_dir=output_dir)
        print(f"Mesh rendered → {mesh_path}")
    except RuntimeError as e:
        print(f"Render failed: {e}")
        print("(Is OpenSCAD installed? Run: sudo apt install openscad  or  brew install openscad)")
        return

    # ── Step 4: Validate ──────────────────────────────────────────────────────
    print("\nValidating mesh...")
    report = await validate(mesh_path, auto_repair=True)

    print(f"  Manifold      : {'✓' if report.manifold.is_manifold else '✗'} {report.manifold.details}")
    print(f"  Wall thickness: {'✓' if report.wall_thickness.ok else '⚠'} min {report.wall_thickness.min_thickness_mm:.2f} mm")
    print(f"  Overhang      : {'✓' if report.overhang.ok else '⚠'} max {report.overhang.max_overhang_deg:.1f}°")

    if report.repair:
        print(f"  Repair        : {', '.join(report.repair.operations)}")

    for w in report.all_warnings:
        print(f"  ⚠  {w}")

    final = report.final_path or mesh_path
    print(f"\nDone. Final file: {final}")
    print(f"File size: {final.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    asyncio.run(main())
