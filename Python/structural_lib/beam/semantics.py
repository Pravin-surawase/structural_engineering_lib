"""Portable semantic result, diagnostic, provenance, and identity primitives.

These types are independent from Excel, ETABS, HTTP, and rendering. Every
public operation reports the PF4 result dimensions separately and binds its
result to unit-normalized effective engineering inputs.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, fields, is_dataclass
from enum import StrEnum
from typing import Any, TypeVar

from structural_lib.core.freshness import FreshnessState

_OutputT = TypeVar("_OutputT")

CANONICALIZATION_VERSION = "pf4-canonical-json-v1"
RESULT_SCHEMA_VERSION = "structural-operation-result/v1"


class ExecutionState(StrEnum):
    COMPLETED = "completed"
    REJECTED_INPUT = "rejected_input"
    NOT_RUN = "not_run"
    SOFTWARE_ERROR = "software_error"
    CANCELLED = "cancelled"


class ApplicabilityState(StrEnum):
    APPLICABLE = "applicable"
    NOT_APPLICABLE = "not_applicable"
    UNKNOWN = "unknown"


class EngineeringState(StrEnum):
    # Engineering outcome, not a credential.
    PASS = "pass"  # nosec B105
    FAIL = "fail"
    NOT_EVALUATED = "not_evaluated"


class CompletenessState(StrEnum):
    COMPLETE_FOR_SCOPE = "complete_for_scope"
    PARTIAL = "partial"


class ApprovalState(StrEnum):
    UNREVIEWED = "unreviewed"
    CHECKED = "checked"
    APPROVED = "approved"
    REJECTED = "rejected"


@dataclass(frozen=True)
class Diagnostic:
    code: str
    severity: str
    message: str
    operation_semantic_id: str
    field_or_location: str | None = None
    source: str = "operation"
    remediation: str | None = None


@dataclass(frozen=True)
class EffectiveValue:
    value: Any
    state: str = "supplied"
    origin: str = "caller"
    dependencies: tuple[str, ...] = ()
    rule: str | None = None


@dataclass(frozen=True)
class Provenance:
    code_data_revision_id: str
    method_revision_id: str
    source_references: tuple[str, ...]


@dataclass(frozen=True)
class OperationResult:
    schema_version: str
    operation_semantic_id: str
    execution: ExecutionState
    applicability: ApplicabilityState
    engineering: EngineeringState
    completeness: CompletenessState
    freshness: FreshnessState
    approval: ApprovalState
    effective_inputs: Mapping[str, Any]
    outputs: Mapping[str, Any]
    diagnostics: tuple[Diagnostic, ...]
    provenance: Provenance
    normalized_input_id: str
    calculation_id: str
    result_id: str

    def to_dict(self) -> dict[str, Any]:
        return {field.name: plain(getattr(self, field.name)) for field in fields(self)}

    def _has_valid_result_identity(self) -> bool:
        try:
            outcome = _result_outcome(
                applicability=self.applicability,
                calculation_id=self.calculation_id,
                completeness=self.completeness,
                diagnostics=self.diagnostics,
                engineering=self.engineering,
                execution=self.execution,
                freshness=self.freshness,
                normalized_outputs=plain(self.outputs),
            )
            return self.result_id == _hash_normalized("result_id", outcome)
        except (TypeError, ValueError):
            return False

    def output_as(self, key: str, output_type: type[_OutputT]) -> _OutputT:
        """Restore an output record for the next typed operation.

        Parameters
        ----------
        key : str
            Named payload in ``outputs``, such as ``reinforcement_schedule``.
        output_type : type
            The payload's public dataclass, such as ``BarPathOutput``.

        Returns
        -------
        output_type
            A new typed record, including nested records, tuples, and enums.
            Its canonical payload is identical to the original output.

        Raises
        ------
        KeyError
            The operation did not produce the named payload.
        TypeError
            The requested type is not a dataclass class.
        ValueError
            The payload does not match the type without data loss.

        Notes
        -----
        Projection does not qualify a result or change its status, identities,
        units, or provenance. Check execution, engineering, completeness, and
        freshness before using a result. Partial outputs remain inspectable.
        ``outputs`` and ``to_dict()`` retain their existing JSON-shaped form.

        Examples
        --------
        ``project_result.output_as("project", BeamProject)`` returns the typed
        project consumed by ``MemberDesignRequest``.
        """
        if not isinstance(output_type, type) or not is_dataclass(output_type):
            raise TypeError("output_type must be a public output dataclass")
        # Keep schema construction off the normal calculation/import path.
        from pydantic import TypeAdapter

        payload = canonical_json_bytes(self.outputs[key])
        output = TypeAdapter(output_type).validate_json(payload, strict=True)
        if canonical_json_bytes(output) != payload:
            raise ValueError(f"Output {key!r} cannot be projected without data loss")
        return output


def plain(value: Any) -> Any:
    """Convert semantic records to finite JSON-compatible values."""

    if isinstance(value, StrEnum):
        return value.value
    if isinstance(value, Mapping):
        return {str(key): plain(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [plain(item) for item in value]
    if hasattr(value, "__dataclass_fields__"):
        if isinstance(value, type):
            raise TypeError("asdict() should be called on dataclass instances")
        return {
            field.name: plain(getattr(value, field.name)) for field in fields(value)
        }
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Canonical engineering values must be finite")
        if value == 0:
            return 0
        if value.is_integer() and abs(value) <= 9_007_199_254_740_991:
            return int(value)
    return value


def _encode_normalized_json(value: Any) -> bytes:
    """Encode the JSON-shaped data produced by plain()."""
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def canonical_json_bytes(value: Any) -> bytes:
    """Return PF4 canonical UTF-8 JSON for already normalized units."""
    return _encode_normalized_json(plain(value))


def _hash_normalized(kind: str, value: Any) -> str:
    digest = hashlib.sha256(_encode_normalized_json(value)).hexdigest()
    return f"{kind}:{CANONICALIZATION_VERSION}:{digest}"


def semantic_hash(kind: str, value: Any) -> str:
    return _hash_normalized(kind, plain(value))


def effective_inputs(**values: Any) -> dict[str, dict[str, Any]]:
    """Wrap effective engineering values with state and origin."""

    return {
        key: plain(
            value if isinstance(value, EffectiveValue) else EffectiveValue(value)
        )
        for key, value in values.items()
    }


def _result_outcome(
    *,
    applicability: ApplicabilityState,
    calculation_id: str,
    completeness: CompletenessState,
    diagnostics: tuple[Diagnostic, ...],
    engineering: EngineeringState,
    execution: ExecutionState,
    freshness: FreshnessState,
    normalized_outputs: Mapping[str, Any],
) -> dict[str, Any]:
    outcome: dict[str, Any] = plain(
        {
            "applicability": applicability,
            "calculation_id": calculation_id,
            "completeness": completeness,
            "diagnostics": diagnostics,
            "engineering": engineering,
            "execution": execution,
            "freshness": freshness,
        }
    )
    outcome["outputs"] = normalized_outputs
    return outcome


def _result(
    operation_semantic_id: str,
    inputs: Mapping[str, Any],
    outputs: Mapping[str, Any],
    *,
    execution: ExecutionState,
    applicability: ApplicabilityState,
    engineering: EngineeringState,
    completeness: CompletenessState,
    freshness: FreshnessState,
    diagnostics: Iterable[Diagnostic],
    provenance: Provenance,
    engine_build: str,
) -> OperationResult:
    diagnostic_items = tuple(diagnostics)
    normalized_inputs = plain(inputs)
    normalized_id = _hash_normalized("normalized_input_id", normalized_inputs)
    calculation_id = ""
    if execution is ExecutionState.COMPLETED:
        calculation_id = semantic_hash(
            "calculation_id",
            {
                "code_data_revision_id": provenance.code_data_revision_id,
                "engine_build": engine_build,
                "normalized_input_id": normalized_id,
                "operation_semantic_id": operation_semantic_id,
            },
        )
    normalized_outputs = plain(outputs)
    semantic_outcome = _result_outcome(
        applicability=applicability,
        calculation_id=calculation_id,
        completeness=completeness,
        diagnostics=diagnostic_items,
        engineering=engineering,
        execution=execution,
        freshness=freshness,
        normalized_outputs=normalized_outputs,
    )
    return OperationResult(
        schema_version=RESULT_SCHEMA_VERSION,
        operation_semantic_id=operation_semantic_id,
        execution=execution,
        applicability=applicability,
        engineering=engineering,
        completeness=completeness,
        freshness=freshness,
        approval=ApprovalState.UNREVIEWED,
        effective_inputs=normalized_inputs,
        outputs=normalized_outputs,
        diagnostics=diagnostic_items,
        provenance=provenance,
        normalized_input_id=normalized_id,
        calculation_id=calculation_id,
        result_id=_hash_normalized("result_id", semantic_outcome),
    )


def completed_result(
    operation_semantic_id: str,
    inputs: Mapping[str, Any],
    outputs: Mapping[str, Any],
    *,
    engineering: EngineeringState = EngineeringState.PASS,
    diagnostics: Iterable[Diagnostic] = (),
    provenance: Provenance,
    engine_build: str = "python-structural-engineering-v1",
) -> OperationResult:
    return _result(
        operation_semantic_id,
        inputs,
        outputs,
        execution=ExecutionState.COMPLETED,
        applicability=ApplicabilityState.APPLICABLE,
        engineering=engineering,
        completeness=CompletenessState.COMPLETE_FOR_SCOPE,
        freshness=FreshnessState.CURRENT,
        diagnostics=diagnostics,
        provenance=provenance,
        engine_build=engine_build,
    )


def rejected_result(
    operation_semantic_id: str,
    raw_inputs: Mapping[str, Any],
    diagnostics: Iterable[Diagnostic],
    *,
    provenance: Provenance,
) -> OperationResult:
    return _result(
        operation_semantic_id,
        raw_inputs,
        {},
        execution=ExecutionState.REJECTED_INPUT,
        applicability=ApplicabilityState.UNKNOWN,
        engineering=EngineeringState.NOT_EVALUATED,
        completeness=CompletenessState.PARTIAL,
        freshness=FreshnessState.UNBOUND,
        diagnostics=diagnostics,
        provenance=provenance,
        engine_build="python-structural-engineering-v1",
    )


def not_applicable_result(
    operation_semantic_id: str,
    inputs: Mapping[str, Any],
    diagnostic: Diagnostic,
    *,
    provenance: Provenance,
) -> OperationResult:
    return _result(
        operation_semantic_id,
        inputs,
        {},
        execution=ExecutionState.COMPLETED,
        applicability=ApplicabilityState.NOT_APPLICABLE,
        engineering=EngineeringState.NOT_EVALUATED,
        completeness=CompletenessState.COMPLETE_FOR_SCOPE,
        freshness=FreshnessState.CURRENT,
        diagnostics=(diagnostic,),
        provenance=provenance,
        engine_build="python-structural-engineering-v1",
    )


def not_evaluated_result(
    operation_semantic_id: str,
    inputs: Mapping[str, Any],
    diagnostic: Diagnostic,
    *,
    provenance: Provenance,
) -> OperationResult:
    """Return a completed but incomplete result for missing required evidence."""

    return _result(
        operation_semantic_id,
        inputs,
        {},
        execution=ExecutionState.COMPLETED,
        applicability=ApplicabilityState.UNKNOWN,
        engineering=EngineeringState.NOT_EVALUATED,
        completeness=CompletenessState.PARTIAL,
        freshness=FreshnessState.CURRENT,
        diagnostics=(diagnostic,),
        provenance=provenance,
        engine_build="python-structural-engineering-v1",
    )


def partial_result(
    operation_semantic_id: str,
    inputs: Mapping[str, Any],
    outputs: Mapping[str, Any],
    diagnostics: Iterable[Diagnostic],
    *,
    provenance: Provenance,
    freshness: FreshnessState = FreshnessState.CURRENT,
    known_failure: bool = False,
) -> OperationResult:
    """Return an applicable partial result while retaining evaluated evidence."""

    return _result(
        operation_semantic_id,
        inputs,
        outputs,
        execution=ExecutionState.COMPLETED,
        applicability=ApplicabilityState.APPLICABLE,
        engineering=(
            EngineeringState.FAIL if known_failure else EngineeringState.NOT_EVALUATED
        ),
        completeness=CompletenessState.PARTIAL,
        freshness=freshness,
        diagnostics=diagnostics,
        provenance=provenance,
        engine_build="python-structural-engineering-v1",
    )


__all__ = [
    "ApprovalState",
    "ApplicabilityState",
    "CompletenessState",
    "Diagnostic",
    "EffectiveValue",
    "EngineeringState",
    "ExecutionState",
    "FreshnessState",
    "OperationResult",
    "Provenance",
    "canonical_json_bytes",
    "completed_result",
    "effective_inputs",
    "not_applicable_result",
    "not_evaluated_result",
    "partial_result",
    "plain",
    "rejected_result",
    "semantic_hash",
]
