"""Canonical service owner for the IS 456 rectangular-beam journey."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field, is_dataclass, replace
from enum import Enum
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

from structural_lib.codes.is456.beam.detailing import BeamDetailingResult
from structural_lib.codes.is13920.beam_detailing import SeismicBeamDetailing
from structural_lib.core.data_types import (
    ComplianceCaseResult,
    CrackWidthParams,
    DeflectionParams,
)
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
from structural_lib.services import bbs as bbs_service
from structural_lib.services.beam_detailing_binding import (
    _GeneratedDetailingCheck,
    _layout_hash,
    _verify_generated_detailing,
)
from structural_lib.services.canonical_family import _artifact_basis
from structural_lib.services.contracts.beam import (
    BEAM_DESIGN_SCHEMA_VERSION,
    BeamDesignInputV1,
    DetailingStandard,
    IS456ReinforcementMaterialsV1,
    MemberIdentityV1,
)
from structural_lib.services.contracts.beam_serviceability import (
    BeamServiceabilityChecksV1,
)
from structural_lib.services.contracts.common import _input_hash, _validate_copied_input
from structural_lib.services.project_beam import (
    EffectiveDepthBasisV1,
    resolve_effective_depth_v1,
)
from structural_lib.services.source_identity import (
    BEAM_SERVICEABILITY_SOURCE_BASIS,
    BEAM_STRENGTH_SOURCE_BASIS,
)

if TYPE_CHECKING:
    from structural_lib.services.beam_api import DesignAndDetailResult

__all__ = [
    "BEAM_BBS_RESULT_SCHEMA_VERSION",
    "BEAM_DESIGN_RESULT_SCHEMA_VERSION",
    "BeamBBSResultV1",
    "BeamDesignAndDetailResultV1",
    "BeamDesignResultV1",
    "BeamDetailingResultV1",
    "CanonicalBeamResult",
    "check",
    "design",
    "design_compatibility",
    "design_and_detail",
    "design_and_detail_compatibility",
    "detail",
    "generate_bbs",
]


BEAM_DESIGN_RESULT_SCHEMA_VERSION = "beam-design-result/v1"
BEAM_DETAILING_RESULT_SCHEMA_VERSION = "beam-detailing-result/v1"
BEAM_COMBINED_RESULT_SCHEMA_VERSION = "beam-design-and-detail-result/v1"
BEAM_BBS_RESULT_SCHEMA_VERSION = "beam-bbs-result/v1"


def _jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise CalculationError(
                "Canonical result contains a non-finite numeric value.",
                details={"value": str(value)},
            )
        return value
    if isinstance(value, Enum):
        return value.value
    if hasattr(value, "model_dump"):
        return _jsonable(value.model_dump(mode="python"))
    if isinstance(value, ComplianceCaseResult):
        return _jsonable(value.to_dict())
    if is_dataclass(value) and not isinstance(value, type):
        return _jsonable(asdict(value))
    if hasattr(value, "to_dict"):
        return _jsonable(value.to_dict())
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    raise CalculationError(
        "Canonical result contains an unsupported serialization value.",
        details={"type": type(value).__name__},
    )


def _jsonable_dict(value: Any) -> dict[str, Any]:
    result = _jsonable(value)
    if not isinstance(result, dict):
        raise CalculationError(
            "Canonical result serialization must produce an object.",
            details={"type": type(result).__name__},
        )
    return result


def _beam_identity(request: BeamDesignInputV1) -> ResultIdentityV1:
    return ResultIdentityV1.for_current_build(
        contract_version=BEAM_DESIGN_SCHEMA_VERSION,
        input_hash=_input_hash(request),
        calculation_identity=(
            "is456-rectangular-beam-serviceability/v1"
            if isinstance(request.serviceability, BeamServiceabilityChecksV1)
            else "is456-rectangular-beam-strength/v2"
        ),
    )


def _matches_request(
    request: BeamDesignInputV1, identity: ResultIdentityV1 | None
) -> bool:
    # model_copy can carry unvalidated fields that disappear in model_dump.
    try:
        checked = _validate_copied_input(BeamDesignInputV1, request)
    except InputContractError:
        return False
    return checked == request and identity == _beam_identity(checked)


def _envelope(
    request: BeamDesignInputV1,
    *,
    is_ok: bool,
    failed_checks: list[str] | None = None,
    verification: _GeneratedDetailingCheck | None = None,
) -> StructuralResultEnvelopeV2:
    issues = tuple(
        StructuralIssueV1(
            code="BEAM_ENGINEERING_CHECK_FAILED",
            path="calculation.failed_checks",
            message=str(check),
        )
        for check in (failed_checks or [])
    )
    return StructuralResultEnvelopeV2(
        intake_status=(
            IntakeStatus.PARTIAL
            if verification and verification.held
            else IntakeStatus.VALID
        ),
        calculation_status=CalculationStatus.COMPLETED,
        engineering_status=(
            verification.engineering_status
            if verification
            else EngineeringStatus.PASS if is_ok else EngineeringStatus.FAIL
        ),
        review_status=ReviewStatus.QUALIFIED_REVIEW_REQUIRED,
        issues=issues + (verification.issues if verification else ()),
        result_identity=_beam_identity(request),
    )


@runtime_checkable
class CanonicalBeamResult(Protocol):
    """Small maintained protocol shared by canonical beam result types."""

    schema_version: str
    request: BeamDesignInputV1
    envelope: StructuralResultEnvelopeV2

    def to_dict(self) -> dict[str, Any]: ...


@dataclass(frozen=True)
class BeamDesignResultV1:
    """Typed canonical strength-design result."""

    request: BeamDesignInputV1
    calculation: ComplianceCaseResult
    envelope: StructuralResultEnvelopeV2
    limitations: tuple[str, ...]
    assumptions: tuple[str, ...]
    provenance: tuple[str, ...]
    schema_version: str = BEAM_DESIGN_RESULT_SCHEMA_VERSION
    _artifact_basis: str | None = field(default=None, repr=False, compare=False)

    @property
    def identity(self) -> MemberIdentityV1:
        return self.request.identity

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

    def _matches_source(self) -> bool:
        identity = self.envelope.result_identity
        return (
            identity is not None
            and identity.input_hash is not None
            and _matches_request(self.request, identity)
            and self._artifact_basis
            == _artifact_basis(
                identity.input_hash,
                self.schema_version,
                self.calculation.to_dict(),
                self.engineering_status,
            )
        )

    @property
    def is_ok(self) -> bool:
        return (
            self.envelope.overall_status is OverallStatus.PASS
            and self.envelope.review_status is not ReviewStatus.REVIEWED_REJECTED
            and self._matches_source()
            and self.calculation.is_ok
        )

    def to_dict(self) -> dict[str, Any]:
        return _jsonable_dict(
            {
                "schema_version": self.schema_version,
                "identity": self.request.identity,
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


@dataclass(frozen=True)
class BeamDetailingResultV1:
    """Typed canonical detailing result with the same request identity."""

    request: BeamDesignInputV1
    detailing: BeamDetailingResult
    envelope: StructuralResultEnvelopeV2
    schema_version: str = BEAM_DETAILING_RESULT_SCHEMA_VERSION
    layout_sha256: str | None = None
    physical_flexure: tuple[dict[str, Any], ...] = ()
    _artifact_basis: str | None = field(default=None, repr=False, compare=False)

    def _layout_basis(self) -> str:
        return _artifact_basis(
            _input_hash(self.request),
            self.schema_version,
            (self.detailing, self.layout_sha256, self.physical_flexure),
            self.engineering_status,
        )

    def _bind_verified_layout(self) -> BeamDetailingResultV1:
        """Capture the complete checked layout only at the producing operation."""
        return replace(self, _artifact_basis=self._layout_basis())

    @property
    def identity(self) -> MemberIdentityV1:
        return self.request.identity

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

    def _current_envelope(self) -> StructuralResultEnvelopeV2:
        envelope = self.envelope
        if (
            not self._matches_standard()
            or not _matches_request(self.request, envelope.result_identity)
            or self._artifact_basis != self._layout_basis()
        ):
            return replace(envelope, freshness_status=FreshnessStatus.STALE)
        return envelope

    def _matches_standard(self) -> bool:
        options = self.request.detailing
        return options is not None and (
            (options.standard is DetailingStandard.IS13920)
            == isinstance(self.detailing, SeismicBeamDetailing)
        )

    @property
    def is_ok(self) -> bool:
        return (
            self._current_envelope().overall_status is OverallStatus.PASS
            and self.envelope.review_status is not ReviewStatus.REVIEWED_REJECTED
            and self.detailing.is_valid
            and self.layout_sha256 is not None
            and self.layout_sha256 == self.detailing.verified_layout_sha256
            and self.layout_sha256 == _layout_hash(self.detailing)
            and self.detailing.beam_id == self.request.identity.member_id
            and self.detailing.story == self.request.identity.story
        )

    def to_dict(self) -> dict[str, Any]:
        return _jsonable_dict(
            {
                "schema_version": self.schema_version,
                "identity": self.request.identity,
                "envelope": self._current_envelope().to_dict(),
                "detailing": self.detailing,
                "physical_flexure": self.physical_flexure,
            }
        )


@dataclass(frozen=True)
class BeamDesignAndDetailResultV1:
    """Canonical composed result accepted directly by BBS/report/export."""

    request: BeamDesignInputV1
    design: BeamDesignResultV1
    detailing: BeamDetailingResultV1
    envelope: StructuralResultEnvelopeV2
    schema_version: str = BEAM_COMBINED_RESULT_SCHEMA_VERSION

    def __post_init__(self) -> None:
        identity = self.envelope.result_identity
        if (
            self.design.request != self.request
            or self.detailing.request != self.request
            or identity is None
            or self.design.envelope.result_identity != identity
            or self.detailing.envelope.result_identity != identity
            or (
                self.envelope.overall_status is OverallStatus.PASS
                and (
                    self.design.envelope.overall_status is not OverallStatus.PASS
                    or self.detailing.envelope.overall_status is not OverallStatus.PASS
                )
            )
        ):
            raise InputContractError(
                (
                    InputIssueV1(
                        code="CONSUMER_RESULT_NOT_ACCEPTED",
                        path="result",
                        message="Combined design and detailing must agree with the combined request, result identity and acceptance status",
                    ),
                )
            )

    @property
    def identity(self) -> MemberIdentityV1:
        return self.request.identity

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

    def _current_envelope(self) -> StructuralResultEnvelopeV2:
        envelope = self.envelope
        children = (self.design.envelope, self.detailing._current_envelope())
        if any(
            child.review_status is ReviewStatus.REVIEWED_REJECTED for child in children
        ):
            envelope = replace(envelope, review_status=ReviewStatus.REVIEWED_REJECTED)
        if (
            not _matches_request(self.request, envelope.result_identity)
            or not self.design._matches_source()
            or any(child.overall_status is OverallStatus.STALE for child in children)
        ):
            return replace(envelope, freshness_status=FreshnessStatus.STALE)
        return envelope

    @property
    def is_ok(self) -> bool:
        return (
            self.envelope.overall_status is OverallStatus.PASS
            and self.envelope.review_status is not ReviewStatus.REVIEWED_REJECTED
            and _matches_request(self.request, self.envelope.result_identity)
            and self.design.is_ok
            and self.detailing.is_ok
        )

    def to_dict(self) -> dict[str, Any]:
        return _jsonable_dict(
            {
                "schema_version": self.schema_version,
                "identity": self.request.identity,
                "envelope": self._current_envelope().to_dict(),
                "design": self.design.to_dict(),
                "detailing": self.detailing.to_dict(),
            }
        )


@dataclass(frozen=True)
class BeamBBSResultV1:
    """Canonical BBS content generated only from accepted detailing results."""

    member_ids: tuple[str, ...]
    items: tuple[bbs_service.BBSLineItem, ...]
    summary: bbs_service.BBSummary
    source_result_schema_versions: tuple[str, ...]
    schema_version: str = BEAM_BBS_RESULT_SCHEMA_VERSION

    @property
    def total_weight_kg(self) -> float:
        return self.summary.total_weight_kg

    def to_dict(self) -> dict[str, Any]:
        return _jsonable_dict(
            {
                "schema_version": self.schema_version,
                "member_ids": self.member_ids,
                "items": self.items,
                "summary": self.summary,
                "source_result_schema_versions": self.source_result_schema_versions,
            }
        )


def _resolved_depth(request: BeamDesignInputV1) -> float:
    basis = request.section.effective_depth_basis
    return resolve_effective_depth_v1(
        D_mm=request.section.D_mm,
        d_mm=request.section.d_mm,
        effective_depth_basis=basis.to_service() if basis is not None else None,
    ).d_mm


def design(request: BeamDesignInputV1) -> BeamDesignResultV1:
    """Run the canonical rectangular-beam design journey.

    Parameters
    ----------
    request : BeamDesignInputV1
        Strict caller-owned identity, section, materials, actions, and basis.

    Returns
    -------
    BeamDesignResultV1
        Required reinforcement, intermediate check values, and the separate
        intake, calculation, engineering and qualified-review statuses.
        An inadequate evaluated section returns engineering ``FAIL``.

    Raises
    ------
    InputContractError
        If ``request`` is not a ``BeamDesignInputV1``.
    CalculationError
        If the maintained calculation owner cannot complete the calculation.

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
    >>> beam.design(request).engineering_status.value
    'PASS'

    Limitations
    -----------
    The caller supplies factored actions and geometry. The calculation returns
    required reinforcement within the rectangular-beam profile and evaluates
    the bounded serviceability checks when supplied. Use ``check_supplied`` to
    evaluate a specific reinforcement layout. Results require qualified review.

    Provenance
    ----------
    Delegates to the maintained IS 456 beam calculation owner and returns its
    clause/source basis in the canonical result.
    """

    if not isinstance(request, BeamDesignInputV1):
        raise InputContractError(
            (
                InputIssueV1(
                    code="INPUT_TYPE_INVALID",
                    path="request",
                    message="request must be BeamDesignInputV1",
                    received=f"<{type(request).__name__}>",
                ),
            )
        )
    from structural_lib.services.beam_api import _design_beam_is456_calculation

    request = _validate_copied_input(BeamDesignInputV1, request)
    detailing = request.detailing
    service = request.serviceability
    deflection_params: DeflectionParams | None = None
    crack_width_params: CrackWidthParams | None = None
    if isinstance(service, BeamServiceabilityChecksV1):
        deflection, crack = service.deflection, service.crack_width
        deflection_params = {
            "span_mm": deflection.effective_span_mm,
            "d_mm": service.basis.d_mm,
            "support_condition": deflection.support_condition,
            "mf_tension_steel": deflection.mf_tension_steel,
            "mf_compression_steel": deflection.mf_compression_steel,
            "mf_flanged": 1.0,
        }
        crack_width_params = {
            "exposure_class": crack.exposure_class,
            "cracking_harmful": crack.cracking_harmful,
            "limit_mm": crack.limit_mm,
            "acr_mm": crack.acr_mm,
            "cmin_mm": crack.cmin_mm,
            "h_mm": service.basis.h_mm,
            "x_mm": crack.x_mm,
            "epsilon_m": crack.epsilon_m,
            "fs_service_nmm2": crack.fs_service_nmm2,
            "es_nmm2": crack.es_nmm2,
        }
    corner_centres = None
    if request.actions.tu_knm > 0:
        assert detailing is not None
        corner_centres = EffectiveDepthBasisV1(
            clear_cover_mm=detailing.clear_cover_mm,
            stirrup_diameter_mm=detailing.stirrup_diameter_mm,
            tension_bar_diameter_mm=detailing.tension_bar_diameter_mm,
        ).corner_bar_centres_mm(
            request.section.b_mm,
            request.section.D_mm,
            compression_bar_diameter_mm=detailing.compression_bar_diameter_mm,
        )
    calculation = _design_beam_is456_calculation(
        units="IS456",
        case_id=request.identity.case_id,
        mu_knm=request.actions.mu_knm,
        vu_kn=request.actions.vu_kn,
        b_mm=request.section.b_mm,
        D_mm=request.section.D_mm,
        d_mm=request.section.d_mm,
        effective_depth_basis=(
            request.section.effective_depth_basis.to_service()
            if request.section.effective_depth_basis is not None
            else None
        ),
        fck_nmm2=request.materials.fck_nmm2,
        fy_nmm2=request.materials.fy_nmm2,
        fy_transverse_nmm2=(
            request.materials.fy_transverse_nmm2
            if isinstance(request.materials, IS456ReinforcementMaterialsV1)
            else None
        ),
        torsion_corner_bar_centres_mm=corner_centres,
        d_dash_mm=request.calculation_basis.d_dash_mm,
        asv_mm2=request.calculation_basis.asv_mm2,
        pt_percent=request.calculation_basis.pt_percent,
        ast_mm2_for_shear=request.calculation_basis.ast_mm2_for_shear,
        deflection_params=deflection_params,
        crack_width_params=crack_width_params,
        source_basis=(
            BEAM_SERVICEABILITY_SOURCE_BASIS
            if isinstance(service, BeamServiceabilityChecksV1)
            else BEAM_STRENGTH_SOURCE_BASIS
        ),
        tu_knm=request.actions.tu_knm,
        cover_mm=detailing.clear_cover_mm if detailing is not None else None,
        stirrup_dia_mm=(
            detailing.stirrup_diameter_mm if detailing is not None else None
        ),
        stirrup_legs=detailing.stirrup_legs if detailing is not None else None,
    )
    envelope = _envelope(
        request, is_ok=calculation.is_ok, failed_checks=calculation.failed_checks
    )
    return BeamDesignResultV1(
        request=request,
        calculation=calculation,
        envelope=envelope,
        _artifact_basis=_artifact_basis(
            _input_hash(request),
            BEAM_DESIGN_RESULT_SCHEMA_VERSION,
            calculation.to_dict(),
            envelope.engineering_status,
        ),
        limitations=(
            "Rectangular IS 456 beam strength with only explicitly requested bounded serviceability checks.",
            "Factored actions are supplied by the caller; load generation is excluded.",
            "Service factors, service strains and bar revision are caller evidence, not independently derived or installed-steel acceptance.",
            "Span/depth <=10 m and Annex F tension-surface flexural cracks only; direct/long-term deflection and other cracking remain outside this route.",
        ),
        assumptions=("Actions use the documented non-negative magnitude convention.",),
        provenance=("IS 456 maintained calculation owners",)
        + (
            BEAM_SERVICEABILITY_SOURCE_BASIS.source_ids
            + (str(BEAM_SERVICEABILITY_SOURCE_BASIS.applicability_review_id),)
            if isinstance(service, BeamServiceabilityChecksV1)
            else ()
        ),
    )


def check(request: BeamDesignInputV1) -> BeamDesignResultV1:
    """Evaluate a canonical request without converting failure into an exception.

    Parameters
    ----------
    request : BeamDesignInputV1
        Strict canonical beam request.

    Returns
    -------
    BeamDesignResultV1
        The same typed result as ``design`` with explicit engineering status.

    Raises
    ------
    InputContractError
        If the request type is not the canonical input contract.
    CalculationError
        If the maintained calculation cannot complete.

    Examples
    --------
    >>> from structural_lib.design.is456 import beam
    >>> request = beam.input(
    ...     member_id="B1", story="L1", case_id="ULS", span_mm=None,
    ...     b_mm=300, D_mm=500, d_mm=450, d_dash_mm=43, fck_nmm2=25,
    ...     fy_nmm2=500, mu_knm=120, vu_kn=450, asv_mm2=100, pt_percent=1.0,
    ... )
    >>> result = beam.check(request)
    >>> result.engineering_status.value
    'FAIL'
    >>> result.calculation.shear.errors[0].code
    'E_SHEAR_001'

    Limitations
    -----------
    This is a semantic alias for required-design evaluation, not the supplied-
    reinforcement V2 check. Use ``check_supplied`` for exact installed bars.

    Provenance
    ----------
    Delegates directly to ``design`` and therefore has identical calculation
    and result ownership.
    """

    return design(request)


def design_compatibility(**arguments: Any) -> ComplianceCaseResult:
    """Execute the retained signature through the shared calculation owner.

    The compatibility signature lacks canonical member/story/span identity, so
    it cannot truthfully fabricate a ``BeamDesignInputV1``. It still delegates
    through this service owner and shares the exact calculation function used by
    the canonical request path.
    """

    from structural_lib.services.beam_api import _design_beam_is456_calculation

    return _design_beam_is456_calculation(**arguments)


def design_and_detail_compatibility(**arguments: Any) -> DesignAndDetailResult:
    """Execute the retained combined signature through this service owner."""

    from structural_lib.services.beam_api import (
        _design_and_detail_beam_is456_calculation,
    )

    return _design_and_detail_beam_is456_calculation(**arguments)


def detail(
    design_result: BeamDesignResultV1,
    *,
    detailing_standard: DetailingStandard | None = None,
) -> BeamDetailingResultV1:
    """Create explicit detailing from a completed canonical design result.

    Parameters
    ----------
    design_result : BeamDesignResultV1
        Completed canonical design whose request includes detailing options.
    detailing_standard : DetailingStandard, optional
        Use the standard already selected in ``request.detailing`` when omitted.
        An explicit argument is an assertion and must match that choice.

    Returns
    -------
    BeamDetailingResultV1
        Typed detailing and result envelope bound to the source request.

    Raises
    ------
    InputContractError
        If the source type/status/options are unacceptable or the standard,
        serviceability, torsion, spacing, side-face or generated-depth basis is
        incomplete or inconsistent.
    ValueError
        If the maintained detailing owner rejects an unsupported value outside
        the translated public issue cases.

    Examples
    --------
    >>> from structural_lib.design.is456 import beam
    >>> callable(beam.detail)
    True

    Limitations
    -----------
    This operation consumes explicit options. It does not choose project bar
    stock, revise service analysis, or approve detailing for construction.

    Provenance
    ----------
    Delegates to ``detail_beam_is456`` and retains the canonical request and
    calculation envelope in the returned result.
    """

    if not isinstance(design_result, BeamDesignResultV1):
        raise InputContractError(
            (
                InputIssueV1(
                    code="CONSUMER_TYPE_INVALID",
                    path="design_result",
                    message="design_result must be BeamDesignResultV1",
                    received=f"<{type(design_result).__name__}>",
                ),
            )
        )
    request = design_result.request
    if (
        design_result.envelope.overall_status
        not in (OverallStatus.PASS, OverallStatus.FAIL)
        or design_result.envelope.review_status is ReviewStatus.REVIEWED_REJECTED
        or not _matches_request(request, design_result.envelope.result_identity)
    ):
        raise InputContractError(
            (
                InputIssueV1(
                    code="CONSUMER_RESULT_NOT_ACCEPTED",
                    path="design_result.envelope",
                    message="Detailing requires a current completed design for the same request",
                    received=design_result.envelope.overall_status.value,
                ),
            )
        )
    if isinstance(request.serviceability, BeamServiceabilityChecksV1):
        raise InputContractError(
            (
                InputIssueV1(
                    code="CONSUMER_RESULT_NOT_ACCEPTED",
                    path="request.serviceability",
                    message="SERVICEABILITY_DETAILING_SCOPE_HOLD: generated bars require a new service analysis and bar-revision binding; the supplied service PASS cannot certify automatic detailing or BBS",
                ),
            )
        )
    options = request.detailing
    if options is None:
        raise InputContractError(
            (
                InputIssueV1(
                    code="DOWNSTREAM_INPUT_MISSING",
                    path="request.detailing",
                    message="explicit detailing options are required",
                    suggestion="Build BeamDetailingOptionsV1 and include it in the request.",
                ),
            )
        )
    if detailing_standard is None:
        detailing_standard = options.standard
    if options.standard is not detailing_standard:
        raise InputContractError(
            (
                InputIssueV1(
                    code="DETAILING_STANDARD_CONFLICT",
                    path="detailing_standard",
                    message="argument must match request.detailing.standard",
                    received=str(detailing_standard),
                    allowed_values=(options.standard.value,),
                ),
            )
        )
    span_mm = request.section.span_mm
    assert span_mm is not None
    from structural_lib.services.beam_api import detail_beam_is456

    calculation = design_result.calculation
    # Verify the exact produced calculation without sizing the beam again.
    if not design_result._matches_source():
        raise InputContractError(
            (
                InputIssueV1(
                    code="CONSUMER_RESULT_NOT_ACCEPTED",
                    path="design_result.calculation",
                    message="Stored beam calculation does not match the current request. Rerun design.",
                ),
            )
        )
    torsion = calculation.torsion
    if torsion is not None:
        if request.section.b_mm > 450:
            raise InputContractError(
                (
                    InputIssueV1(
                        code="CONSUMER_RESULT_NOT_ACCEPTED",
                        path="request.section.b_mm",
                        message="TORSION_DETAILING_SECTION_UNSUPPORTED: widths above 450 mm require additional transverse/internal distribution outside the two-legged closed-stirrup route",
                    ),
                )
            )
        if request.section.D_mm > 450 and options.side_face_bar_diameter_mm is None:
            raise InputContractError(
                (
                    InputIssueV1(
                        code="DOWNSTREAM_INPUT_MISSING",
                        path="request.detailing.side_face_bar_diameter_mm",
                        message="TORSION_SIDE_FACE_BAR_REQUIRED: an explicit diameter is required for the additional longitudinal bars on both side faces",
                    ),
                )
            )
        if (
            max(
                options.stirrup_spacing_support_mm,
                options.stirrup_spacing_mid_mm,
            )
            > torsion.stirrup_spacing + 1e-9
        ):
            raise InputContractError(
                (
                    InputIssueV1(
                        code="CROSS_FIELD_CONTRACT_INVALID",
                        path="request.detailing.stirrup_spacing_mid_mm",
                        message="TORSION_STIRRUP_SPACING_EXCEEDED: selected support and midspan spacings must not exceed the calculated torsion limit",
                        received=max(
                            options.stirrup_spacing_support_mm,
                            options.stirrup_spacing_mid_mm,
                        ),
                    ),
                )
            )

    opposite_required = (
        max(calculation.flexure.Asc_required, torsion.Ast_opposite_mm2)
        if torsion is not None
        else calculation.flexure.Asc_required
    )
    try:
        detailing = detail_beam_is456(
            units="IS456",
            beam_id=request.identity.member_id,
            story=request.identity.story,
            b_mm=request.section.b_mm,
            D_mm=request.section.D_mm,
            span_mm=span_mm,
            cover_mm=options.clear_cover_mm,
            fck_nmm2=request.materials.fck_nmm2,
            fy_nmm2=request.materials.fy_nmm2,
            ast_start_mm2=calculation.flexure.Ast_required,
            ast_mid_mm2=calculation.flexure.Ast_required,
            ast_end_mm2=calculation.flexure.Ast_required,
            asc_start_mm2=opposite_required,
            asc_mid_mm2=opposite_required,
            asc_end_mm2=opposite_required,
            stirrup_dia_mm=options.stirrup_diameter_mm,
            stirrup_spacing_start_mm=options.stirrup_spacing_support_mm,
            stirrup_spacing_mid_mm=options.stirrup_spacing_mid_mm,
            stirrup_spacing_end_mm=options.stirrup_spacing_support_mm,
            is_seismic=detailing_standard is DetailingStandard.IS13920,
            preferred_tension_bar_dia_mm=options.tension_bar_diameter_mm,
            preferred_compression_bar_dia_mm=options.compression_bar_diameter_mm,
            nominal_top_steel_ratio=options.nominal_top_steel_ratio,
            stirrup_legs=options.stirrup_legs,
            torsion_primary_required_mm2=(
                calculation.flexure.Ast_required if torsion is not None else None
            ),
            torsion_opposite_required_mm2=(
                torsion.Ast_opposite_mm2 if torsion is not None else 0.0
            ),
            torsion_max_stirrup_spacing_mm=(
                torsion.stirrup_spacing if torsion is not None else None
            ),
            side_face_bar_dia_mm=options.side_face_bar_diameter_mm,
            primary_tension_face=(request.actions.primary_tension_face or "BOTTOM"),
        )
    except ValueError as exc:
        if str(exc).startswith("TORSION_"):
            raise InputContractError(
                (
                    InputIssueV1(
                        code="CONSUMER_RESULT_NOT_ACCEPTED",
                        path="request.detailing",
                        message=str(exc),
                    ),
                )
            ) from exc
        raise
    verified = _verify_generated_detailing(
        detailing,
        strength_passed=design_result.is_ok,
        d_mm=request.section.resolved_d_mm(),
        d_dash_mm=request.calculation_basis.d_dash_mm,
        compression_required_mm2=calculation.flexure.Asc_required,
        assumed_asv_mm2=request.calculation_basis.asv_mm2,
        maximum_spacing_mm=calculation.shear.spacing,
        flexural_ast_mm2=calculation.flexure.Ast_required,
        moment_knm=(torsion.Me_knm if torsion is not None else request.actions.mu_knm),
        shear_kn=torsion.Ve_kn if torsion is not None else request.actions.vu_kn,
        opposite_moment_knm=torsion.Me_opposite_knm if torsion is not None else 0.0,
        fck_nmm2=request.materials.fck_nmm2,
        fy_nmm2=request.materials.fy_nmm2,
        pt_percent=request.calculation_basis.pt_percent,
        ast_mm2_for_shear=request.calculation_basis.ast_mm2_for_shear,
        primary_tension_face=request.actions.primary_tension_face or "BOTTOM",
    )
    detailing = verified.detailing
    return BeamDetailingResultV1(
        request=request,
        detailing=detailing,
        layout_sha256=detailing.verified_layout_sha256,
        physical_flexure=verified.physical_flexure,
        envelope=_envelope(
            request,
            verification=verified,
            is_ok=design_result.is_ok and detailing.is_valid,
            failed_checks=design_result.calculation.failed_checks,
        ),
    )._bind_verified_layout()


def design_and_detail(
    request: BeamDesignInputV1,
    *,
    detailing_standard: DetailingStandard | None = None,
) -> BeamDesignAndDetailResultV1:
    """Compose canonical design and detailing without hidden choices.

    Parameters
    ----------
    request : BeamDesignInputV1
        Strict request containing complete detailing options.
    detailing_standard : DetailingStandard, optional
        Use ``request.detailing.standard`` when omitted. An explicit argument
        must match it; the request always carries the caller's standard choice.

    Returns
    -------
    BeamDesignAndDetailResultV1
        Design and detailing results with one fail-closed aggregate envelope.

    Raises
    ------
    InputContractError
        If design/detailing intake, scope, or standard reconciliation fails.
    CalculationError
        If the maintained strength calculation cannot complete.

    Examples
    --------
    >>> from structural_lib.design.is456 import beam
    >>> callable(beam.design_and_detail)
    True

    Limitations
    -----------
    Composition does not turn a ``FAIL`` into ``PASS`` and does not create
    project load, stock, review, or construction-approval evidence.

    Provenance
    ----------
    Calls the exact canonical ``design`` and ``detail`` owners sequentially and
    aggregates their existing result identities.
    """

    design_result = design(request)
    detailing_result = detail(design_result, detailing_standard=detailing_standard)
    return BeamDesignAndDetailResultV1(
        request=design_result.request,
        design=design_result,
        detailing=detailing_result,
        envelope=detailing_result.envelope,
    )


def _accepted_detailing(value: object) -> tuple[BeamDetailingResult, str]:
    if isinstance(value, BeamDesignAndDetailResultV1):
        if not value.is_ok:
            raise InputContractError(
                (
                    InputIssueV1(
                        code="CONSUMER_RESULT_NOT_ACCEPTED",
                        path="result.engineering_status",
                        message="BBS requires a current, accepted combined result",
                        received=value.envelope.overall_status.value,
                    ),
                )
            )
        return value.detailing.detailing, value.schema_version
    if isinstance(value, BeamDetailingResultV1):
        if not value.is_ok:
            raise InputContractError(
                (
                    InputIssueV1(
                        code="CONSUMER_RESULT_NOT_ACCEPTED",
                        path="result.engineering_status",
                        message="BBS requires current, accepted detailing",
                        received=value.envelope.overall_status.value,
                    ),
                )
            )
        return value.detailing, value.schema_version
    raise InputContractError(
        (
            InputIssueV1(
                code="CONSUMER_TYPE_INVALID",
                path="result",
                message=(
                    "BBS accepts BeamDesignAndDetailResultV1, "
                    "BeamDetailingResultV1, or a sequence of detailing results"
                ),
                received=f"<{type(value).__name__}>",
            ),
        )
    )


def generate_bbs(
    result: (
        BeamDesignAndDetailResultV1
        | BeamDetailingResultV1
        | list[BeamDetailingResultV1]
    ),
) -> BeamBBSResultV1:
    """Generate all-or-nothing BBS content from named canonical result types."""

    if isinstance(result, list):
        values: list[object] = list(result)
    else:
        values = [result]
    if not values:
        raise InputContractError(
            (
                InputIssueV1(
                    code="COLLECTION_EMPTY",
                    path="result",
                    message="at least one canonical detailing result is required",
                ),
            )
        )
    accepted = [_accepted_detailing(value) for value in values]
    try:
        details = bbs_service.qualify_combined_detailing_ids(
            [item[0] for item in accepted]
        )
    except ValueError as exc:
        raise InputContractError(
            (
                InputIssueV1(
                    code="CONSUMER_RESULT_NOT_ACCEPTED",
                    path="result",
                    message=str(exc),
                ),
            )
        ) from exc
    items: list[bbs_service.BBSLineItem] = []
    for detailing in details:
        items.extend(bbs_service.generate_bbs_from_detailing(detailing))
    summary = bbs_service.calculate_bbs_summary(
        items, details[0].beam_id if len(details) == 1 else "PROJECT"
    )
    return BeamBBSResultV1(
        member_ids=tuple(detailing.beam_id for detailing in details),
        items=tuple(items),
        summary=summary,
        source_result_schema_versions=tuple(item[1] for item in accepted),
    )
