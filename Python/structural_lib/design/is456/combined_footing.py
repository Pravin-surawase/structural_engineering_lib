"""Curated construction facade for the symmetric combined-footing service."""

from __future__ import annotations

from collections.abc import Mapping

from structural_lib.codes.is456.combined_footing import CombinedFootingContractError
from structural_lib.core.errors import InputContractError, InputIssueV1
from structural_lib.core.result_contract import EngineeringStatus
from structural_lib.services.canonical_family import (
    CanonicalFamilyResultV1,
    FamilyIdentityV1,
    canonical_family_result,
    require_request_type,
    translate_owner_input_error,
)
from structural_lib.services.combined_footing_api import (
    SymmetricCombinedFootingDesignResult,
    build_symmetric_combined_footing_design_input,
    design_symmetric_combined_footing_is456,
)
from structural_lib.services.contracts.common import (
    _validate_copied_input,
    model_validate_json_or_error,
)
from structural_lib.services.contracts.family_f3 import (
    CombinedActionsV1,
    CombinedEvidenceReviewV1,
    CombinedFootingInputV1,
    CombinedGeometryTopologyV1,
    CombinedIdentitySourceV1,
    CombinedMaterialsReinforcementV1,
)
from structural_lib.services.footing_takeoff import FootingRates, FootingTakeoff

__all__ = [
    "FootingRates",
    "FootingTakeoff",
    "measure",
    "CombinedActionsV1",
    "CombinedEvidenceReviewV1",
    "CombinedGeometryTopologyV1",
    "CombinedIdentitySourceV1",
    "CombinedMaterialsReinforcementV1",
    "FamilyIdentityV1",
    "CanonicalFamilyResultV1",
    "CombinedFootingInputV1",
    "InputContractError",
    "InputIssueV1",
    "SymmetricCombinedFootingDesignResult",
    "design",
    "input",
    "load",
    "load_json",
]


def input(  # noqa: A001
    *,
    identity_source: CombinedIdentitySourceV1 | Mapping[str, object],
    geometry_topology: CombinedGeometryTopologyV1 | Mapping[str, object],
    actions: CombinedActionsV1 | Mapping[str, object],
    materials_reinforcement: CombinedMaterialsReinforcementV1 | Mapping[str, object],
    evidence_review: CombinedEvidenceReviewV1 | Mapping[str, object],
) -> CombinedFootingInputV1:
    """Build a validated combined footing request from explicit groups.

    Parameters
    ----------
    identity_source : CombinedIdentitySourceV1 or Mapping[str, object]
        Member/case identity and source references for the design basis. Mapping inputs use the same strict validation.
    geometry_topology : CombinedGeometryTopologyV1 or Mapping[str, object]
        Dimensions in mm and the supported arrangement and restraints. Mapping inputs use the same strict validation.
    actions : CombinedActionsV1 or Mapping[str, object]
        Factored design actions in the units named by each field. Mapping inputs use the same strict validation.
    materials_reinforcement : CombinedMaterialsReinforcementV1 or Mapping[str, object]
        Material strengths and explicit supplied/permitted reinforcement. Mapping inputs use the same strict validation.
    evidence_review : CombinedEvidenceReviewV1 or Mapping[str, object]
        Caller-supplied basis, review references and acknowledgements. Mapping inputs use the same strict validation.

    Returns
    -------
    CombinedFootingInputV1
        Immutable typed request, ready for ``design``.

    Raises
    ------
    InputContractError
        Invalid fields, inconsistent inputs, or an unsupported request type.
        Inspect ``error.issues`` for stable codes, paths and constraints.

    Limitations
    -----------
    Column positions, soil basis and reinforcement evidence must match the supported symmetric case.
    Existing mapping-based callers remain supported; no engineering defaults are inferred.

    Examples
    --------
    See the executable combined-footing recipe in the family facade cookbook:
    ``docs/cookbook/python/family-facades.md``.

    Provenance
    ----------
    Request fields are validated by the named canonical request model.
    The operation delegates to the maintained family service/code owner;
    returned ``provenance`` identifies that owner and its source references.
    """

    return _validate_copied_input(CombinedFootingInputV1, locals())


