"""Application-layer public workflow exports."""

from importlib import import_module as _import_module
from typing import TYPE_CHECKING as _TYPE_CHECKING
from typing import Any as _Any

if _TYPE_CHECKING:
    from .combined_footing_api import (
        SymmetricCombinedFootingDesignInput as SymmetricCombinedFootingDesignInput,
    )
    from .combined_footing_api import (
        SymmetricCombinedFootingDesignProvenance as SymmetricCombinedFootingDesignProvenance,
    )
    from .combined_footing_api import (
        SymmetricCombinedFootingDesignResult as SymmetricCombinedFootingDesignResult,
    )
    from .combined_footing_api import (
        SymmetricCombinedFootingDesignStatus as SymmetricCombinedFootingDesignStatus,
    )
    from .combined_footing_api import (
        design_symmetric_combined_footing_is456 as design_symmetric_combined_footing_is456,
    )
    from .gravity_loads import (
        GravityBalanceBoundaryV1 as GravityBalanceBoundaryV1,
    )
    from .gravity_loads import (
        GravityBalanceV1 as GravityBalanceV1,
    )
    from .gravity_loads import (
        GravityCombinationActionV1 as GravityCombinationActionV1,
    )
    from .gravity_loads import (
        GravityCombinationContributionV1 as GravityCombinationContributionV1,
    )
    from .gravity_loads import (
        GravityLedgerEntryV1 as GravityLedgerEntryV1,
    )
    from .gravity_loads import (
        GravityLedgerStageV1 as GravityLedgerStageV1,
    )
    from .gravity_loads import (
        GravityLoadLedgerError as GravityLoadLedgerError,
    )
    from .gravity_loads import (
        GravityLoadLedgerV1 as GravityLoadLedgerV1,
    )
    from .gravity_loads import (
        build_gravity_load_ledger_v1 as build_gravity_load_ledger_v1,
    )
    from .strap_footing_api import (
        PropertyLineStrapFootingDesignInput as PropertyLineStrapFootingDesignInput,
    )
    from .strap_footing_api import (
        PropertyLineStrapFootingDesignProvenance as PropertyLineStrapFootingDesignProvenance,
    )
    from .strap_footing_api import (
        PropertyLineStrapFootingDesignResult as PropertyLineStrapFootingDesignResult,
    )
    from .strap_footing_api import (
        PropertyLineStrapFootingDesignStatus as PropertyLineStrapFootingDesignStatus,
    )
    from .strap_footing_api import (
        design_property_line_strap_footing_is456 as design_property_line_strap_footing_is456,
    )

_EXPORT_OWNERS = {
    ".combined_footing_api": (
        "SymmetricCombinedFootingDesignInput",
        "SymmetricCombinedFootingDesignProvenance",
        "SymmetricCombinedFootingDesignResult",
        "SymmetricCombinedFootingDesignStatus",
        "design_symmetric_combined_footing_is456",
    ),
    ".gravity_loads": (
        "GravityBalanceBoundaryV1",
        "GravityBalanceV1",
        "GravityCombinationActionV1",
        "GravityCombinationContributionV1",
        "GravityLedgerEntryV1",
        "GravityLedgerStageV1",
        "GravityLoadLedgerError",
        "GravityLoadLedgerV1",
        "build_gravity_load_ledger_v1",
    ),
    ".strap_footing_api": (
        "PropertyLineStrapFootingDesignInput",
        "PropertyLineStrapFootingDesignProvenance",
        "PropertyLineStrapFootingDesignResult",
        "PropertyLineStrapFootingDesignStatus",
        "design_property_line_strap_footing_is456",
    ),
}
_LAZY_EXPORTS = {
    name: owner for owner, names in _EXPORT_OWNERS.items() for name in names
}
__all__ = list(_LAZY_EXPORTS)


def __getattr__(name: str) -> _Any:
    owner = _LAZY_EXPORTS.get(name)
    if owner is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(_import_module(owner, __name__), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | _LAZY_EXPORTS.keys())
