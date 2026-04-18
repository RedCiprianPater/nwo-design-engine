"""Tests for the OpenSCAD designer (script cleaning, syntax validation)."""

from __future__ import annotations

import pytest

from src.designer.openscad import OpenSCADDesigner


def test_clean_script_strips_markdown_fence():
    raw = "```openscad\n$fn = 64;\ncube([10, 10, 10]);\n```"
    cleaned = OpenSCADDesigner._clean_script(raw)
    assert "```" not in cleaned
    assert "$fn = 64;" in cleaned


def test_clean_script_strips_prose_prefix():
    raw = "Here is the OpenSCAD script:\n\n// Part: bracket\n$fn = 64;\ncube([10,10,10]);"
    cleaned = OpenSCADDesigner._clean_script(raw)
    assert cleaned.startswith("// Part:")


def test_validate_syntax_warns_missing_fn():
    script = "cube([10, 10, 10]);"
    warnings = OpenSCADDesigner.validate_syntax(script)
    assert any("$fn" in w for w in warnings)


def test_validate_syntax_warns_unbalanced_braces():
    script = "$fn = 64;\nmodule foo() {\n  cube([1,1,1]);\n"  # missing closing brace
    warnings = OpenSCADDesigner.validate_syntax(script)
    assert any("brace" in w.lower() for w in warnings)


def test_validate_syntax_clean_script():
    script = """
$fn = 64;
// Part: cube
module part() {
    cube([10, 10, 10]);
}
part();
"""
    warnings = OpenSCADDesigner.validate_syntax(script)
    # Should have no warnings for a clean script
    assert len(warnings) == 0