def load(
    value: Mapping[str, object] | CombinedFootingInputV1,
) -> CombinedFootingInputV1:
    """Validate a Python mapping or an existing CombinedFootingInputV1.

    Parameters
    ----------
    value : Mapping[str, object] or CombinedFootingInputV1
        Python fields or a typed request; values are not silently coerced.
        For serialized text or bytes, use ``load_json`` directly.

    Returns
    -------
    CombinedFootingInputV1
        Validated immutable request with field-level issue paths on rejection.

    Raises
    ------
    InputContractError
        Invalid fields, inconsistent inputs, or an unsupported request type.
        Inspect ``error.issues`` for stable codes, paths and constraints.

    Limitations
    -----------
    Column positions, soil basis and reinforcement evidence must match the supported symmetric case.
    Existing mapping-based callers remain supported; no engineering defaults are inferred.

    Examples
    --------
    See the executable combined-footing recipe in the family facade cookbook:
    ``docs/cookbook/python/family-facades.md``.

    Provenance
    ----------
    Request fields are validated by the named canonical request model.
    The operation delegates to the maintained family service/code owner;
    returned ``provenance`` identifies that owner and its source references.
    """

    return _validate_copied_input(CombinedFootingInputV1, value)


def load_json(value: str | bytes) -> CombinedFootingInputV1:
    """Load a validated request directly from JSON text or UTF-8 bytes.

    Parameters
    ----------
    value : str or bytes
        Serialized CombinedFootingInputV1 fields, using the units named by the request.
        UTF-8 byte-order marks are accepted; values are not silently coerced.

    Returns
    -------
    CombinedFootingInputV1
        The same immutable request produced by ``load`` for a mapping.

    Raises
    ------
    InputContractError
        Malformed JSON, duplicate fields, non-finite numbers, invalid fields,
        or unsupported scope. ``error.issues`` supplies stable codes and paths.

    Examples
    --------
    Read a saved request with ``load_json(Path("request.json").read_bytes())``.
    A typed request round-trips with ``load_json(request.model_dump_json())``.
    See the family facade cookbook for complete valid and rejected requests.

    Limitations
    -----------
    Loading validates intake; it does not calculate or approve a design.
    Engineering assumptions and review requirements belong to the operation.

    Provenance
    ----------
    The shared JSON decoder preserves one value per field; the canonical
    request model owns field, unit, and supported-scope validation.
    """
    return model_validate_json_or_error(CombinedFootingInputV1, value)


