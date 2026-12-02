"""Curated task facades for external library users."""

from __future__ import annotations

import importlib
from types import ModuleType

__all__ = ["is456"]


def __getattr__(name: str) -> ModuleType:
    if name == "is456":
        module = importlib.import_module(".is456", __name__)
        globals()[name] = module
        return module
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
