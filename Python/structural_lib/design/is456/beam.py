"""Small public facade for the canonical rectangular-beam workflow."""

from __future__ import annotations

import importlib
import math
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Literal, TypeAlias

from structural_lib.codes.is456.beam.flexure import design_singly_reinforced
from structural_lib.core.data_types import FlexureResult
from structural_lib.core.errors import InputContractError, InputIssueV1
from structural_lib.services.beam_catalogue import (
    BeamSectionCatalogueInputV1,
    render_section_catalogue_html,
    select_section_catalogue,
)
from structural_lib.services.beam_continuous import (
    BeamCantileverCheckResultV1,
    BeamContinuousCheckResultV1,
    BeamSectionCheckResultV1,
    check_cantilever_beam,
    check_continuous_beam,
    check_section_beam,
    render_continuous_beam_html,
    render_station_beam_html,
)
from structural_lib.services.beam_instantaneous_service import (
    BeamInstantaneousServiceInputV1,
    check_instantaneous_service,
    render_instantaneous_service_html,
)
from structural_lib.services.beam_service_history import (
    BeamServiceHistoryInputV1,
    check_finite_service_history,
    render_finite_service_history_html,
)
from structural_lib.services.canonical_beam import (
    BeamBBSResultV1,
    BeamDesignAndDetailResultV1,
    BeamDesignResultV1,
    BeamDetailingResultV1,
    check,
    design,
    design_and_detail,
    detail,
    generate_bbs,
)
from structural_lib.services.contracts.beam import (
    BEAM_FIELD_CONTRACTS,
    BeamActionsV1,
    BeamCalculationBasisV1,
    BeamDesignInputV1,
    BeamDetailingOptionsV1,
    BeamServiceabilityV1,
    CentroidCoverDepthRequestV1,
    DetailingStandard,
    EffectiveDepthBasisRequestV1,
    IS456MaterialsV1,
    IS456ReinforcementMaterialsV1,
    MemberIdentityV1,
    RectangularBeamSectionV1,
)
from structural_lib.services.contracts.beam_continuous import (
    BeamCantileverCheckRequestV1,
    BeamContinuousActionV1,
    BeamContinuousBarV1,
    BeamContinuousCheckRequestV1,
    BeamContinuousCombinationV1,
    BeamContinuousStationV1,
    BeamContinuousStraightBarsV1,
    BeamContinuousSupportV1,
    BeamSectionBarV1,
    BeamSectionCheckRequestV1,
    BeamSectionFlangeV1,
)
from structural_lib.services.contracts.beam_serviceability import (
    BeamAnnexFCrackCheckV1,
    BeamServiceabilityBasisV1,
    BeamServiceabilityChecksV1,
    BeamSpanDepthCheckV1,
)
from structural_lib.services.contracts.beam_supplied_check import (
    BEAM_SUPPLIED_CHECK_SCHEMA_VERSION,
    BeamBarLayersV2,
    BeamReinforcementSelectionV2,
    BeamSuppliedCheckActionsV2,
    BeamSuppliedCheckRequestV2,
    BeamSuppliedCheckSectionV2,
    BeamSuppliedReinforcementV2,
    BeamSupportBasisV2,
)
from structural_lib.services.contracts.common import (
    model_validate_json_or_error,
    model_validate_or_error,
)
from structural_lib.services.supplied_beam_check import (
    BEAM_SUPPLIED_CHECK_RESULT_SCHEMA_VERSION,
    BeamSuppliedCheckResultV2,
    BeamSuppliedShearEvaluationV2,
    check_supplied_beam_v2,
)

_LazyExport: TypeAlias = tuple[str, str]

# These placement/edit helpers are independent adjunct exports. Loading them is
# deferred until a caller requests one, while ``__getattr__`` returns the
# original owner object rather than a facade wrapper.
_LAZY_EXPORTS: dict[str, _LazyExport] = {
    "StraightBeam": ("structural_lib.services.beam_takeoff", "StraightBeam"),
    "load_continuous_detailing": (
        "structural_lib.design.is456._beam_detailing",
        "load_continuous_detailing",
    ),
    **{
        name: ("structural_lib.services.beam_member_detailing", name)
        for name in (
            "BeamBarEditV1",
            "BeamContinuousDetailingInputV1",
            "BeamLayeredCageDetailV1",
            "check_continuous_detailing",
            "recheck_continuous_bar_edit",
            "render_continuous_detailing_bbs_csv",
            "render_continuous_detailing_html",
            "render_continuous_detailing_svg",
        )
    },
    "BeamLayeredEditServiceV1": (
        "structural_lib.services.beam_layered_edit_checks",
        "BeamLayeredEditServiceV1",
    ),
    "BeamCentreCrossTieV1": (
        "structural_lib.services.beam_layered_edit_placement",
        "BeamCentreCrossTieV1",
    ),
    "BeamLayeredCagePlacementV1": (
        "structural_lib.services.beam_layered_edit_placement",
        "BeamLayeredCagePlacementV1",
    ),
}

if TYPE_CHECKING:
    from structural_lib.services.beam_layered_edit_checks import (
        BeamLayeredEditServiceV1,
    )
    from structural_lib.services.beam_layered_edit_placement import (
        BeamCentreCrossTieV1,
        BeamLayeredCagePlacementV1,
    )
    from structural_lib.services.beam_member_detailing import (
        BeamBarEditV1,
        BeamContinuousDetailingInputV1,
        BeamLayeredCageDetailV1,
        check_continuous_detailing,
        recheck_continuous_bar_edit,
        render_continuous_detailing_bbs_csv,
        render_continuous_detailing_html,
        render_continuous_detailing_svg,
    )
    from structural_lib.services.beam_takeoff import StraightBeam

    from ._beam_detailing import load_continuous_detailing

