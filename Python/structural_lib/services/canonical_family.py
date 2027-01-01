# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Shared result and error boundary for curated family facades.

This module contains transport construction only.  Engineering arithmetic stays
in the existing family service and code owners.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass, field, is_dataclass, replace
from enum import Enum
from typing import Any, Generic, NoReturn, TypeVar

from pydantic import Field

from structural_lib.core.errors import (
    CalculationError,
    InputContractError,
    InputIssueV1,
)
from structural_lib.core.result_contract import (
    CalculationStatus,
    EngineeringStatus,
    FreshnessStatus,
    IntakeStatus,
    OverallStatus,
    ResultIdentityV1,
    ReviewStatus,
    StructuralIssueV1,
    StructuralResultEnvelopeV2,
)
from structural_lib.services.contracts.common import (
    StrictPublicModel,
    _input_hash,
    _validate_copied_input,
)
from structural_lib.services.serialization import _column_transport_projection

__all__ = [
    "CanonicalFamilyResultV1",
    "FamilyIdentityV1",
    "canonical_family_result",
    "require_request_type",
    "translate_owner_input_error",
]


class FamilyIdentityV1(StrictPublicModel):
    """Caller-owned replay identity for one bounded family calculation."""

    family_id: str = Field(min_length=1, max_length=80)
    case_id: str = Field(min_length=1, max_length=80)
    member_id: str | None = Field(default=None, min_length=1, max_length=80)
    story: str | None = Field(default=None, min_length=1, max_length=80)
    source_reference: str | None = Field(default=None, min_length=1, max_length=240)


def _jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise CalculationError(
                "Canonical family result contains a non-finite numeric value.",
                details={"value": str(value)},
            )
        return value
    if isinstance(value, Enum):
        return value.value
    if hasattr(value, "model_dump"):
        return _jsonable(value.model_dump(mode="python"))
    column_projection = _column_transport_projection(value)
    if column_projection is not None:
        return _jsonable(column_projection)
    if is_dataclass(value) and not isinstance(value, type):
        return _jsonable(asdict(value))
    if hasattr(value, "to_dict"):
        return _jsonable(value.to_dict())
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    raise CalculationError(
        "Canonical family result contains an unsupported serialization value.",
        details={"type": type(value).__name__},
    )


_CalculationT = TypeVar("_CalculationT")


@dataclass(frozen=True)
class CanonicalFamilyResultV1(Generic[_CalculationT]):
    """Typed family payload carried by the common B0 result semantics."""

    request: StrictPublicModel
    calculation: _CalculationT
    envelope: StructuralResultEnvelopeV2
    limitations: tuple[str, ...]
    assumptions: tuple[str, ...]
    provenance: tuple[str, ...]
    workflow_id: str
    schema_version: str = "family-design-result/v1"
    _artifact_basis: str | None = field(default=None, repr=False, compare=False)

    @property
    def identity(self) -> FamilyIdentityV1:
        identity = getattr(self.request, "identity", None)
        if not isinstance(identity, FamilyIdentityV1):
            raise CalculationError(
                "Canonical family request omitted FamilyIdentityV1.",
                details={"request_type": type(self.request).__name__},
            )
        return identity

    @property
    def intake_status(self) -> IntakeStatus:
        return self.envelope.intake_status

    @property
    def calculation_status(self) -> CalculationStatus:
        return self.envelope.calculation_status

    @property
    def engineering_status(self) -> EngineeringStatus:
        return self.envelope.engineering_status

    @property
    def qualified_review_required(self) -> bool:
        return self.envelope.review_status is ReviewStatus.QUALIFIED_REVIEW_REQUIRED

    @property
    def issues(self) -> tuple[StructuralIssueV1, ...]:
        return self.envelope.issues

    def _matches_source(self, current_request: object | None = None) -> bool:
        identity = self.envelope.result_identity
        # A trusted model_copy update can carry actions that model_dump
        # silently omits. Check the original and comparison inputs before
        # accepting an artifact or projecting its status.
        if current_request is not None and not isinstance(
            current_request, type(self.request)
        ):
            return False
        try:
            if self._artifact_basis is None:
                return False
            _validate_copied_input(type(self.request), self.request)
            if (
                isinstance(current_request, StrictPublicModel)
                and current_request is not self.request
            ):
                _validate_copied_input(type(self.request), current_request)
                if (
                    identity is None
                    or _input_hash(current_request) != identity.input_hash
                ):
                    return False
        except InputContractError:
            return False
        return (
            identity is not None
            and identity.is_current_build
            and identity.contract_version
            == str(getattr(self.request, "schema_version", "family-input/v1"))
            and identity.calculation_identity == self.workflow_id
            and identity.input_hash == _input_hash(self.request)
            and self._artifact_basis
            == _artifact_basis(
                identity.input_hash,
                self.workflow_id,
                self.calculation,
                self.engineering_status,
            )
        )

    @property
    def is_ok(self) -> bool:
        return (
            self.envelope.overall_status is OverallStatus.PASS
            and self.envelope.review_status is not ReviewStatus.REVIEWED_REJECTED
            and self._matches_source()
        )

    @property
    def is_safe(self) -> bool:
        return self.is_ok

    def to_dict(self) -> dict[str, Any]:
        value = _jsonable(
            {
                "schema_version": self.schema_version,
                "workflow_id": self.workflow_id,
                "identity": self.identity,
                "request": self.request,
                "envelope": (
                    self.envelope
                    if self._matches_source()
                    else replace(self.envelope, freshness_status=FreshnessStatus.STALE)
                ).to_dict(),
                "calculation": self.calculation,
                "limitations": self.limitations,
                "assumptions": self.assumptions,
                "provenance": self.provenance,
            }
        )
        assert isinstance(value, dict)
        return value


