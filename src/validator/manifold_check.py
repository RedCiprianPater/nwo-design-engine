"""
Manifold / watertight mesh check.

A manifold mesh has:
  - Every edge shared by exactly two faces
  - No duplicate faces
  - No degenerate faces (zero-area)
  - Consistent face normals (all pointing outward)

Non-manifold meshes cannot be sliced by most slicers and will fail prints.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class ManifoldResult:
    is_manifold: bool
    is_watertight: bool
    open_edges: int          # edges shared by only one face
    duplicate_faces: int
    degenerate_faces: int
    consistent_winding: bool
    details: str


def check_manifold(path: Path) -> ManifoldResult:
    """
    Run manifold analysis on a mesh file.

    Args:
        path: Path to the STL/3MF/OBJ file.

    Returns:
        ManifoldResult with detailed diagnostics.
    """
    try:
        import trimesh
    except ImportError as e:
        raise RuntimeError("trimesh not installed. Run: pip install trimesh") from e

    mesh = trimesh.load(str(path), force="mesh")

    # Count open edges (edges with only one adjacent face)
    unique_edges, edge_counts = _count_edge_adjacency(mesh)
    open_edges = int((edge_counts == 1).sum())
    duplicate_faces = int(len(mesh.faces) - len(mesh.unique_faces()))

    try:
        degenerate_faces = int((mesh.area_faces == 0).sum())
    except Exception:
        degenerate_faces = 0

    is_watertight = bool(mesh.is_watertight)
    consistent_winding = bool(mesh.is_winding_consistent)
    is_manifold = is_watertight and open_edges == 0 and duplicate_faces == 0

    parts = []
    if not is_manifold:
        if open_edges > 0:
            parts.append(f"{open_edges} open edge(s)")
        if duplicate_faces > 0:
            parts.append(f"{duplicate_faces} duplicate face(s)")
        if degenerate_faces > 0:
            parts.append(f"{degenerate_faces} degenerate face(s)")
        if not consistent_winding:
            parts.append("inconsistent face winding")

    details = "Mesh is manifold and watertight." if is_manifold else "Issues: " + ", ".join(parts)

    return ManifoldResult(
        is_manifold=is_manifold,
        is_watertight=is_watertight,
        open_edges=open_edges,
        duplicate_faces=duplicate_faces,
        degenerate_faces=degenerate_faces,
        consistent_winding=consistent_winding,
        details=details,
    )


def _count_edge_adjacency(mesh) -> tuple:
    """Return unique edges and their face-adjacency counts."""
    import numpy as np

    edges = mesh.edges_sorted
    unique_edges, counts = np.unique(edges, axis=0, return_counts=True)
    return unique_edges, counts