__all__ = [
    "StraightBeam",
    "BeamActionsV1",
    "BeamBarEditV1",
    "BeamCentreCrossTieV1",
    "BeamContinuousDetailingInputV1",
    "BeamLayeredCageDetailV1",
    "BeamLayeredCagePlacementV1",
    "BeamLayeredEditServiceV1",
    "load_continuous_detailing",
    "recheck_continuous_bar_edit",
    "check_continuous_detailing",
    "render_continuous_detailing_bbs_csv",
    "render_continuous_detailing_html",
    "render_continuous_detailing_svg",
    "BeamSectionCatalogueInputV1",
    "load_section_catalogue",
    "select_section_catalogue",
    "render_section_catalogue_html",
    "BeamServiceHistoryInputV1",
    "load_finite_service_history",
    "check_finite_service_history",
    "render_finite_service_history_html",
    "BeamInstantaneousServiceInputV1",
    "load_instantaneous_service",
    "check_instantaneous_service",
    "render_instantaneous_service_html",
    "BEAM_FIELD_CONTRACTS",
    "BeamBBSResultV1",
    "BeamCalculationBasisV1",
    "BeamCantileverCheckRequestV1",
    "BeamCantileverCheckResultV1",
    "BeamContinuousActionV1",
    "BeamContinuousBarV1",
    "BeamContinuousCheckRequestV1",
    "BeamContinuousCheckResultV1",
    "BeamContinuousCombinationV1",
    "BeamContinuousStationV1",
    "BeamContinuousStraightBarsV1",
    "BeamContinuousSupportV1",
    "BeamDesignAndDetailResultV1",
    "BeamSectionBarV1",
    "BeamSectionCheckRequestV1",
    "BeamSectionCheckResultV1",
    "BeamSectionFlangeV1",
    "BeamDesignInputV1",
    "BeamDesignResultV1",
    "BeamDetailingOptionsV1",
    "BeamDetailingResultV1",
    "BeamServiceabilityV1",
    "BeamServiceabilityChecksV1",
    "BeamServiceabilityBasisV1",
    "BeamSpanDepthCheckV1",
    "BeamAnnexFCrackCheckV1",
    "BEAM_SUPPLIED_CHECK_SCHEMA_VERSION",
    "BEAM_SUPPLIED_CHECK_RESULT_SCHEMA_VERSION",
    "BeamBarLayersV2",
    "BeamReinforcementSelectionV2",
    "BeamSuppliedCheckActionsV2",
    "BeamSuppliedCheckRequestV2",
    "BeamSuppliedCheckResultV2",
    "BeamSuppliedCheckSectionV2",
    "BeamSuppliedReinforcementV2",
    "BeamSuppliedShearEvaluationV2",
    "BeamSupportBasisV2",
    "DetailingStandard",
    "EffectiveDepthBasisRequestV1",
    "CentroidCoverDepthRequestV1",
    "IS456MaterialsV1",
    "IS456ReinforcementMaterialsV1",
    "InputContractError",
    "InputIssueV1",
    "MemberIdentityV1",
    "RectangularBeamSectionV1",
    "bbs",
    "check",
    "check_cantilever",
    "check_continuous",
    "check_section",
    "rectangular_section",
    "required_steel",
    "check_supplied",
    "design",
    "design_and_detail",
    "detail",
    "input",
    "load",
    "load_json",
    "load_cantilever",
    "load_continuous",
    "load_section",
    "render_cantilever_html",
    "render_continuous_html",
    "render_section_html",
    "load_supplied_check",
    "load_supplied_check_json",
]


def __getattr__(name: str) -> object:
    try:
        module_name, symbol_name = _LAZY_EXPORTS[name]
    except KeyError as exc:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from exc
    symbol = getattr(importlib.import_module(module_name), symbol_name)
    globals()[name] = symbol
    return symbol


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))


