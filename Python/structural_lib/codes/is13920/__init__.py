"""IS 13920:2016 — Ductile Detailing of Reinforced Concrete Structures.

Companion code to IS 456:2000 for seismic zones.
"""

from importlib import import_module as _import_module
from types import ModuleType as _ModuleType
from typing import TYPE_CHECKING as _TYPE_CHECKING

if _TYPE_CHECKING:
    from . import beam as beam
    from . import column as column
    from . import joint as joint

__all__ = ["beam", "column", "joint"]


def __getattr__(name: str) -> _ModuleType:
    if name in __all__:
        return _import_module(f".{name}", __name__)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
