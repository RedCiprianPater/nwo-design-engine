"""
Pydantic request and response models for the FastAPI layer.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ── Enums ──────────────────────────────────────────────────────────────────────

class Provider(str, Enum):
    anthropic = "anthropic"
    openai = "openai"
    gemini = "gemini"
    mistral = "mistral"
    ollama = "ollama"
    compatible = "compatible"


class Backend(str, Enum):
    openscad = "openscad"
    cadquery = "cadquery"


class ExportFormat(str, Enum):
    stl = "stl"
    obj = "obj"
    three_mf = "3mf"


# ── Request models ─────────────────────────────────────────────────────────────

class GenerateRequest(BaseModel):
    prompt: str = Field(
        ...,
        description="Natural language description of the robot part to design.",
        example="A servo bracket for MG996R, 4mm mounting holes, 30% infill tolerance, PLA",
        min_length=10,
    )
    provider: Provider = Field(
        default=Provider.anthropic,
        description="LLM provider to use for script generation.",
    )
    model: str | None = Field(
        default=None,
        description="Override the default model for the chosen provider.",
    )
    backend: Backend = Field(
        default=Backend.openscad,
        description="CAD backend to use for parametric script generation.",
    )
    export_format: ExportFormat = Field(
        default=ExportFormat.stl,
        description="Mesh export format.",
    )
    validate: bool = Field(
        default=True,
        description="Run validation (manifold, wall thickness, overhang) after rendering.",
    )
    auto_repair: bool = Field(
        default=True,
        description="Attempt automatic mesh repair if validation fails.",
    )
    temperature: float = Field(
        default=0.2,
        ge=0.0,
        le=1.0,
        description="LLM sampling temperature. Lower = more deterministic.",
    )
    max_tokens: int = Field(
        default=4096,
        ge=512,
        le=16384,
    )


class ValidateRequest(BaseModel):
    file_path: str = Field(..., description="Path to an already-uploaded STL/3MF file.")
    min_wall_mm: float = Field(default=0.8, ge=0.1)
    max_overhang_deg: float = Field(default=45.0, ge=0.0, le=90.0)
    auto_repair: bool = Field(default=True)


class ExportRequest(BaseModel):
    script: str = Field(..., description="Parametric script to render.")
    backend: Backend = Field(default=Backend.openscad)
    export_format: ExportFormat = Field(default=ExportFormat.stl)


# ── Response models ────────────────────────────────────────────────────────────

class ManifoldInfo(BaseModel):
    is_manifold: bool
    is_watertight: bool
    open_edges: int
    details: str


class WallThicknessInfo(BaseModel):
    ok: bool
    min_mm: float
    mean_mm: float
    thin_face_ratio: float
    threshold_mm: float


class OverhangInfo(BaseModel):
    ok: bool
    max_deg: float
    needs_supports: bool
    overhang_face_ratio: float


class RepairInfo(BaseModel):
    performed: bool
    is_manifold_after: bool | None
    operations: list[str]


class ValidationInfo(BaseModel):
    passed: bool
    manifold: ManifoldInfo
    wall_thickness: WallThicknessInfo
    overhang: OverhangInfo
    repair: RepairInfo
    warnings: list[str]


class GenerateResponse(BaseModel):
    job_id: str
    status: str   # "success" | "failed"
    provider: str
    model: str
    backend: str
    script: str
    file_url: str | None = None
    validation: ValidationInfo | None = None
    llm_usage: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None


class ProviderInfo(BaseModel):
    name: str
    available: bool
    default_model: str


class ErrorResponse(BaseModel):
    error: str
    detail: str | None = None