def input(  # noqa: A001 - frozen public facade spelling
    *,
    member_id: str,
    story: str,
    case_id: str,
    span_mm: float | None,
    b_mm: float,
    D_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    fy_transverse_nmm2: float | None = None,
    mu_knm: float,
    vu_kn: float,
    d_dash_mm: float,
    asv_mm2: float,
    d_mm: float | None = None,
    effective_depth_basis: (
        EffectiveDepthBasisRequestV1 | CentroidCoverDepthRequestV1 | None
    ) = None,
    tu_knm: float = 0.0,
    primary_tension_face: Literal["TOP", "BOTTOM"] | None = None,
    pt_percent: float | None = None,
    ast_mm2_for_shear: float | None = None,
    detailing: BeamDetailingOptionsV1 | None = None,
    serviceability: BeamServiceabilityV1 | BeamServiceabilityChecksV1 | None = None,
    source_provenance: str | None = None,
) -> BeamDesignInputV1:
    """Build one strict rectangular-beam design request.

    Parameters:
        member_id: Caller-owned member identifier, such as `B1`. All three identity
            fields are 1–80 characters after trimming, start with an ASCII
            letter or digit, and allow ASCII letters, digits, spaces, and
            `._:/@+()-` thereafter.
        story: Caller-owned storey identifier, such as `L1` or `GF`.
        case_id: Identifier of the factored action case represented by this request.
        span_mm: Positive span in mm. Supply this keyword explicitly. `None` is
            accepted for strength-only intake. Detailing and serviceability
            require a length. The nested mapping accepted by `beam.load` can
            omit `section.span_mm` for strength-only intake.
        b_mm: Rectangular section width in mm, greater than 0 and at most 2000.
        D_mm: Overall depth in mm, greater than 0 and at most 3000. The ratio
            `D_mm / b_mm` must be at most 6.
        fck_nmm2: Characteristic concrete compressive strength in N/mm², 15 to 40 inclusive.
        fy_nmm2: Longitudinal reinforcement yield strength in N/mm², 250 to 500 inclusive.
        fy_transverse_nmm2: Stirrup yield strength in N/mm², 250 to 500 inclusive. The default
            `None` uses the longitudinal grade as the transverse material basis.
        mu_knm: Non-negative factored bending magnitude in kN·m.
        vu_kn: Non-negative factored shear magnitude in kN.
        d_dash_mm: Compression-steel centroid depth measured from the compression face
            in mm. Must be positive and less than the effective depth.
        asv_mm2: Positive total area of stirrup legs at a section in mm². With
            detailing, use `detailing.asv_mm2` to match the selected legs and diameter.
        d_mm: Effective depth in mm from the compression face to the tension-steel
            centroid, greater than 0 and less than `D_mm`. Defaults to `None`.
            Supply exactly one of `d_mm` and `effective_depth_basis`.
        effective_depth_basis: Defaults to `None`. Use the
            [single-layer basis](./#single-layer-depth) with clear cover and bar
            diameters, or the [centroid-cover basis](./#centroid-cover-depth) when
            the distance to the longitudinal-steel centroid is known.
            Detailing choices must match the supplied basis.
        tu_knm: Non-negative factored torsion magnitude in kN·m. Defaults to `0.0`.
            Positive torsion requires detailing with two-legged closed stirrups and
            section depths consistent with the selected single-layer corner bars.
        primary_tension_face: Physical tension face for the supplied action
            magnitude. Pass `TOP` or `BOTTOM`. The default `None` leaves the
            face unstated on the request. Canonical detailing uses `BOTTOM`
            when the face is unstated.
        pt_percent: Longitudinal tension-steel percentage for the concrete
            shear-strength lookup. Supply 0.15 to 3.0 inclusive, or leave the
            default `None`. When neither shear-steel input is supplied, design
            uses the flexure-required steel.
        ast_mm2_for_shear: Positive longitudinal tension-steel area in mm² for the same lookup.
            Defaults to `None`. If both inputs are supplied, they must agree with
            `pt = 100 * Ast / (b * d)` (relative tolerance 1e-9, absolute area
            tolerance 1e-6 mm²). Generated detailing must provide at least this area.
        detailing: Defaults to `None`. Supply
            [`BeamDetailingOptionsV1`](./#detailing-options) to request detailing and BBS.
        serviceability: Defaults to `None`. Supply
            [`BeamServiceabilityChecksV1`](./#serviceability-evidence) with the
            section and station basis, span/depth evidence, and Annex F crack-width
            evidence. The member, section and station must match the request and
            the service case must be distinct from the factored case.
            Legacy `BeamServiceabilityV1` is rejected with `SERVICEABILITY_SCOPE_HOLD`.
        source_provenance: Caller-owned source reference of up to 240 characters.
            Defaults to `None`. Provide a reference meaningful in the caller's records.

    Returns:
        Immutable, strictly validated canonical beam request.

    Raises:
        InputContractError: If a field or cross-field relationship violates the public contract.
            Use `error.issues` for structured issue codes, paths, and messages.
        TypeError: If a required keyword is omitted or an unknown keyword is passed.

    Examples:
        Run these examples in order in one Python session. Enter the code
        after each prompt. Lines without a prompt show the expected output.

        Strength-only input with explicit depth and no span.

        >>> from math import pi
        >>> from structural_lib.core.errors import InputContractError
        >>> from structural_lib.design.is456 import beam
        >>> base = dict(
        ...     member_id="B1", story="L1", case_id="ULS-1", span_mm=None,
        ...     b_mm=300, D_mm=500, fck_nmm2=25, fy_nmm2=500,
        ...     mu_knm=150, vu_kn=75, d_dash_mm=43, asv_mm2=32 * pi,
        ... )
        >>> request = beam.input(**base, d_mm=457, source_provenance="example:B1")
        >>> request.schema_version, request.section.span_mm
        ('beam-design-input/v1', None)
        >>> payload = request.model_dump(mode="json")
        >>> _ = payload["section"].pop("span_mm")
        >>> beam.load(payload).section.span_mm is None
        True

        Use either typed depth basis in place of `d_mm`.

        >>> single_layer = beam.EffectiveDepthBasisRequestV1(
        ...     clear_cover_mm=25, stirrup_diameter_mm=8, tension_bar_diameter_mm=20,
        ... )
        >>> centroid = beam.CentroidCoverDepthRequestV1(centroid_cover_mm=43)
        >>> tuple(beam.input(**base, effective_depth_basis=basis).section.resolved_d_mm()
        ...       for basis in (single_layer, centroid))
        (457.0, 457.0)

        Use an explicit transverse grade and matching shear-steel inputs.

        >>> area_mm2 = 700
        >>> with_shear_basis = beam.input(
        ...     **base, d_mm=457, fy_transverse_nmm2=415, ast_mm2_for_shear=area_mm2,
        ...     pt_percent=100 * area_mm2 / (300 * 457),
        ... )
        >>> with_shear_basis.materials.fy_transverse_nmm2
        415.0

        Provide explicit detailing choices for a torsion request.

        >>> options = beam.BeamDetailingOptionsV1(
        ...     standard="IS456", clear_cover_mm=40, tension_bar_diameter_mm=20,
        ...     compression_bar_diameter_mm=16, side_face_bar_diameter_mm=16,
        ...     nominal_top_steel_ratio=0.25, stirrup_diameter_mm=8, stirrup_legs=2,
        ...     stirrup_spacing_support_mm=75, stirrup_spacing_mid_mm=75,
        ... )
        >>> torsion_args = dict(base, span_mm=3000, mu_knm=5, vu_kn=25, d_dash_mm=56,
        ...                     asv_mm2=options.asv_mm2)
        >>> torsion_request = beam.input(
        ...     **torsion_args, d_mm=442, tu_knm=30, primary_tension_face="BOTTOM",
        ...     detailing=options,
        ... )
        >>> torsion_request.detailing.stirrup_legs
        2

        Supply both serviceability checks with a separate service load case.
        The references and hash below are synthetic.

        >>> evidence = beam.BeamServiceabilityChecksV1(
        ...     schema_version="beam-serviceability-checks/v1",
        ...     basis=dict(
        ...         member_id="B1", service_case_id="SLS-1", station_mm=1500,
        ...         tension_face="BOTTOM", b_mm=300, h_mm=550, d_mm=500,
        ...         reinforcement_reference="example:bars-r1",
        ...         service_load_reference="example:service-actions",
        ...         source_reference="example:service-basis", source_sha256="a" * 64,
        ...     ),
        ...     deflection=dict(
        ...         method="IS456_SPAN_DEPTH", effective_span_mm=5000,
        ...         support_condition="SIMPLY_SUPPORTED", mf_tension_steel=1.2,
        ...         mf_compression_steel=1.1, span_support_reference="example:support",
        ...         modification_factors_reference="example:factors",
        ...     ),
        ...     crack_width=dict(
        ...         method="IS456_ANNEX_F_TENSION_SURFACE", exposure_class="MODERATE",
        ...         cracking_harmful=True, limit_mm=0.2, limit_reference="example:exposure",
        ...         acr_mm=60, cmin_mm=40, x_mm=150, epsilon_m=0.001,
        ...         fs_service_nmm2=200, es_nmm2=200000,
        ...         strain_geometry_reference="example:service-section",
        ...     ),
        ... )
        >>> service_args = dict(base, span_mm=5000, D_mm=550)
        >>> service_request = beam.input(**service_args, d_mm=500, serviceability=evidence)
        >>> service_request.serviceability.basis.service_case_id
        'SLS-1'

        An invalid depth combination fails before any engineering calculation.

        >>> try:
        ...     beam.input(**base, d_mm=457, effective_depth_basis=single_layer)
        ... except InputContractError as error:
        ...     print(error.issues[0].code, error.issues[0].path)
        CROSS_FIELD_CONTRACT_INVALID section

    Limitations:
        The builder validates one rectangular section and one factored action case.
        The caller supplies the actions and project criteria. Use `beam.design`
        for a calculation result and submit it for qualified review.

    Provenance:
        Field validation is owned by ``BeamDesignInputV1`` and is shared with the
        canonical CLI and REST V2 journey.
    """

    return model_validate_or_error(
        BeamDesignInputV1,
        {
            "identity": {
                "member_id": member_id,
                "story": story,
                "case_id": case_id,
            },
            "section": {
                "span_mm": span_mm,
                "b_mm": b_mm,
                "D_mm": D_mm,
                "d_mm": d_mm,
                "effective_depth_basis": effective_depth_basis,
            },
            "materials": {
                "fck_nmm2": fck_nmm2,
                "fy_nmm2": fy_nmm2,
                **(
                    {"fy_transverse_nmm2": fy_transverse_nmm2}
                    if fy_transverse_nmm2 is not None
                    else {}
                ),
            },
            "actions": {
                "mu_knm": mu_knm,
                "vu_kn": vu_kn,
                "tu_knm": tu_knm,
                **(
                    {"primary_tension_face": primary_tension_face}
                    if primary_tension_face is not None
                    else {}
                ),
            },
            "calculation_basis": {
                "d_dash_mm": d_dash_mm,
                "asv_mm2": asv_mm2,
                "pt_percent": pt_percent,
                "ast_mm2_for_shear": ast_mm2_for_shear,
            },
            "detailing": detailing,
            "serviceability": serviceability,
            "source_provenance": source_provenance,
        },
    )