def design(
    request: CombinedFootingInputV1,
) -> CanonicalFamilyResultV1[SymmetricCombinedFootingDesignResult]:
    """Design a symmetric two-column combined footing.

    Parameters
    ----------
    request : CombinedFootingInputV1
        Validated input from ``input`` or ``load``; all engineering bases are explicit.

    Returns
    -------
    CanonicalFamilyResultV1[SymmetricCombinedFootingDesignResult]
        ``calculation`` holds the maintained owner result. Read
        ``engineering_status`` for PASS/FAIL/HOLD, ``limitations`` for scope,
        and ``to_dict()`` for finite JSON. Completion is not engineering approval.

    Raises
    ------
    InputContractError
        Invalid fields, inconsistent inputs, or an unsupported request type.
        Inspect ``error.issues`` for stable codes, paths and constraints.

    Limitations
    -----------
    Column positions, soil basis and reinforcement evidence must match the supported symmetric case.
    Existing mapping-based callers remain supported; no engineering defaults are inferred.

    Examples
    --------
    See the executable combined-footing recipe in the family facade cookbook:
    ``docs/cookbook/python/family-facades.md``.

    Provenance
    ----------
    Request fields are validated by the named canonical request model.
    The operation delegates to the maintained family service/code owner;
    returned ``provenance`` identifies that owner and its source references.
    """

    require_request_type(request, CombinedFootingInputV1)
    request = load(request)
    i, g, a, m, e = (
        request.identity_source,
        request.geometry_topology,
        request.actions,
        request.materials_reinforcement,
        request.evidence_review,
    )
    material_keys = {
        "footing_concrete_grade_nmm2",
        "column_concrete_grade_nmm2",
        "steel_grade_nmm2",
        "uncoated_deformed_bars",
    }
    transfer_keys = {
        "effective_supporting_area_each_mm2",
        "effective_supporting_area_basis",
        "effective_supporting_area_approved",
        "dowel_count_each",
        "dowel_diameter_mm",
        "column_longitudinal_bar_diameter_mm",
        "available_dowel_development_into_footing_mm",
        "available_dowel_development_into_column_mm",
        "uncoated_deformed_dowels",
    }
    material_reinforcement = m.model_dump(mode="python")
    payload = {
        "case_id": i.identity.case_id,
        "qualified_review_required": e.qualified_review_required,
        "footing": {
            "analysis": {
                "geometry": {
                    **g.model_dump(mode="python"),
                    "geometry_basis_reference": i.geometry_basis_reference,
                    "rigidity_basis_reference": i.rigidity_basis_reference,
                },
                "actions": {
                    **a.model_dump(mode="python"),
                    "load_basis_reference": i.load_basis_reference,
                    "bearing_settlement_basis_reference": i.bearing_settlement_basis_reference,
                    "cancellation_basis_reference": i.cancellation_basis_reference,
                },
            },
            "material": {
                **{key: material_reinforcement[key] for key in material_keys},
                "material_basis_reference": i.material_basis_reference,
            },
            "reinforcement": {
                **{
                    key: value
                    for key, value in material_reinforcement.items()
                    if key not in material_keys | transfer_keys
                },
                "detailing_basis_reference": e.detailing_basis_reference,
            },
            "transfer": {
                **{key: material_reinforcement[key] for key in transfer_keys},
                "transfer_basis_reference": e.transfer_basis_reference,
            },
        },
    }
    try:
        calculation = design_symmetric_combined_footing_is456(
            build_symmetric_combined_footing_design_input(payload)
        )
    except CombinedFootingContractError as error:
        translate_owner_input_error(error)
    return canonical_family_result(
        request,
        calculation,
        workflow_id="is456.combined-footing.symmetric/v1",
        engineering_status=EngineeringStatus(calculation.status.value),
        limitations=calculation.held_cases,
        assumptions=(calculation.supported_case,),
        bind_artifact=True,
        provenance=calculation.provenance.source_refs,
    )


def measure(
    request: CombinedFootingInputV1, *, rates: FootingRates | None = None
) -> FootingTakeoff:
    """Check the current footing and measure concrete and scheduled steel.

    Parameters
    ----------
    request : CombinedFootingInputV1
        The same validated request as for design.
    rates : FootingRates, optional
        Named rates in a single currency per cubic metre and per kilogram.

    Returns
    -------
    FootingTakeoff
        Checked result, bar rows and quantities. Only eligible results with
        rates have a cost. Failed and held checks remain visible.

    Raises
    ------
    InputContractError
        Invalid footing inputs.
    TypeError
        Rates supplied without a FootingRates record.

    Examples
    --------
    Use ``measure(request, rates=rates).rows`` after each change.

    Limitations
    -----------
    Material comparison covers concrete and the three counted rows only.
    Excludes dowels, waste, excavation and labour. No construction approval.

    Provenance
    ----------
    The family design result owns placement and eligibility. Steel density
    is 7850 kg/m³. The caller owns quantities outside this scope and rates.
    """
    return FootingTakeoff(design(request), rates)