def canonical_family_result(
    request: StrictPublicModel,
    calculation: _CalculationT,
    *,
    workflow_id: str,
    engineering_status: EngineeringStatus,
    limitations: tuple[str, ...] = (),
    assumptions: tuple[str, ...] = (),
    provenance: tuple[str, ...] = (),
    bind_artifact: bool = True,
) -> CanonicalFamilyResultV1[_CalculationT]:
    """Bind one completed owner calculation to the common result envelope."""

    input_hash = _input_hash(request)
    return CanonicalFamilyResultV1(
        request=request,
        calculation=calculation,
        envelope=StructuralResultEnvelopeV2(
            intake_status=IntakeStatus.VALID,
            calculation_status=CalculationStatus.COMPLETED,
            engineering_status=engineering_status,
            review_status=ReviewStatus.QUALIFIED_REVIEW_REQUIRED,
            result_identity=ResultIdentityV1.for_current_build(
                contract_version=str(
                    getattr(request, "schema_version", "family-input/v1")
                ),
                input_hash=input_hash,
                calculation_identity=workflow_id,
            ),
        ),
        limitations=limitations,
        assumptions=assumptions,
        provenance=provenance,
        workflow_id=workflow_id,
        _artifact_basis=(
            _artifact_basis(input_hash, workflow_id, calculation, engineering_status)
            if bind_artifact
            else None
        ),
    )


def _artifact_basis(
    input_hash: str,
    workflow_id: str,
    calculation: object,
    engineering_status: EngineeringStatus,
) -> str:
    payload = json.dumps(
        [input_hash, workflow_id, engineering_status, _jsonable(calculation)],
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _require_bound_family_artifact(result: CanonicalFamilyResultV1[Any]) -> str:
    """Require the request and calculation originally bound by the producer."""
    identity = result.envelope.result_identity
    if (
        identity is None
        or identity.input_hash is None
        or result._artifact_basis is None
        or result.envelope.review_status is ReviewStatus.REVIEWED_REJECTED
        or not result._matches_source()
    ):
        raise InputContractError(
            (
                InputIssueV1(
                    code="CONSUMER_RESULT_NOT_ACCEPTED",
                    path="result",
                    message="The artifact requires the original checked request, calculation and decision without a rejected review.",
                ),
            )
        )
    return identity.input_hash


def _artifact_status_label(result: CanonicalFamilyResultV1[Any]) -> str:
    engineering = result.engineering_status.value
    overall = result.envelope.overall_status.value
    return engineering if engineering == overall else f"{engineering} · {overall}"


def require_request_type(request: object, expected: type[StrictPublicModel]) -> None:
    """Fail closed before any owner calculation is invoked."""

    # Trusted Pydantic copies can contain unvalidated nested data or extra
    # actions. None may disappear between the owner calculation and its hash.
    if (
        not isinstance(request, expected)
        or _validate_copied_input(expected, request) != request
    ):
        raise InputContractError(
            (
                InputIssueV1(
                    code="INPUT_TYPE_INVALID",
                    path="request",
                    message=f"request must be {expected.__name__}",
                    received=f"<{type(request).__name__}>",
                ),
            )
        )


def translate_owner_input_error(error: Exception, *, path: str = "request") -> NoReturn:
    """Translate a known owner contract exception without hiding internals."""

    raise InputContractError(
        (
            InputIssueV1(
                code="FAMILY_INPUT_INVALID",
                path=path,
                message=str(error),
            ),
        )
    ) from error