def load(value: Mapping[str, object] | BeamDesignInputV1) -> BeamDesignInputV1:
    """Parse nested Python or decoded JSON into a canonical beam request.

    Parameters
    ----------
    value : Mapping[str, object] or BeamDesignInputV1
        Mapping-like decoded data for ``beam-design-input/v1``.

    Returns
    -------
    BeamDesignInputV1
        Strict typed request with no coercion of numeric strings or booleans.

    Raises
    ------
    InputContractError
        If input type, fields, values, identity, or cross-field basis is invalid.

    Examples
    --------
    >>> from structural_lib.design.is456 import beam
    >>> request = beam.load({
    ...     "identity": {"member_id": "B1", "story": "L1", "case_id": "ULS"},
    ...     "section": {"span_mm": 5000, "b_mm": 300, "D_mm": 500, "d_mm": 442},
    ...     "materials": {"fck_nmm2": 25, "fy_nmm2": 500},
    ...     "actions": {"mu_knm": 100, "vu_kn": 60, "tu_knm": 0},
    ...     "calculation_basis": {"d_dash_mm": 58, "asv_mm2": 100.53},
    ... })
    >>> request.identity.member_id
    'B1'

    Limitations
    -----------
    Parsing validates caller data only; it does not create actions, geometry,
    reinforcement choices, or qualified-review evidence.

    Provenance
    ----------
    Validation errors are translated by the shared library-owned
    ``model_validate_or_error`` boundary.
    """

    return model_validate_or_error(BeamDesignInputV1, value)


def load_json(value: str | bytes) -> BeamDesignInputV1:
    """Load a validated request directly from JSON text or UTF-8 bytes.

    Parameters
    ----------
    value : str or bytes
        Serialized BeamDesignInputV1 fields, using the units named by the request.
        UTF-8 byte-order marks are accepted; values are not silently coerced.

    Returns
    -------
    BeamDesignInputV1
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
    return model_validate_json_or_error(BeamDesignInputV1, value)


def load_supplied_check(
    value: Mapping[str, object] | BeamSuppliedCheckRequestV2,
) -> BeamSuppliedCheckRequestV2:
    """Parse the exact supplied-reinforcement V2 request.

    Parameters
    ----------
    value : Mapping[str, object] or BeamSuppliedCheckRequestV2
        Nested decoded data conforming to ``beam-supplied-check/v2``.

    Returns
    -------
    BeamSuppliedCheckRequestV2
        Strict request that preserves identity, depth, bars, stirrups, and sources.

    Raises
    ------
    InputContractError
        If the request is partial, flat/legacy, coercive, non-finite, or inconsistent.

    Examples
    --------
    >>> from structural_lib.design.is456 import beam
    >>> schema = beam.BeamSuppliedCheckRequestV2.model_json_schema()
    >>> schema["additionalProperties"]
    False

    Limitations
    -----------
    The former flat area-only payload is rejected because it cannot reconstruct
    exact layers, transverse reinforcement, or source evidence.

    Provenance
    ----------
    ``BeamSuppliedCheckRequestV2`` is the shared Python, REST, and WebSocket
    intake owner; the full executable request is in the supplied-check cookbook.
    """

    return model_validate_or_error(BeamSuppliedCheckRequestV2, value)


def load_supplied_check_json(value: str | bytes) -> BeamSuppliedCheckRequestV2:
    """Load a validated request directly from JSON text or UTF-8 bytes.

    Parameters
    ----------
    value : str or bytes
        Serialized BeamSuppliedCheckRequestV2 fields, using the units named by the request.
        UTF-8 byte-order marks are accepted; values are not silently coerced.

    Returns
    -------
    BeamSuppliedCheckRequestV2
        The same immutable request produced by ``load_supplied_check`` for a mapping.

    Raises
    ------
    InputContractError
        Malformed JSON, duplicate fields, non-finite numbers, invalid fields,
        or unsupported scope. ``error.issues`` supplies stable codes and paths.

    Examples
    --------
    Read a saved request with ``load_supplied_check_json(Path("request.json").read_bytes())``.
    A typed request round-trips with ``load_supplied_check_json(request.model_dump_json())``.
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
    return model_validate_json_or_error(BeamSuppliedCheckRequestV2, value)


