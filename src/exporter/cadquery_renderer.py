"""
CadQuery headless renderer.
Executes a CadQuery Python script in a subprocess and captures the output file.
"""

from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path


class CadQueryRenderer:
    """
    Renders CadQuery scripts by executing them as Python scripts.
    The script must write its output to the `output_path` variable.
    """

    def __init__(self, python_bin: str | None = None) -> None:
        self.python_bin = python_bin or sys.executable

    async def render(
        self,
        script: str,
        output_format: str = "stl",
        output_dir: Path | None = None,
        timeout: float = 120.0,
    ) -> Path:
        """
        Execute a CadQuery script and return the path to the exported file.

        Args:
            script: CadQuery Python source code.
            output_format: "stl" | "step" | "3mf"
            output_dir: Where to write the output. Uses a temp dir if None.
            timeout: Max seconds to allow the script to run.

        Returns:
            Path to the exported mesh file.
        """
        work_dir = Path(tempfile.mkdtemp()) if output_dir is None else output_dir
        work_dir.mkdir(parents=True, exist_ok=True)

        out_file = work_dir / f"part.{output_format.lower()}"
        py_file = work_dir / "part.py"

        # Inject the output_path override at the top of the script
        injected = f'output_path = r"{out_file}"\n' + script
        py_file.write_text(injected, encoding="utf-8")

        proc = await asyncio.create_subprocess_exec(
            self.python_bin, str(py_file),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=str(work_dir),
        )

        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            proc.kill()
            raise RuntimeError(f"CadQuery render timed out after {timeout}s")

        if proc.returncode != 0:
            err = stderr.decode(errors="replace").strip()
            raise RuntimeError(f"CadQuery render failed (exit {proc.returncode}):\n{err}")

        if not out_file.exists():
            raise RuntimeError(
                "CadQuery script exited successfully but no output file was created. "
                "Check that the script ends with: cq.exporters.export(result, output_path)"
            )

        return out_file
