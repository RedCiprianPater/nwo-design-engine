"""
Wall thickness analyser.

For FDM printing, walls thinner than ~0.8 mm (2 × 0.4 mm nozzle width)
will either not print or will be extremely fragile.
This module samples ray-cast thickness across the mesh surface.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class WallThicknessResult:
    ok: bool
    min_thickness_mm: float
    mean_thickness_mm: float
    thin_face_ratio: float     # fraction of faces below minimum threshold
    threshold_mm: float
    warnings: list[str]


def check_wall_thickness(
    path: Path,
    min_thickness_mm: float = 0.8,
    sample_count: int = 2000,
) -> WallThicknessResult:
    """
    Sample wall thickness by ray-casting inward from face centres.

    Args:
        path: Path to mesh file.
        min_thickness_mm: Minimum acceptable wall thickness.
        sample_count: Number of faces to sample (reduces compute on dense meshes).

    Returns:
        WallThicknessResult with statistics and warnings.
    """
    try:
        import numpy as np
        import trimesh
    except ImportError as e:
        raise RuntimeError("trimesh / numpy not installed.") from e

    mesh = trimesh.load(str(path), force="mesh")

    if len(mesh.faces) == 0:
        return WallThicknessResult(
            ok=False,
            min_thickness_mm=0.0,
            mean_thickness_mm=0.0,
            thin_face_ratio=1.0,
            threshold_mm=min_thickness_mm,
            warnings=["Mesh has no faces — cannot analyse wall thickness"],
        )

    # Sample a subset of faces for performance
    face_count = len(mesh.faces)
    indices = np.random.choice(face_count, min(sample_count, face_count), replace=False)

    # Ray origins: face centroids, slightly offset inward along face normals
    origins = mesh.triangles_center[indices]
    inward_normals = -mesh.face_normals[indices]

    # Small offset to avoid self-intersection at origin
    offset_origins = origins + inward_normals * 0.01

    # Cast rays inward
    locations, ray_indices, _ = mesh.ray.intersects_location(
        ray_origins=offset_origins,
        ray_directions=inward_normals,
    )

    thicknesses = []
    if len(locations) > 0:
        for i, ray_idx in enumerate(np.unique(ray_indices)):
            hit_mask = ray_indices == ray_idx
            hits = locations[hit_mask]
            origin = offset_origins[ray_idx]
            dists = np.linalg.norm(hits - origin, axis=1)
            if len(dists) > 0:
                thicknesses.append(float(dists.min()))

    if not thicknesses:
        # Fallback: use bounding box shortest dimension / 4 as rough estimate
        extents = mesh.bounding_box.extents
        estimated = float(extents.min()) / 4.0
        thicknesses = [estimated]

    thicknesses_arr = np.array(thicknesses)
    min_t = float(thicknesses_arr.min())
    mean_t = float(thicknesses_arr.mean())
    thin_ratio = float((thicknesses_arr < min_thickness_mm).mean())

    warnings = []
    ok = True

    if min_t < min_thickness_mm:
        ok = False
        warnings.append(
            f"Minimum wall thickness {min_t:.2f} mm is below the {min_thickness_mm:.1f} mm threshold. "
            "This may not print reliably with a 0.4 mm nozzle."
        )

    if thin_ratio > 0.1:
        warnings.append(
            f"{thin_ratio * 100:.0f}% of sampled faces are below the minimum thickness."
        )

    return WallThicknessResult(
        ok=ok,
        min_thickness_mm=round(min_t, 3),
        mean_thickness_mm=round(mean_t, 3),
        thin_face_ratio=round(thin_ratio, 4),
        threshold_mm=min_thickness_mm,
        warnings=warnings,
    )
