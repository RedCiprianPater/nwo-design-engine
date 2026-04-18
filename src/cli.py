"""
NWO Design Engine CLI.

Usage:
    nwo-design generate "A servo bracket for MG996R" --provider anthropic
    nwo-design validate ./output/part.stl
    nwo-design serve
    nwo-design providers
"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table

console = Console()


@click.group()
def cli():
    """NWO Robotics Design Engine — AI-powered 3D part generation."""


# ── generate ──────────────────────────────────────────────────────────────────

@cli.command()
@click.argument("prompt")
@click.option("--provider", "-p", default=None, help="LLM provider (anthropic/openai/gemini/mistral/ollama/compatible)")
@click.option("--model", "-m", default=None, help="Override model for the provider")
@click.option("--backend", "-b", default=None, help="CAD backend: openscad or cadquery")
@click.option("--format", "-f", "fmt", default="stl", help="Export format: stl, obj, 3mf")
@click.option("--output", "-o", default=None, help="Output directory")
@click.option("--no-validate", is_flag=True, help="Skip validation")
@click.option("--no-repair", is_flag=True, help="Skip auto-repair")
@click.option("--show-script", is_flag=True, help="Print the generated script to stdout")
def generate(prompt, provider, model, backend, fmt, output, no_validate, no_repair, show_script):
    """Generate a 3D part from a natural language PROMPT."""
    asyncio.run(
        _generate(prompt, provider, model, backend, fmt, output, not no_validate, not no_repair, show_script)
    )


async def _generate(prompt, provider, model, backend, fmt, output_dir, validate, repair, show_script):
    from src.designer.cadquery import CadQueryDesigner
    from src.designer.openscad import OpenSCADDesigner
    from src.exporter.cadquery_renderer import CadQueryRenderer
    from src.exporter.openscad_renderer import OpenSCADRenderer
    from src.llm.registry import get_adapter
    from src.validator.pipeline import validate as run_validate

    _provider = provider or os.getenv("DEFAULT_PROVIDER", "anthropic")
    _backend = backend or os.getenv("DEFAULT_BACKEND", "openscad")
    out_dir = Path(output_dir) if output_dir else Path(os.getenv("OUTPUT_DIR", "./output"))
    out_dir.mkdir(parents=True, exist_ok=True)

    console.print(f"\n[bold]NWO Design Engine[/bold] — generating part...")
    console.print(f"  Provider : [cyan]{_provider}[/cyan]")
    console.print(f"  Backend  : [cyan]{_backend}[/cyan]")
    console.print(f"  Format   : [cyan]{fmt}[/cyan]")
    console.print(f"  Prompt   : {prompt}\n")

    # 1. LLM
    adapter = get_adapter(_provider)
    if not adapter.is_available():
        console.print(f"[red]Provider '{_provider}' is not configured. Check your .env.[/red]")
        return

    with console.status("Generating parametric script..."):
        if _backend == "openscad":
            designer = OpenSCADDesigner(adapter)
        else:
            designer = CadQueryDesigner(adapter)
        script, llm_resp = await designer.generate(prompt, model=model)

    console.print(f"[green]✓[/green] Script generated ({llm_resp.usage.get('output_tokens', '?')} tokens)")

    if show_script:
        lang = "openscad" if _backend == "openscad" else "python"
        console.print(Panel(Syntax(script, lang, theme="monokai"), title="Generated script"))

    # 2. Render
    with console.status("Rendering mesh..."):
        try:
            if _backend == "openscad":
                renderer = OpenSCADRenderer()
            else:
                renderer = CadQueryRenderer()
            mesh_path = await renderer.render(script, output_format=fmt, output_dir=out_dir)
        except Exception as e:
            console.print(f"[red]✗ Render failed:[/red] {e}")
            return

    console.print(f"[green]✓[/green] Mesh rendered → {mesh_path}")

    # 3. Validate
    if validate:
        with console.status("Validating mesh..."):
            report = await run_validate(mesh_path, auto_repair=repair)

        _print_validation(report)
        mesh_path = report.final_path or mesh_path

    console.print(f"\n[bold green]Done.[/bold green] Output: {mesh_path}\n")


def _print_validation(report):
    table = Table(title="Validation Report", show_header=True)
    table.add_column("Check", style="bold")
    table.add_column("Result")
    table.add_column("Detail")

    m = report.manifold
    table.add_row(
        "Manifold",
        "[green]PASS[/green]" if m.is_manifold else "[red]FAIL[/red]",
        m.details,
    )
    wt = report.wall_thickness
    table.add_row(
        "Wall thickness",
        "[green]OK[/green]" if wt.ok else "[yellow]WARN[/yellow]",
        f"min {wt.min_thickness_mm:.2f} mm (threshold {wt.threshold_mm:.1f} mm)",
    )
    oh = report.overhang
    table.add_row(
        "Overhang",
        "[green]OK[/green]" if oh.ok else "[yellow]WARN[/yellow]",
        f"max {oh.max_overhang_deg:.1f}° — {'needs supports' if oh.needs_supports else 'no supports needed'}",
    )
    if report.repair:
        table.add_row(
            "Repair",
            "[green]DONE[/green]" if report.repair.is_manifold_after else "[yellow]PARTIAL[/yellow]",
            ", ".join(report.repair.operations[:2]) + ("…" if len(report.repair.operations) > 2 else ""),
        )

    console.print(table)
    for w in report.all_warnings:
        console.print(f"  [yellow]⚠[/yellow]  {w}")


# ── validate ──────────────────────────────────────────────────────────────────

@cli.command()
@click.argument("file_path")
@click.option("--min-wall", default=0.8, help="Minimum wall thickness in mm")
@click.option("--max-overhang", default=45.0, help="Maximum overhang angle in degrees")
@click.option("--no-repair", is_flag=True)
def validate(file_path, min_wall, max_overhang, no_repair):
    """Validate an existing mesh FILE_PATH."""
    asyncio.run(_validate(file_path, min_wall, max_overhang, not no_repair))


async def _validate(file_path, min_wall, max_overhang, repair):
    from src.validator.pipeline import validate as run_validate

    path = Path(file_path)
    if not path.exists():
        console.print(f"[red]File not found: {file_path}[/red]")
        return

    with console.status(f"Validating {path.name}..."):
        report = await run_validate(path, auto_repair=repair, min_wall_mm=min_wall, max_overhang_deg=max_overhang)

    _print_validation(report)


# ── providers ──────────────────────────────────────────────────────────────────

@cli.command()
def providers():
    """List all configured LLM providers."""
    from src.llm.registry import list_providers

    table = Table(title="LLM Providers")
    table.add_column("Provider")
    table.add_column("Available")
    table.add_column("Default model")

    for p in list_providers():
        avail = "[green]✓[/green]" if p["available"] else "[dim]✗[/dim]"
        table.add_row(p["name"], avail, p["default_model"])

    console.print(table)


# ── serve ──────────────────────────────────────────────────────────────────────

@cli.command()
@click.option("--host", default=None, help="Host to bind")
@click.option("--port", default=None, type=int, help="Port to bind")
@click.option("--reload", is_flag=True, help="Enable auto-reload (development)")
def serve(host, port, reload):
    """Start the FastAPI server."""
    import uvicorn

    _host = host or os.getenv("API_HOST", "0.0.0.0")
    _port = port or int(os.getenv("API_PORT", "8000"))

    console.print(f"\n[bold]NWO Design Engine API[/bold] starting on http://{_host}:{_port}")
    console.print(f"  Docs: http://{_host}:{_port}/docs\n")

    uvicorn.run(
        "src.api.main:app",
        host=_host,
        port=_port,
        reload=reload,
        workers=1 if reload else int(os.getenv("API_WORKERS", "4")),
    )


if __name__ == "__main__":
    cli()