def check_supplied(
    request: BeamSuppliedCheckRequestV2,
) -> BeamSuppliedCheckResultV2:
    """Evaluate exact supplied longitudinal bars and stirrups for one case.

    Parameters
    ----------
    request : BeamSuppliedCheckRequestV2
        Fully validated section, action, reinforcement, selection, and source basis.

    Returns
    -------
    BeamSuppliedCheckResultV2
        Correlated ``PASS``, ``FAIL``, or ``HOLD`` result and orthogonal envelope.

    Raises
    ------
    InputContractError
        If a non-V2 request reaches the facade boundary.
    CalculationError
        If the maintained calculation owner cannot complete the declared check.

    Examples
    --------
    >>> from structural_lib.design.is456 import beam
    >>> callable(beam.check_supplied)
    True

    Limitations
    -----------
    This rectangular-beam slice does not infer support widths or professional
    acceptance. Missing support evidence returns ``HOLD``.

    Provenance
    ----------
    Delegates without formula duplication to ``check_supplied_beam_v2``; the
    complete valid, invalid, ``FAIL``, and ``HOLD`` vectors are executable in
    the supplied-check cookbook.
    """

    if not isinstance(request, BeamSuppliedCheckRequestV2):
        raise InputContractError(
            (
                InputIssueV1(
                    code="INPUT_TYPE_INVALID",
                    path="request",
                    message="request must be BeamSuppliedCheckRequestV2",
                    received=f"<{type(request).__name__}>",
                ),
            )
        )
    return check_supplied_beam_v2(request)


def load_continuous(
    value: Mapping[str, object] | str | bytes | BeamContinuousCheckRequestV1,
) -> BeamContinuousCheckRequestV1:
    """Parse a strict supplied two-span beam request.

    Parameters
    ----------
    value : Mapping, JSON str or bytes, or BeamContinuousCheckRequestV1
        Physical supports, bar positions and revision-bound station actions.

    Returns
    -------
    BeamContinuousCheckRequestV1
        The immutable request to pass to :func:`check_continuous`.

    Raises
    ------
    InputContractError
        Duplicate rows, inconsistent topology or other invalid intake.

    Examples
    --------
    Use the complete fixture to load a complete request in the
    [two-span Python example](../cookbook/python/continuous-beam-check.md#use-the-python-api).

    Limitations
    -----------
    Accepts already normalized mm, kN and kN·m. The worked example shows
    the complete request and how to run PASS, FAIL and HOLD cases.

    Provenance
    ----------
    Uses the strict IS 456 continuous-beam request model and canonical issues.
    """
    if isinstance(value, BeamContinuousCheckRequestV1):
        return value
    if isinstance(value, (str, bytes)):
        return model_validate_json_or_error(BeamContinuousCheckRequestV1, value)
    return model_validate_or_error(BeamContinuousCheckRequestV1, value)


def check_continuous(
    request: BeamContinuousCheckRequestV1,
) -> BeamContinuousCheckResultV1:
    """Check signed flexure, shear and straight anchorage on a two-span beam.

    Parameters
    ----------
    request : BeamContinuousCheckRequestV1
        Two spans of a prismatic rectangular beam, both physical bar faces,
        three supports and concurrent actions at the declared stations.

    Returns
    -------
    BeamContinuousCheckResultV1
        Supplied ultimate disposition, exact source rows, governing checks
        and separately held service evidence.

    Raises
    ------
    TypeError
        The input is not a validated continuous-beam request.

    Examples
    --------
    Use the complete fixture to check the passing and missing-anchorage cases in the
    [two-span Python example](../cookbook/python/continuous-beam-check.md#use-the-python-api).

    Limitations
    -----------
    The check consumes already supplied actions. It holds stale, incomplete
    or unsupported evidence. Fabrication, lateral stability and service
    deflection or cracking require separate checks.

    Provenance
    ----------
    Composes the maintained IS 456 physical flexure, shear, geometry and
    anchorage checks. The result records their identities and the input hash.
    """
    return check_continuous_beam(request)


def render_continuous_html(result: BeamContinuousCheckResultV1) -> str:
    """Render the checked rows, governing cases and limits in a review report.

    Parameters
    ----------
    result : BeamContinuousCheckResultV1
        A result from :func:`check_continuous`.

    Returns
    -------
    str
        Self-contained UTF-8 HTML.

    Raises
    ------
    TypeError
        The input is not a continuous-beam result.

    Examples
    --------
    Use the complete fixture to write the revision-bound HTML in the
    [two-span Python example](../cookbook/python/continuous-beam-check.md#use-the-python-api).

    Limitations
    -----------
    The report preserves the bounded disposition and qualified-review status.

    Provenance
    ----------
    Reads the exact result and input identity without recalculating any row.
    """
    if not isinstance(result, BeamContinuousCheckResultV1):
        raise TypeError("result must be BeamContinuousCheckResultV1")
    return render_continuous_beam_html(result)


def bbs(
    result: (
        BeamDesignAndDetailResultV1
        | BeamDetailingResultV1
        | list[BeamDetailingResultV1]
    ),
) -> BeamBBSResultV1:
    """Generate a canonical BBS from exact accepted detailing results.

    Parameters
    ----------
    result : BeamDesignAndDetailResultV1, BeamDetailingResultV1, or list
        One current result with accepted detailing, or a non-empty list of
        current accepted detailing results. A combined result must carry the
        same request identity as both of its component results.

    Returns
    -------
    BeamBBSResultV1
        All-or-nothing finite bar-bending schedule with member IDs and source
        result schema versions.

    Raises
    ------
    InputContractError
        If the input type, collection, identity, or result status is unaccepted.

    Examples
    --------
    >>> from structural_lib.design.is456 import beam
    >>> callable(beam.bbs)
    True

    Limitations
    -----------
    BBS generation consumes accepted canonical detailing; it does not revise
    bars, invent a span, or convert a failed/held result into an artifact.

    Provenance
    ----------
    The facade delegates to ``generate_bbs`` and preserves the source result
    schema versions in the returned schedule.
    """

    return generate_bbs(result)


