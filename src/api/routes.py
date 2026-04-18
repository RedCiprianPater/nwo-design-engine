"""
FastAPI route handlers for the NWO Design Engine API.
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ..designer.cadquery import CadQueryDesigner
from ..designer.openscad import OpenSCADDesigner
from ..exporter.cadquery_renderer import CadQueryRenderer
from ..exporter.openscad_renderer import OpenSCADRenderer
from ..llm.registry import get_adapter, list_providers
from ..validator.pipeline import validate
from .models import (
    Backend,
    ErrorResponse,
    ExportRequest,
    GenerateRequest,
    GenerateResponse,
    OverhangInfo,
    ManifoldInfo,
    ProviderInfo,
    RepairInfo,
    ValidateRequest,
    ValidationInfo,
    WallThicknessInfo,
)

router = APIRouter()

OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "./output"))
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ── /design/generate ──────────────────────────────────────────────────────────

@router.post("/design/generate", response_model=GenerateResponse, tags=["Design"])
async def generate_part(req: GenerateRequest) -> GenerateResponse:
    """
    Generate a 3D-printable part from a natural language description.

    Full pipeline: LLM → parametric script → render → validate (→ repair).
    """
    job_id = str(uuid.uuid4())
    job_dir = OUTPUT_DIR / job_id
    job_dir.mkdir(parents=True)

    # 1. Get LLM adapter
    try:
        adapter = get_adapter(req.provider.value)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if not adapter.is_available():
        raise HTTPException(
            status_code=400,
            detail=f"Provider '{req.provider}' is not configured. "
                   f"Check your API key in .env.",
        )

    # 2. Generate parametric script
    try:
        if req.backend == Backend.openscad:
            designer = OpenSCADDesigner(adapter)
        else:
            designer = CadQueryDesigner(adapter)

        script, llm_response = await designer.generate(
            prompt=req.prompt,
            model=req.model,
            temperature=req.temperature,
            max_tokens=req.max_tokens,
        )
    except Exception as e:
        return GenerateResponse(
            job_id=job_id,
            status="failed",
            provider=req.provider.value,
            model=req.model or adapter.default_model(),
            backend=req.backend.value,
            script="",
            error=f"Script generation failed: {e}",
        )

    # 3. Render to mesh file
    try:
        fmt = req.export_format.value
        if req.backend == Backend.openscad:
            renderer = OpenSCADRenderer()
            mesh_path = await renderer.render(script, output_format=fmt, output_dir=job_dir)
        else:
            renderer = CadQueryRenderer()
            mesh_path = await renderer.render(script, output_format=fmt, output_dir=job_dir)
    except Exception as e:
        return GenerateResponse(
            job_id=job_id,
            status="failed",
            provider=req.provider.value,
            model=llm_response.model,
            backend=req.backend.value,
            script=script,
            llm_usage=llm_response.usage,
            error=f"Render failed: {e}",
        )

    # 4. Validate (optional)
    validation_info: ValidationInfo | None = None
    final_path = mesh_path

    if req.validate:
        try:
            report = await validate(mesh_path, auto_repair=req.auto_repair)
            final_path = report.final_path or mesh_path
            validation_info = _build_validation_info(report)
        except Exception as e:
            # Validation errors are non-fatal — still return the file
            validation_info = None

    file_url = f"/files/{job_id}/{final_path.name}"

    return GenerateResponse(
        job_id=job_id,
        status="success",
        provider=req.provider.value,
        model=llm_response.model,
        backend=req.backend.value,
        script=script,
        file_url=file_url,
        validation=validation_info,
        llm_usage=llm_response.usage,
    )


# ── /design/validate ──────────────────────────────────────────────────────────

@router.post("/design/validate", tags=["Design"])
async def validate_file(req: ValidateRequest):
    """Validate an existing mesh file."""
    path = Path(req.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"File not found: {req.file_path}")

    report = await validate(
        path,
        auto_repair=req.auto_repair,
        min_wall_mm=req.min_wall_mm,
        max_overhang_deg=req.max_overhang_deg,
    )
    return report.to_dict()


# ── /design/export ────────────────────────────────────────────────────────────

@router.post("/design/export", tags=["Design"])
async def export_script(req: ExportRequest):
    """Render a parametric script to a mesh file without LLM generation."""
    job_id = str(uuid.uuid4())
    job_dir = OUTPUT_DIR / job_id
    job_dir.mkdir(parents=True)

    fmt = req.export_format.value
    try:
        if req.backend == Backend.openscad:
            renderer = OpenSCADRenderer()
        else:
            renderer = CadQueryRenderer()

        mesh_path = await renderer.render(req.script, output_format=fmt, output_dir=job_dir)
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))

    return {
        "job_id": job_id,
        "file_url": f"/files/{job_id}/{mesh_path.name}",
    }


# ── /design/providers ────────────────────────────────────────────────────────

@router.get("/design/providers", response_model=list[ProviderInfo], tags=["Design"])
async def get_providers() -> list[ProviderInfo]:
    """List all LLM providers and their availability."""
    return [ProviderInfo(**p) for p in list_providers()]


# ── /files/{job_id}/{filename} ────────────────────────────────────────────────

@router.get("/files/{job_id}/{filename}", tags=["Files"])
async def download_file(job_id: str, filename: str):
    """Download a generated mesh file."""
    file_path = OUTPUT_DIR / job_id / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(str(file_path), filename=filename)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _build_validation_info(report) -> ValidationInfo:
    return ValidationInfo(
        passed=report.passed,
        manifold=ManifoldInfo(
            is_manifold=report.manifold.is_manifold,
            is_watertight=report.manifold.is_watertight,
            open_edges=report.manifold.open_edges,
            details=report.manifold.details,
        ),
        wall_thickness=WallThicknessInfo(
            ok=report.wall_thickness.ok,
            min_mm=report.wall_thickness.min_thickness_mm,
            mean_mm=report.wall_thickness.mean_thickness_mm,
            thin_face_ratio=report.wall_thickness.thin_face_ratio,
            threshold_mm=report.wall_thickness.threshold_mm,
        ),
        overhang=OverhangInfo(
            ok=report.overhang.ok,
            max_deg=report.overhang.max_overhang_deg,
            needs_supports=report.overhang.needs_supports,
            overhang_face_ratio=report.overhang.overhang_face_ratio,
        ),
        repair=RepairInfo(
            performed=report.repair is not None,
            is_manifold_after=report.repair.is_manifold_after if report.repair else None,
            operations=report.repair.operations if report.repair else [],
        ),
        warnings=report.all_warnings,
    )
