"""
OpenSCAD headless renderer.
Calls the OpenSCAD binary with --headless to convert a .scad script to STL/OBJ/3MF.
"""

from __future__ import annotations

import asyncio
import os
import shutil
import tempfile
from pathlib import Path

_DEFAULT_BIN = os.getenv("OPENSCAD_BIN", "openscad")

# OpenSCAD --export-format values
_FORMAT_MAP = {
    "stl": "stl",
    "obj": "off",   # OpenSCAD uses OFF for OBJ-like; we convert after if needed
    "3mf": "3mf",
    "amf": "amf",
}


class OpenSCADRenderer:
    """
    Renders OpenSCAD scripts to mesh files using the OpenSCAD binary.

    Raises:
        RuntimeError: If OpenSCAD binary is not found or rendering fails.
    """

    def __init__(self, openscad_bin: str = _DEFAULT_BIN) -> None:
        self.bin = openscad_bin
        self._check_binary()

    def _check_binary(self) -> None:
        if not shutil.which(self.bin):
            raise RuntimeError(
                f"OpenSCAD binary not found at '{self.bin}'. "
                "Install OpenSCAD (https://openscad.org/downloads.html) "
                "or set OPENSCAD_BIN in your .env"
            )

    async def render(
        self,
        script: str,
        output_format: str = "stl",
        output_dir: Path | None = None,
        timeout: float = 120.0,
    ) -> Path:
        """
        Render a script string to a mesh file.

        Args:
            script: The OpenSCAD source code.
            output_format: "stl" | "3mf" | "amf"
            output_dir: Where to write the output file. Uses a temp dir if None.
            timeout: Maximum seconds to wait for OpenSCAD.

        Returns:
            Path to the rendered file.
        """
        fmt = _FORMAT_MAP.get(output_format.lower(), "stl")
        work_dir = Path(tempfile.mkdtemp()) if output_dir is None else output_dir
        work_dir.mkdir(parents=True, exist_ok=True)

        scad_file = work_dir / "part.scad"
        out_file = work_dir / f"part.{output_format.lower()}"

        scad_file.write_text(script, encoding="utf-8")

        cmd = [
            self.bin,
            "--headless",
            f"--export-format={fmt}",
            "-o", str(out_file),
            str(scad_file),
        ]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            proc.kill()
            raise RuntimeError(f"OpenSCAD render timed out after {timeout}s")

        if proc.returncode != 0:
            err = stderr.decode(errors="replace").strip()
            raise RuntimeError(f"OpenSCAD render failed (exit {proc.returncode}):\n{err}")

        if not out_file.exists():
            raise RuntimeError("OpenSCAD exited successfully but output file was not created")

        return out_file

    async def render_file(
        self,
        scad_path: Path,
        output_format: str = "stl",
        output_dir: Path | None = None,
        timeout: float = 120.0,
    ) -> Path:
        """Render from an existing .scad file on disk."""
        script = scad_path.read_text(encoding="utf-8")
        return await self.render(script, output_format, output_dir, timeout)