def load_cantilever(
    value: Mapping[str, object] | str | bytes | BeamCantileverCheckRequestV1,
) -> BeamCantileverCheckRequestV1:
    """Parse a strict supplied-action cantilever request.

    Parameters
    ----------
    value : Mapping, JSON str or bytes, or BeamCantileverCheckRequestV1
        Physical section, fixed-support geometry and revision-bound actions.

    Returns
    -------
    BeamCantileverCheckRequestV1
        A validated request for :func:`check_cantilever`.

    Raises
    ------
    InputContractError
        The payload violates the request contract.

    Examples
    --------
    Use the complete fixture to load the complete fixed-support request in the
    [cantilever Python example](../cookbook/python/cantilever-beam-check.md#use-the-python-api).

    Limitations
    -----------
    Coordinates are in mm from the fixed face toward the free end. Supply
    actions in kN and kN·m, including both sides of each discontinuity.

    Provenance
    ----------
    Uses the strict IS 456 cantilever request model and canonical input issues.
    """
    if isinstance(value, BeamCantileverCheckRequestV1):
        return value
    if isinstance(value, (str, bytes)):
        return model_validate_json_or_error(BeamCantileverCheckRequestV1, value)
    return model_validate_or_error(BeamCantileverCheckRequestV1, value)


def check_cantilever(
    request: BeamCantileverCheckRequestV1,
) -> BeamCantileverCheckResultV1:
    """Check signed flexure, shear and straight fixed-face anchorage.

    Parameters
    ----------
    request : BeamCantileverCheckRequestV1
        Validated section, bars and supplied station actions.

    Returns
    -------
    BeamCantileverCheckResultV1
        Checked rows, governing row IDs and revision-bound dispositions.

    Raises
    ------
    TypeError
        The request is not a validated cantilever request.

    Examples
    --------
    Use the complete fixture to run the fixed-face pass and short-anchorage failure in the
    [cantilever Python example](../cookbook/python/cantilever-beam-check.md#use-the-python-api).

    Limitations
    -----------
    Ordinary prismatic rectangular section, one bar layer per face and a
    zero-action free end. Serviceability and fabrication need separate checks.

    Provenance
    ----------
    Composes the maintained IS 456 section, shear and direct anchorage checks.
    """
    return check_cantilever_beam(request)


def render_cantilever_html(result: BeamCantileverCheckResultV1) -> str:
    """Render the checked cantilever result and its input identity.

    Parameters
    ----------
    result : BeamCantileverCheckResultV1
        A result from :func:`check_cantilever`.

    Returns
    -------
    str
        Standalone HTML retaining station sides and result dispositions.

    Raises
    ------
    TypeError
        The result is not a cantilever check result.

    Examples
    --------
    Use the complete fixture to write the fixed-face report in the
    [cantilever Python example](../cookbook/python/cantilever-beam-check.md#use-the-python-api).

    Limitations
    -----------
    Renders the supplied result without rechecking or creating a schedule.

    Provenance
    ----------
    Uses the same result and analysis revision as the JSON projection.
    """
    if not isinstance(result, BeamCantileverCheckResultV1):
        raise TypeError("result must be BeamCantileverCheckResultV1")
    return render_station_beam_html(result)


def _invalid(path: str, reason: str) -> InputContractError:
    return InputContractError(
        (InputIssueV1(code="INPUT_VALUE_INVALID", path=path, message=reason),)
    )


def _dimension(name: str, value: float) -> None:
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise _invalid(name, "Supply a finite positive number.")


def required_steel(
    *,
    width_mm: float,
    depth_mm: float,
    effective_depth_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    moment_magnitude_knm: float,
) -> FlexureResult:
    """Size tension steel for singly reinforced rectangular flexure.

    Parameters
    ----------
    width_mm, depth_mm, effective_depth_mm : float
        Width, overall depth and trial tension depth in mm.
    fck_nmm2, fy_nmm2 : float
        Concrete and steel strengths in N/mm².
    moment_magnitude_knm : float
        Non-negative factored moment magnitude in kN·m. Choose the face first.

    Returns
    -------
    FlexureResult
        Read area_mm2 for the required area in mm², or None on failure.

    Raises
    ------
    InputContractError
        Invalid dimensions, material inputs or magnitude.

    Limitations
    -----------
    A sizing calculation only. Check the actual layout and signed actions separately.

    Examples
    --------
    >>> proposal = required_steel(width_mm=300, depth_mm=550, effective_depth_mm=502,
    ...     fck_nmm2=25, fy_nmm2=500, moment_magnitude_knm=91.2091777363)
    >>> round(proposal.area_mm2, 3)
    444.511

    Provenance
    ----------
    Uses the IS 456 singly reinforced beam calculation with fy/1.15
    and the governing tabulated or tensile-strain limit.
    """
    for name, value in (
        ("width_mm", width_mm),
        ("depth_mm", depth_mm),
        ("effective_depth_mm", effective_depth_mm),
        ("fck_nmm2", fck_nmm2),
        ("fy_nmm2", fy_nmm2),
    ):
        _dimension(name, value)
    if effective_depth_mm >= depth_mm:
        raise _invalid(
            "effective_depth_mm", "Effective depth must be less than overall depth."
        )
    if (
        type(moment_magnitude_knm) not in (int, float)
        or not math.isfinite(moment_magnitude_knm)
        or moment_magnitude_knm < 0
    ):
        raise _invalid(
            "moment_magnitude_knm", "Supply a finite non-negative magnitude in kN·m."
        )
    return design_singly_reinforced(
        b=width_mm,
        d=effective_depth_mm,
        d_total=depth_mm,
        mu_knm=moment_magnitude_knm,
        fck=fck_nmm2,
        fy=fy_nmm2,
    )


