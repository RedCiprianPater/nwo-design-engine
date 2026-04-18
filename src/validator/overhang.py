"""
Overhang angle analyser.

FDM printers can typically bridge up to 45° overhang without supports.
This module flags faces that exceed the threshold angle from vertical.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class OverhangResult:
    ok: bool
    max_overhang_deg: float
    overhang_face_ratio: float   # fraction of faces exceeding threshold
    threshold_deg: float
    needs_supports: bool
    warnings: list[str]


def check_overhangs(
    path: Path,
    max_angle_deg: float = 45.0,
) -> OverhangResult:
    """
    Analyse mesh faces for overhang angles relative to the build plate (Z-up).

    A face normal pointing downward means that face is an overhang.
    The overhang angle is measured from the horizontal plane.

    Args:
        path: Path to mesh file.
        max_angle_deg: Maximum acceptable overhang angle (0° = vertical, 90° = flat horizontal).

    Returns:
        OverhangResult with statistics and support recommendation.
    """
    try:
        import numpy as np
        import trimesh
    except ImportError as e:
        raise RuntimeError("trimesh / numpy not installed.") from e

    mesh = trimesh.load(str(path), force="mesh")

    if len(mesh.faces) == 0:
        return OverhangResult(
            ok=False,
            max_overhang_deg=0.0,
            overhang_face_ratio=0.0,
            threshold_deg=max_angle_deg,
            needs_supports=False,
            warnings=["Mesh has no faces"],
        )

    normals = mesh.face_normals  # shape (N, 3), unit vectors

    # Z-component of face normals: negative means facing down (overhang)
    z_components = normals[:, 2]

    # Overhang angle from horizontal: arcsin(|z_component|) for downward-facing faces
    # A face is an overhang only when z < 0 (facing downward)
    downward_mask = z_components < 0

    if not downward_mask.any():
        return OverhangResult(
            ok=True,
            max_overhang_deg=0.0,
            overhang_face_ratio=0.0,
            threshold_deg=max_angle_deg,
            needs_supports=False,
            warnings=[],
        )

    # Angle from horizontal = arcsin(|z|) in degrees
    angles_deg = np.degrees(np.arcsin(np.abs(z_components[downward_mask])))

    max_overhang = float(angles_deg.max())
    overhang_face_ratio = float((angles_deg > max_angle_deg).sum() / len(mesh.faces))
    needs_supports = max_overhang > max_angle_deg

    warnings = []
    ok = not needs_supports

    if needs_supports:
        warnings.append(
            f"Maximum overhang angle {max_overhang:.1f}° exceeds the {max_angle_deg:.0f}° threshold. "
            "Supports will likely be required."
        )
        if overhang_face_ratio > 0.3:
            warnings.append(
                f"{overhang_face_ratio * 100:.0f}% of faces are steep overhangs — "
                "consider redesigning with chamfers or fillets to reduce support material."
            )

    return OverhangResult(
        ok=ok,
        max_overhang_deg=round(max_overhang, 2),
        overhang_face_ratio=round(overhang_face_ratio, 4),
        threshold_deg=max_angle_deg,
        needs_supports=needs_supports,
        warnings=warnings,
    )
