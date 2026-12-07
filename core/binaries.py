"""Compatibility shim. The main implementation lives in core.binary_manager."""
from .binary_manager import BinaryManager, ToolStatus, TOOLS, NAME_OVERRIDES

__all__ = ["BinaryManager", "ToolStatus", "TOOLS", "NAME_OVERRIDES"]
