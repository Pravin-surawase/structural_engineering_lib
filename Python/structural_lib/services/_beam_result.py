"""Keep supplied-beam projections bound to the original checked evidence."""

from __future__ import annotations

import hashlib
import json
from abc import ABC, abstractmethod
from copy import deepcopy
from dataclasses import dataclass, field, replace
from typing import Any, Self

from structural_lib.core.errors import InputContractError, InputIssueV1


@dataclass(frozen=True, kw_only=True)
class _CheckedBeamResult(ABC):
    """Bind the complete public payload, including nested mutable checks."""

    _artifact_basis: str | None = field(default=None, repr=False, compare=False)

    @abstractmethod
    def _payload(self) -> dict[str, Any]: ...

    def _digest(self) -> str:
        body = json.dumps(
            self._payload(), sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        return hashlib.sha256(body.encode()).hexdigest()

    def _bind(self) -> Self:
        return replace(self, _artifact_basis=self._digest())

    def _matches_source(self) -> bool:
        try:
            return self._artifact_basis == self._digest()
        except (KeyError, TypeError, ValueError, AttributeError):
            return False

    def _require_bound(self) -> None:
        if not self._matches_source():
            raise InputContractError(
                (
                    InputIssueV1(
                        code="CONSUMER_RESULT_NOT_ACCEPTED",
                        path="result",
                        message="Recheck beam inputs and results before exporting changed or stale data.",
                    ),
                )
            )

    def to_dict(self) -> dict[str, Any]:
        """Return a detached projection of the original calculation."""
        self._require_bound()
        return deepcopy(self._payload())
