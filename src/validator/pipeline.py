"""
Full validation pipeline.
Orchestrates manifold check, wall thickness, overhang, and optional repair.
This is the main entry point for the validator package.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from .manifold_check import ManifoldResult, check_manifold
from .overhang import OverhangResult, check_overhangs
from .repair import RepairResult, repair_mesh
from .wall_thickness import WallThicknessResult, check_wall_thickness

_MIN_WALL_MM = float(os.getenv("MIN_WALL_THICKNESS_MM", "0.8"))
_MAX_OVERHANG_DEG = float(os.getenv("MAX_OVERHANG_ANGLE_DEG", "45.0"))
_AUTO_REPAIR = os.getenv("AUTO_REPAIR", "true").lower() == "true"


@dataclass
class ValidationReport:
    path: Path
    passed: bool
    manifold: ManifoldResult
    wall_thickness: WallThicknessResult
    overhang: OverhangResult
    repair: RepairResult | None = None
    all_warnings: list[str] = field(default_factory=list)
    final_path: Path | None = None   # Path to the (possibly repaired) file

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "file": str(self.final_path or self.path),
            "manifold": {
                "is_manifold": self.manifold.is_manifold,
                "is_watertight": self.manifold.is_watertight,
                "open_edges": self.manifold.open_edges,
                "details": self.manifold.details,
            },
            "wall_thickness": {
                "ok": self.wall_thickness.ok,
                "min_mm": self.wall_thickness.min_thickness_mm,
                "mean_mm": self.wall_thickness.mean_thickness_mm,
                "thin_face_ratio": self.wall_thickness.thin_face_ratio,
                "threshold_mm": self.wall_thickness.threshold_mm,
            },
            "overhang": {
                "ok": self.overhang.ok,
                "max_deg": self.overhang.max_overhang_deg,
                "needs_supports": self.overhang.needs_supports,
                "overhang_face_ratio": self.overhang.overhang_face_ratio,
            },
            "repair": {
                "performed": self.repair is not None,
                "is_manifold_after": self.repair.is_manifold_after if self.repair else None,
                "operations": self.repair.operations if self.repair else [],
            },
            "warnings": self.all_warnings,
        }


async def validate(
    path: Path,
    auto_repair: bool = _AUTO_REPAIR,
    min_wall_mm: float = _MIN_WALL_MM,
    max_overhang_deg: float = _MAX_OVERHANG_DEG,
) -> ValidationReport:
    """
    Run full validation on a mesh file.

    Args:
        path: Path to the mesh file (STL, 3MF, OBJ).
        auto_repair: If True, attempt repair when manifold check fails.
        min_wall_mm: Minimum wall thickness threshold.
        max_overhang_deg: Maximum overhang angle threshold.

    Returns:
        ValidationReport with full diagnostics and a final_path pointing to the
        (possibly repaired) file to use downstream.
    """
    import asyncio

    # Run all checks concurrently
    manifold_result, wall_result, overhang_result = await asyncio.gather(
        asyncio.get_event_loop().run_in_executor(None, check_manifold, path),
        asyncio.get_event_loop().run_in_executor(None, check_wall_thickness, path, min_wall_mm),
        asyncio.get_event_loop().run_in_executor(None, check_overhangs, path, max_overhang_deg),
    )

    # Collect all warnings
    all_warnings: list[str] = []
    all_warnings.extend(wall_result.warnings)
    all_warnings.extend(overhang_result.warnings)
    if not manifold_result.is_manifold:
        all_warnings.append(manifold_result.details)

    # Attempt repair if needed and enabled
    repair_result: RepairResult | None = None
    final_path = path

    if not manifold_result.is_manifold and auto_repair:
        repaired_path = path.parent / f"{path.stem}_repaired{path.suffix}"
        repair_result = await asyncio.get_event_loop().run_in_executor(
            None, repair_mesh, path, repaired_path
        )
        final_path = repair_result.output_path
        if repair_result.is_manifold_after:
            all_warnings.append("Mesh was automatically repaired and is now manifold.")
        else:
            all_warnings.append("Automatic repair attempted but mesh is still not fully manifold.")

    # Overall pass/fail
    # Wall thickness and overhang are warnings, not hard failures
    # Manifold after repair is the hard gate
    manifold_ok = manifold_result.is_manifold or (
        repair_result is not None and repair_result.is_manifold_after
    )
    passed = manifold_ok

    return ValidationReport(
        path=path,
        passed=passed,
        manifold=manifold_result,
        wall_thickness=wall_result,
        overhang=overhang_result,
        repair=repair_result,
        all_warnings=all_warnings,
        final_path=final_path,
    )