def rectangular_section(
    *,
    member_id: str,
    analysis_revision: str,
    current_analysis_revision: str,
    reinforcement_revision: str,
    source_reference: str,
    width_mm: float,
    depth_mm: float,
    fck_nmm2: float,
    fy_nmm2: int,
    clear_cover_mm: float,
    aggregate_size_mm: float,
    top: tuple[int, float],
    bottom: tuple[int, float],
    link_diameter_mm: float,
    link_spacing_mm: float,
    link_fy_nmm2: int,
    link_legs: Literal[2],
    link_centreline_radius_mm: float | None = None,
    station_id: str,
    station_x_mm: float,
    required_uls: Sequence[str],
    actions: Sequence[Mapping[str, object]],
) -> BeamSectionCheckRequestV1:
    """Build one supplied rectangular section with a single row per face.

    Parameters
    ----------
    member_id, analysis_revision, current_analysis_revision, reinforcement_revision, source_reference : str
        Member and source identities. Declare the current revision independently.
    width_mm, depth_mm, clear_cover_mm, aggregate_size_mm : float
        Dimensions in mm. Clear cover is measured to the outside of the link.
    fck_nmm2, fy_nmm2, link_fy_nmm2 : float
        Concrete, main steel and link strengths in N/mm².
    top, bottom : tuple
        Each pair gives (count, diameter in mm), equally spaced inside the link.
    link_legs, link_diameter_mm, link_spacing_mm : int or float
        Two vertical legs, actual link diameter and pitch in mm.
    link_centreline_radius_mm : float, optional
        Place the outer bars no closer to the side than the bend tangent.
        Without a radius, retain the original rectangular clear envelope.
        Measure and check the actual loop separately with StraightBeam.
    station_id, station_x_mm : str and float
        One continuous cut and its position in mm.
    required_uls, actions : sequences
        Declare required ULS combination IDs separately from concurrent rows.
        Each row supplies row_id, combination_id and signed mu_knm, vu_kn, tu_knm.

    Returns
    -------
    BeamSectionCheckRequestV1
        Validated input to check_section, including every generated coordinate.

    Raises
    ------
    InputContractError
        Invalid section, row or inventory.

    Limitations
    -----------
    Use load_section for explicit coordinates, flanges or multiple layers.
    No selection, redistribution, detailing or serviceability is performed.

    Examples
    --------
    See the supplied section in the family facade cookbook.

    Provenance
    ----------
    Uses the same geometry and coverage contract as load_section.
    """
    for name, value in (
        ("width_mm", width_mm),
        ("depth_mm", depth_mm),
        ("clear_cover_mm", clear_cover_mm),
        ("link_diameter_mm", link_diameter_mm),
    ):
        _dimension(name, value)
    if link_centreline_radius_mm is not None:
        _dimension("link_centreline_radius_mm", link_centreline_radius_mm)
        if link_centreline_radius_mm <= link_diameter_mm / 2:
            raise _invalid(
                "link_centreline_radius_mm", "Supply a positive inside bend radius."
            )
    if type(link_legs) is not int or link_legs != 2:
        raise _invalid("link_legs", "Only two-legged links are supported here.")
    bars = []
    for face, pair in (("top", top), ("bottom", bottom)):
        if (
            not isinstance(pair, (tuple, list))
            or len(pair) != 2
            or type(pair[0]) is not int
            or not 2 <= pair[0] <= 38
        ):
            raise _invalid(face, "Supply (bar count of at least two, diameter in mm).")
        count, diameter = pair
        _dimension(face, diameter)
        offset = clear_cover_mm + link_diameter_mm + diameter / 2
        edge = offset
        if link_centreline_radius_mm is not None:
            edge = max(
                offset,
                clear_cover_mm + link_diameter_mm / 2 + link_centreline_radius_mm,
            )
            if 2 * edge >= min(width_mm, depth_mm):
                raise _invalid(
                    "link_centreline_radius_mm",
                    "Bend tangents must fit the clear section.",
                )
        for i in range(count):
            bars.append(
                {
                    "bar_id": f"{face[0].upper()}{i+1}",
                    "face": face,
                    "diameter_mm": diameter,
                    "x_from_left_mm": edge + i * (width_mm - 2 * edge) / (count - 1),
                    "y_from_top_mm": offset if face == "top" else depth_mm - offset,
                }
            )
    if not isinstance(required_uls, (tuple, list)):
        raise _invalid("required_uls", "Supply a sequence of combination IDs.")
    if not isinstance(actions, (tuple, list)):
        raise _invalid("actions", "Supply a sequence of signed action rows.")
    rows = []
    for i, row in enumerate(actions):
        if not isinstance(row, Mapping) or "tu_knm" not in row:
            raise _invalid(
                f"actions.{i}", "Provide each concurrent row with explicit tu_knm."
            )
        rows.append({"station_id": station_id, **row})
    return load_section(
        {
            "member_id": member_id,
            "analysis_revision": analysis_revision,
            "current_analysis_revision": current_analysis_revision,
            "reinforcement_revision": reinforcement_revision,
            "source_reference": source_reference,
            "width_mm": width_mm,
            "depth_mm": depth_mm,
            "fck_nmm2": fck_nmm2,
            "fy_nmm2": fy_nmm2,
            "clear_cover_mm": clear_cover_mm,
            "aggregate_size_mm": aggregate_size_mm,
            "link_diameter_mm": link_diameter_mm,
            "link_spacing_mm": link_spacing_mm,
            "link_fy_nmm2": link_fy_nmm2,
            "bars": bars,
            "stations": [
                {"station_id": station_id, "x_mm": station_x_mm, "side": "CONTINUOUS"}
            ],
            "combinations": [
                {
                    "combination_id": c,
                    "kind": "ULS",
                    "required_station_ids": [station_id],
                }
                for c in required_uls
            ],
            "actions": rows,
        }
    )


