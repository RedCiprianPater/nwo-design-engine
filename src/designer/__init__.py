"""
Designer package — generates parametric CAD scripts from natural language.
"""

from .cadquery import CadQueryDesigner
from .openscad import OpenSCADDesigner

__all__ = ["OpenSCADDesigner", "CadQueryDesigner"]
