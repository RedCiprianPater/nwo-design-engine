"""
Mesh repair module.

Attempts to fix common mesh issues that would prevent slicing:
  - Fill holes (open edges)
  - Remove duplicate / degenerate faces
  - Fix face winding consistency
  - Remove isolated vertices

Uses trimesh's built-in repair utilities.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class RepairResult:
    repaired: bool
    is_manifold_after: bool
    operations: list[str]   # Human-readable list of operations performed
    output_path: Path


def repair_mesh(path: Path, output_path: Path | None = None) -> RepairResult:
    """
    Attempt automatic mesh repair and write the result to disk.

    Args:
        path: Path to the source mesh file.
        output_path: Where to write the repaired file.
                     Defaults to <stem>_repaired.<ext> in the same directory.

    Returns:
        RepairResult describing what was done.
    """
    try:
        import trimesh
        import trimesh.repair as trep
    except ImportError as e:
        raise RuntimeError("trimesh not installed. Run: pip install trimesh") from e

    mesh = trimesh.load(str(path), force="mesh")
    operations: list[str] = []

    was_manifold = mesh.is_watertight

    # 1. Remove duplicate faces
    before_faces = len(mesh.faces)
    mesh.remove_duplicate_faces()
    after_faces = len(mesh.faces)
    if after_faces < before_faces:
        operations.append(f"Removed {before_faces - after_faces} duplicate face(s)")

    # 2. Remove degenerate (zero-area) faces
    mesh.remove_degenerate_faces()
    operations.append("Removed degenerate faces (if any)")

    # 3. Remove unreferenced vertices
    mesh.remove_unreferenced_vertices()
    operations.append("Removed unreferenced vertices")

    # 4. Fix face winding consistency
    if not mesh.is_winding_consistent:
        trep.fix_winding(mesh)
        operations.append("Fixed face winding consistency")

    # 5. Fill holes
    if not mesh.is_watertight:
        trep.fill_holes(mesh)
        if mesh.is_watertight:
            operations.append("Filled holes — mesh is now watertight")
        else:
            operations.append("Attempted hole fill (mesh still not fully watertight)")

    # 6. Fix normals
    trep.fix_normals(mesh)
    operations.append("Recalculated face normals")

    # Determine output path
    if output_path is None:
        output_path = path.parent / f"{path.stem}_repaired{path.suffix}"

    mesh.export(str(output_path))

    return RepairResult(
        repaired=mesh.is_watertight != was_manifold or bool(operations),
        is_manifold_after=bool(mesh.is_watertight),
        operations=operations,
        output_path=output_path,
    )
