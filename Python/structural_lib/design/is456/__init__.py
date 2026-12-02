"""Curated IS 456 task facades."""

from __future__ import annotations

import importlib
from types import ModuleType

__all__ = [
    "beam",
    "column",
    "combined_footing",
    "deep_beam",
    "flat_slab",
    "isolated_footing",
    "slab",
    "staircase",
    "strap_footing",
    "torsion",
    "wall",
]


def __getattr__(name: str) -> ModuleType:
    if name in __all__:
        module = importlib.import_module(f".{name}", __name__)
        globals()[name] = module
        return module
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