def load_section(
    value: Mapping[str, object] | str | bytes | BeamSectionCheckRequestV1,
) -> BeamSectionCheckRequestV1:
    """Parse a strict signed beam-section request.

    Parameters
    ----------
    value : Mapping, JSON str or bytes, or BeamSectionCheckRequestV1
        One physical section with actual bar layers and supplied action rows.

    Returns
    -------
    BeamSectionCheckRequestV1
        Validated section geometry and revision-bound actions.

    Raises
    ------
    InputContractError
        Section topology, reinforcement or action inventory is inconsistent.

    Examples
    --------
    Use the complete fixture to load a versioned physical section in the
    [signed-section Python example](../cookbook/python/signed-beam-section-check.md#use-the-python-api).

    Limitations
    -----------
    Bars use web-local x and top-down y in mm. The optional monolithic
    flange has one overhang for an L or two for a T.

    Provenance
    ----------
    Uses the strict beam-section request model and canonical input issues.
    """
    if isinstance(value, BeamSectionCheckRequestV1):
        return value
    if isinstance(value, (str, bytes)):
        return model_validate_json_or_error(BeamSectionCheckRequestV1, value)
    return model_validate_or_error(BeamSectionCheckRequestV1, value)


def check_section(request: BeamSectionCheckRequestV1) -> BeamSectionCheckResultV1:
    """Check actual reinforcement at a signed rectangular, T or L section.

    Parameters
    ----------
    request : BeamSectionCheckRequestV1
        Validated section and concurrent actions at one physical station.

    Returns
    -------
    BeamSectionCheckResultV1
        Section resistance, bar strains and governing action rows.

    Raises
    ------
    TypeError
        The request is not a validated section request.

    Examples
    --------
    Use the complete fixture to check sagging, hogging and a stale revision in the
    [signed-section Python example](../cookbook/python/signed-beam-section-check.md#use-the-python-api).

    Limitations
    -----------
    Flanges contribute in sagging only. Shear uses the web width.
    Anchorage, fabrication and serviceability need separate checks.

    Provenance
    ----------
    Composes the maintained IS 456 effective width, flexure and shear checks.
    """
    return check_section_beam(request)


def render_section_html(result: BeamSectionCheckResultV1) -> str:
    """Render a signed section result without recalculation.

    Parameters
    ----------
    result : BeamSectionCheckResultV1
        A result from :func:`check_section`.

    Returns
    -------
    str
        HTML with the checked actions, bars, layers and input identity.

    Raises
    ------
    TypeError
        The result is not a signed section result.

    Examples
    --------
    Use the complete fixture to render the checked section and its stale control in the
    [signed-section Python example](../cookbook/python/signed-beam-section-check.md#use-the-python-api).

    Limitations
    -----------
    The report covers the supplied section. Member outputs are separate.

    Provenance
    ----------
    Uses the same result and revisions as the JSON projection.
    """
    if not isinstance(result, BeamSectionCheckResultV1):
        raise TypeError("result must be BeamSectionCheckResultV1")
    return render_station_beam_html(result)


def load_instantaneous_service(
    value: Mapping[str, object] | str | bytes | BeamInstantaneousServiceInputV1,
) -> BeamInstantaneousServiceInputV1:
    """Validate the supplied member, load case and instantaneous limits.

    Parameters
    ----------
    value : Mapping, JSON str or bytes, or BeamInstantaneousServiceInputV1
        The actual physical member and one symmetric service load case.

    Returns
    -------
    BeamInstantaneousServiceInputV1
        The validated service request.

    Raises
    ------
    InputContractError
        The supplied input violates the physical or wire contract.

    Examples
    --------
    >>> callable(load_instantaneous_service)
    True

    Limitations
    -----------
    Solid rectangular simply supported or bounded two-span members.

    Provenance
    ----------
    Uses the existing beam section and continuous-member input contracts.
    """
    if isinstance(value, BeamInstantaneousServiceInputV1):
        return value
    if isinstance(value, (str, bytes)):
        return model_validate_json_or_error(BeamInstantaneousServiceInputV1, value)
    return model_validate_or_error(BeamInstantaneousServiceInputV1, value)


def load_finite_service_history(
    value: Mapping[str, object] | str | bytes | BeamServiceHistoryInputV1,
) -> BeamServiceHistoryInputV1:
    """Load the physical member and explicit finite-age service history.

    Parameters
    ----------
    value : Mapping, JSON str or bytes, or BeamServiceHistoryInputV1
        The actual member, service cases, age stages and prescribed material data.

    Returns
    -------
    BeamServiceHistoryInputV1
        The validated history request.

    Raises
    ------
    InputContractError
        The request violates the history or physical member wire contract.

    Examples
    --------
    >>> callable(load_finite_service_history)
    True

    Limitations
    -----------
    Rectangular gravity beams with a prescribed downward UDL history.
    Unequal continuous spans require current signed service rows and
    the declared free-shrinkage basis.

    Provenance
    ----------
    Uses strict physical beam and finite-age history contracts.
    """
    if isinstance(value, BeamServiceHistoryInputV1):
        return value
    if isinstance(value, (str, bytes)):
        return model_validate_json_or_error(BeamServiceHistoryInputV1, value)
    return model_validate_or_error(BeamServiceHistoryInputV1, value)


def load_section_catalogue(
    value: Mapping[str, object] | str | bytes | BeamSectionCatalogueInputV1,
) -> BeamSectionCatalogueInputV1:
    """Load two finite bottom-bar catalogues for a checked rectangular section.

    Parameters
    ----------
    value : Mapping, JSON str or bytes, or BeamSectionCatalogueInputV1
        The fixed section, signed actions and each layer's explicit options.

    Returns
    -------
    BeamSectionCatalogueInputV1
        The validated section catalogue request.

    Raises
    ------
    InputContractError
        The request violates the finite catalogue or section contract.

    Examples
    --------
    >>> callable(load_section_catalogue)
    True

    Limitations
    -----------
    Two bottom layers at fixed depths, with fixed top reinforcement.

    Provenance
    ----------
    Uses the existing signed section contract and declared bar coordinates.
    """
    if isinstance(value, BeamSectionCatalogueInputV1):
        return value
    if isinstance(value, (str, bytes)):
        return model_validate_json_or_error(BeamSectionCatalogueInputV1, value)
    return model_validate_or_error(BeamSectionCatalogueInputV1, value)
