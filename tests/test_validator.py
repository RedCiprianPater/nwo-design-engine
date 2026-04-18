"""
Tests for the validator pipeline.
Creates synthetic meshes in memory to avoid needing real rendered files.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np
import pytest


def _make_cube_stl(path: Path, size: float = 10.0) -> Path:
    """Write a simple watertight cube STL to disk."""
    try:
        import trimesh
    except ImportError:
        pytest.skip("trimesh not installed")

    mesh = trimesh.creation.box(extents=[size, size, size])
    mesh.export(str(path))
    return path


def _make_open_mesh_stl(path: Path) -> Path:
    """Write a non-manifold (open) mesh STL."""
    try:
        import trimesh
    except ImportError:
        pytest.skip("trimesh not installed")

    mesh = trimesh.creation.box(extents=[10.0, 10.0, 10.0])
    # Remove one face to make it non-manifold
    mesh.faces = mesh.faces[:-2]
    mesh.export(str(path))
    return path


@pytest.mark.asyncio
async def test_validate_watertight_cube_passes():
    from src.validator.pipeline import validate

    with tempfile.TemporaryDirectory() as tmp:
        stl = _make_cube_stl(Path(tmp) / "cube.stl")
        report = await validate(stl, auto_repair=False)

    assert report.manifold.is_watertight
    assert report.passed


@pytest.mark.asyncio
async def test_validate_open_mesh_fails_manifold():
    from src.validator.pipeline import validate

    with tempfile.TemporaryDirectory() as tmp:
        stl = _make_open_mesh_stl(Path(tmp) / "open.stl")
        report = await validate(stl, auto_repair=False)

    assert not report.manifold.is_manifold


@pytest.mark.asyncio
async def test_validate_with_repair_attempts_fix():
    from src.validator.pipeline import validate

    with tempfile.TemporaryDirectory() as tmp:
        stl = _make_open_mesh_stl(Path(tmp) / "open.stl")
        report = await validate(stl, auto_repair=True)

    assert report.repair is not None
    assert len(report.repair.operations) > 0


@pytest.mark.asyncio
async def test_wall_thickness_large_cube_passes():
    from src.validator.wall_thickness import check_wall_thickness

    with tempfile.TemporaryDirectory() as tmp:
        stl = _make_cube_stl(Path(tmp) / "big.stl", size=20.0)
        result = check_wall_thickness(stl, min_thickness_mm=0.8)

    # A solid 20mm cube should easily pass wall thickness
    assert result.min_thickness_mm > 0.8


@pytest.mark.asyncio
async def test_overhang_flat_box_no_overhangs():
    """A flat box sitting on build plate has no significant overhangs."""
    from src.validator.overhang import check_overhangs

    with tempfile.TemporaryDirectory() as tmp:
        stl = _make_cube_stl(Path(tmp) / "flat.stl", size=10.0)
        result = check_overhangs(stl, max_angle_deg=45.0)

    # A cube has its bottom face pointing down at 90° — that's a floor, not an overhang
    # The top face points up, the sides are vertical
    # We expect no supports needed for a simple box
    assert not result.needs_supports


def test_validation_report_to_dict():
    """to_dict() produces a JSON-serialisable structure."""
    import asyncio
    import json

    with tempfile.TemporaryDirectory() as tmp:
        stl = _make_cube_stl(Path(tmp) / "cube.stl")

        async def _run():
            from src.validator.pipeline import validate
            return await validate(stl)

        report = asyncio.run(_run())

    d = report.to_dict()
    # Must be JSON serialisable
    serialised = json.dumps(d)
    assert "passed" in serialised
    assert "manifold" in serialised
