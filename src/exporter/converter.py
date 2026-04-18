"""
Mesh format converter.
Uses trimesh to convert between STL, OBJ, 3MF, PLY, etc.
"""

from __future__ import annotations

from pathlib import Path

SUPPORTED_INPUT = {".stl", ".obj", ".3mf", ".ply", ".off", ".amf"}
SUPPORTED_OUTPUT = {".stl", ".obj", ".3mf", ".ply", ".off"}


def convert(source: Path, target_format: str, output_dir: Path | None = None) -> Path:
    """
    Convert a mesh file to another format.

    Args:
        source: Path to the source mesh file.
        target_format: Target format string, e.g. "stl", "3mf", "obj".
        output_dir: Where to write the converted file. Defaults to same dir as source.

    Returns:
        Path to the converted file.
    """
    try:
        import trimesh
    except ImportError as e:
        raise RuntimeError("trimesh not installed. Run: pip install trimesh") from e

    suffix = f".{target_format.lower().lstrip('.')}"
    if suffix not in SUPPORTED_OUTPUT:
        raise ValueError(f"Unsupported output format '{target_format}'. Supported: {SUPPORTED_OUTPUT}")

    out_dir = output_dir or source.parent
    out_file = out_dir / (source.stem + suffix)

    mesh = trimesh.load(str(source), force="mesh")
    mesh.export(str(out_file))

    return out_file


def get_mesh_info(path: Path) -> dict:
    """
    Return basic mesh statistics without full validation.
    Fast — does not run repair or deep checks.
    """
    try:
        import trimesh
    except ImportError as e:
        raise RuntimeError("trimesh not installed.") from e

    mesh = trimesh.load(str(path), force="mesh")
    return {
        "vertices": len(mesh.vertices),
        "faces": len(mesh.faces),
        "volume_mm3": float(mesh.volume) if mesh.is_watertight else None,
        "bounding_box_mm": mesh.bounding_box.extents.tolist(),
        "is_watertight": bool(mesh.is_watertight),
    }
