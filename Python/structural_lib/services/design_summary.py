"""Small read-only projections of checked Python results. No design decisions here."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

from structural_lib.codes.is456.slab.detailing import (
    SlabStripCheck,
    _CheckedSlabFailure,
    _SlabClearance,
)
from structural_lib.codes.is456.slab.models import SlabCapacityFailureResult
from structural_lib.codes.is456.slab.shear import SlabShearResult
from structural_lib.core.data_types import FlexureResult, TorsionResult
from structural_lib.core.result_contract import (
    FreshnessStatus,
    ReviewStatus,
    StructuralIssueV1,
)
from structural_lib.core.version import get_library_content_identity
from structural_lib.services import beam_continuous, footing_api
from structural_lib.services.beam_instantaneous_service import (
    WORKFLOW as _INSTANTANEOUS,
)
from structural_lib.services.canonical_beam import (
    BeamDesignAndDetailResultV1,
    BeamDesignResultV1,
    BeamDetailingResultV1,
    _matches_request,
)
from structural_lib.services.canonical_family import CanonicalFamilyResultV1
from structural_lib.services.combined_footing_api import (
    SymmetricCombinedFootingDesignResult,
)
from structural_lib.services.contracts.common import _input_hash
from structural_lib.services.deep_beam_api import SimplySupportedDeepBeamDesignResult
from structural_lib.services.flat_slab_api import RegularInteriorFlatSlabDesignResult
from structural_lib.services.slab_action_set import SlabActionSetResultV1
from structural_lib.services.slab_api import (
    CompleteOneWaySlabDesignResult,
    ContinuousOneWaySlabDesignResult,
    TwoWaySlabPanelWorkflowResult,
    _ContinuousOneWaySlabStrengthResult,
)
from structural_lib.services.staircase_api import StraightFlightStaircaseResult
from structural_lib.services.strap_footing_api import (
    PropertyLineStrapFootingDesignResult,
)
from structural_lib.services.supplied_beam_check import (
    _CALCULATION_ID as _SUPPLIED_CALCULATION_ID,
)
from structural_lib.services.supplied_beam_check import (
    BeamSuppliedCheckResultV2,
)
from structural_lib.services.wall_api import BracedWallDesignResult


@dataclass(frozen=True)
class CheckSummary:
    """One native outcome. Signed demands retain their sign. Limits are magnitudes."""

    check: str
    status: str
    value: float | None = None
    unit: str | None = None
    limit: float | None = None
    face: str | None = None
    direction: str | None = None
    effective_depth_mm: float | None = None
    width_mm: float | None = None
    row_id: str | None = None
    combination_id: str | None = None
    reason: str | None = None
    shear_kn: float | None = None
    torsion_knm: float | None = None
    shear_utilization: float | None = None
    flexure_utilization: float | None = None


@dataclass(frozen=True)
class DesignSummary:
    """Projection for one calculation scope. Retain the native result for evidence."""

    scope: str
    case_id: str | None
    status: str
    engineering_status: str
    checks: tuple[CheckSummary, ...] = field(repr=False)
    governing: dict[str, str] = field(default_factory=dict)
    limitations: tuple[str, ...] = field(default=(), repr=False)
    review_required: bool = field(default=True, init=False)
    issues: tuple[StructuralIssueV1, ...] = field(default=(), repr=False)

    @property
    def failed_checks(self) -> tuple[str, ...]:
        """Known failures, including those on partial or stale results."""
        return tuple(c.check for c in self.checks if c.status == "FAIL")

    @property
    def open_checks(self) -> tuple[str, ...]:
        """Missing or unresolved evidence in this scope."""
        return tuple(
            c.check
            for c in self.checks
            if c.status not in {"PASS", "FAIL", "CALCULATED"}
        )

    @property
    def eligible(self) -> bool:
        """Only for comparison within this exact scope. Never grants approval."""
        return self.status == self.engineering_status == "PASS" and not (
            self.failed_checks or self.open_checks
        )


def _outcome(passed: bool) -> str:
    return "PASS" if passed else "FAIL"


def _strip(
    name: str,
    strip: SlabStripCheck,
    *,
    direction: str | None = None,
    width_mm: float | None = 1000.0,
) -> list[CheckSummary]:
    moment = CheckSummary(
        name,
        _outcome(strip.is_adequate),
        strip.moment_knm_per_m,
        "kN·m/m",
        strip.resistance_knm_per_m,
        strip.tension_face,
        direction,
        strip.effective_depth_mm,
        width_mm,
    )
    return [
        moment,
        replace(
            moment,
            check=name + ".strain",
            status=_outcome(strip.strain_passed),
            value=strip.tension_strain,
            unit="strain",
            limit=strip.minimum_tension_strain,
        ),
    ]


def _clearance_failures(
    region: str, clearances: tuple[_SlabClearance, ...]
) -> list[CheckSummary]:
    return [
        CheckSummary(
            f"{region}.{item.check}",
            "FAIL",
            item.available_mm,
            "mm",
            item.required_mm,
            reason=item.source,
        )
        for item in clearances
        if not item.passed
    ]


def _slab_checks(
    c: (
        CompleteOneWaySlabDesignResult
        | ContinuousOneWaySlabDesignResult
        | TwoWaySlabPanelWorkflowResult
        | SlabCapacityFailureResult
    ),
) -> list[CheckSummary]:
    checks: list[CheckSummary] = []
    shear: SlabShearResult | None
    if isinstance(c, SlabCapacityFailureResult):
        negative = "negative" in c.governing_region
        checks.append(
            CheckSummary(
                c.governing_region,
                "FAIL",
                -c.factored_moment_knm if negative else c.factored_moment_knm,
                "kN·m",
                c.limiting_moment_knm,
                face="top" if negative else "bottom",
                width_mm=(
                    c.strip_width_mm if isinstance(c, _CheckedSlabFailure) else None
                ),
                reason=c.component,
            )
        )
        if not isinstance(c, _CheckedSlabFailure):
            return checks
        for row in c.strips:
            checks.extend(
                _clearance_failures(row.sizing.region_id, row.reinforcement.clearances)
            )
            strip = row.reinforcement.supplied_flexure
            if strip:
                name = row.sizing.region_id
                checks.extend(
                    _strip(
                        name + ".supplied",
                        strip,
                        width_mm=c.strip_width_mm,
                        direction=(
                            name[0].upper() if name.startswith(("x_", "y_")) else "main"
                        ),
                    )
                )
        shear = c.shear
    elif isinstance(c, CompleteOneWaySlabDesignResult):
        main = c.reinforcement
        if isinstance(main.flexure, SlabCapacityFailureResult):
            return _slab_checks(main.flexure)
        if main.detailing:
            if main.detailing.supplied_flexure:
                checks.extend(
                    _strip(
                        "main",
                        main.detailing.supplied_flexure,
                        direction="main",
                        width_mm=main.flexure.design_strip_width_mm,
                    )
                )
            checks.extend(
                CheckSummary(item.check_id, "FAIL", item.actual, item.unit, item.limit)
                for item in main.detailing.governing_checks
                if not item.passed
                and item.check_id not in ("P8-MAIN-STRAIN-01", "P8-MAIN-RESISTANCE-01")
            )
        shear = c.shear
    elif isinstance(c, ContinuousOneWaySlabDesignResult):
        for region in (
            c.positive_reinforcement,
            c.negative_reinforcement,
            c.distribution_reinforcement,
        ):
            checks.extend(_clearance_failures(region.region_id, region.clearances))
            if region.supplied_flexure:
                checks.extend(
                    _strip(
                        region.region_id,
                        region.supplied_flexure,
                        direction="main",
                        width_mm=c.flexure.input.geometry.strip_width_mm,
                    )
                )
            if not region.is_adequate:
                checks.append(CheckSummary(region.region_id + ".reinforcement", "FAIL"))
        shear = c.shear
    else:
        panel = c.panel
        if isinstance(panel, SlabCapacityFailureResult):
            return _slab_checks(panel)
        for direction, zones in (
            ("X", (panel.x_positive, panel.x_negative)),
            ("Y", (panel.y_positive, panel.y_negative)),
        ):
            for zone in zones:
                steel = zone.reinforcement
                checks.extend(_clearance_failures(zone.region_id, steel.clearances))
                if steel.supplied_flexure:
                    checks.extend(
                        _strip(
                            zone.region_id, steel.supplied_flexure, direction=direction
                        )
                    )
                if not steel.is_adequate:
                    checks.append(
                        CheckSummary(zone.region_id + ".reinforcement", "FAIL")
                    )
        edge = panel.edge_strip_reinforcement
        checks.extend(_clearance_failures(edge.region_id, edge.clearances))
        for corner in panel.corner_torsion:
            checks.extend(_clearance_failures(corner.corner.value, corner.clearances))
        if not panel.nominal_reinforcement_is_adequate:
            checks.append(CheckSummary("panel.reinforcement", "FAIL"))
        if any(
            corner.physical_coverage_status == "HOLD" for corner in panel.corner_torsion
        ):
            checks.append(CheckSummary("corner_torsion.coverage", "HOLD"))
        shear = panel.shear
    if shear:
        checks.append(
            CheckSummary(
                "shear",
                _outcome(shear.is_safe_without_shear_reinforcement),
                shear.tau_v_n_per_mm2,
                "N/mm²",
                min(shear.design_tau_c_n_per_mm2, shear.tau_c_max_n_per_mm2),
            )
        )
    service = c.serviceability
    if service:
        checks.append(
            CheckSummary(
                "reviewed_span_depth",
                _outcome(service.is_satisfied),
                service.actual_span_depth_ratio,
                "ratio",
                service.reviewed_modified_span_depth_limit,
            )
        )
    return checks


def _action_checks(
    c: SlabActionSetResultV1, governing: dict[str, str]
) -> list[CheckSummary]:
    checks: list[CheckSummary] = []
    governing.update({k: v for k, v in c.governing_ids.items() if v is not None})
    for row_id, row in c.rows.items():
        owner = row.owner_result
        strips: dict[str, SlabStripCheck | None] = {}
        if isinstance(owner, _CheckedSlabFailure):
            strips = {
                cut.action_key: cut.reinforcement.supplied_flexure
                for cut in owner.strips
            }
        elif isinstance(
            owner,
            (ContinuousOneWaySlabDesignResult, _ContinuousOneWaySlabStrengthResult),
        ):
            strips = {
                "positive_midspan": owner.positive_reinforcement.supplied_flexure,
                "negative_support": owner.negative_reinforcement.supplied_flexure,
            }
        elif isinstance(owner, TwoWaySlabPanelWorkflowResult) and not isinstance(
            owner.panel, SlabCapacityFailureResult
        ):
            panel = owner.panel
            strips = {
                "x_positive": panel.x_positive.reinforcement.supplied_flexure,
                "x_negative": panel.x_negative.reinforcement.supplied_flexure,
                "y_positive": panel.y_positive.reinforcement.supplied_flexure,
                "y_negative": panel.y_negative.reinforcement.supplied_flexure,
            }
        for name, item in row.checks.items():
            if governing.get(name) == row_id or item.status != "PASS":
                key = name.partition(".")[0]
                strip = strips.get(key)
                if strip is not None and name.endswith(
                    (".supplied_resistance", ".supplied_strain")
                ):
                    demand, strain = _strip(
                        key,
                        strip,
                        direction=(
                            key[0].upper() if key.startswith(("x_", "y_")) else "main"
                        ),
                    )
                    native = strain if name.endswith(".supplied_strain") else demand
                    checks.append(
                        replace(
                            native,
                            check=f"{row_id}.{name}",
                            status=item.status,
                            row_id=row_id,
                            reason=item.reason,
                        )
                    )
                elif name.endswith((".cover", ".parallel_gap", ".clear_spacing")):
                    checks.append(
                        CheckSummary(
                            f"{row_id}.{name}",
                            item.status,
                            item.limit,
                            "mm",
                            item.demand,
                            row_id=row_id,
                        )
                    )
                else:
                    checks.append(
                        CheckSummary(
                            f"{row_id}.{name}",
                            item.status,
                            item.utilization,
                            "ratio",
                            row_id=row_id,
                            reason=item.reason,
                        )
                    )
    checks.extend(
        CheckSummary(f"rows.{missing}", "HOLD")
        for missing in c.missing_required_row_ids
    )
    return checks


def _flat_slab_checks(c: RegularInteriorFlatSlabDesignResult) -> list[CheckSummary]:
    checks: list[CheckSummary] = []
    for direction, group in (("X", c.reinforcement.x), ("Y", c.reinforcement.y)):
        checks.append(
            CheckSummary(
                f"{direction.lower()}.support_top_extension",
                _outcome(group.support_top_extension_passed),
                group.provided_support_top_extension_from_face_mm,
                "mm",
                group.required_support_top_extension_from_face_mm,
                face="top",
                direction=direction,
            )
        )
        service = (
            c.reinforcement.x_serviceability
            if direction == "X"
            else c.reinforcement.y_serviceability
        )
        checks.append(
            CheckSummary(
                f"{direction.lower()}.span_depth",
                _outcome(service.is_satisfied),
                service.actual_span_depth_ratio,
                "ratio",
                service.reviewed_modified_span_depth_limit,
                direction=direction,
            )
        )
        for zone in group.regions:
            checks.extend(
                _clearance_failures(zone.region_id, zone.provided_check.clearances)
            )
            strip = zone.provided_check.supplied_flexure
            # The region owns the decision when opposite steel is unverified.
            held = zone.opposite_basis in (
                "bottom_evidence_held",
                "top_extent_held",
            )
            if strip is None:
                checks.append(
                    CheckSummary(
                        zone.region_id,
                        zone.status,
                        zone.signed_moment_knm,
                        "kN·m",
                        direction=direction,
                        effective_depth_mm=zone.effective_depth_mm,
                        width_mm=zone.strip_width_mm,
                        reason=zone.opposite_basis,
                    )
                )
                continue
            demand, strain = _strip(
                zone.region_id,
                strip,
                direction=direction,
                width_mm=zone.strip_width_mm,
            )
            checks.append(
                replace(demand, status=zone.status, reason=zone.opposite_basis)
            )
            if not held:
                checks.append(strain)
            elif zone.status == "FAIL":
                checks.append(
                    CheckSummary(
                        zone.region_id + ".opposite",
                        "HOLD",
                        reason=zone.opposite_basis,
                    )
                )
    checks.append(
        CheckSummary(
            "punching",
            _outcome(c.punching.is_adequate_without_punching_reinforcement),
            c.punching.nominal_punching_stress_n_per_mm2,
            "N/mm²",
            c.punching.no_reinforcement_capacity_n_per_mm2,
            effective_depth_mm=c.reinforcement.punching_effective_depth_mm,
        )
    )
    checks.append(
        CheckSummary("span_depth", _outcome(c.reinforcement.is_span_depth_satisfied))
    )
    return checks


def _combined_checks(c: SymmetricCombinedFootingDesignResult) -> list[CheckSummary]:
    checks: list[CheckSummary] = []
    strength = c.strength
    for section, face, direction, unit in (
        (strength.top_longitudinal_flexure, "top", "longitudinal", "kN·m"),
        (strength.bottom_longitudinal_flexure, "bottom", "longitudinal", "kN·m"),
        (strength.transverse_flexure, "bottom", "transverse", "kN·m/m"),
    ):
        layer = section.supplied_flexure
        check = CheckSummary(
            section.region,
            _outcome(section.is_safe),
            section.signed_moment_kn_m,
            unit,
            layer.resistance_kn_m if layer else None,
            face,
            direction,
            section.effective_depth_mm,
            section.design_width_mm,
        )
        checks.append(check)
        if layer:
            checks.append(
                replace(
                    check,
                    check=section.region + ".strain",
                    status=_outcome(layer.strain_passed),
                    value=layer.tension_strain,
                    limit=layer.minimum_tension_strain,
                    unit="strain",
                )
            )
        checks.append(
            replace(
                check,
                check=section.region + ".anchorage",
                status=_outcome(section.anchorage_is_safe),
                unit="mm",
                value=section.available_straight_anchorage_each_end_mm,
                limit=section.required_tension_development_length_mm,
            )
        )
    actions = strength.actions
    checks.append(
        CheckSummary(
            "service_bearing",
            _outcome(actions.gross_service_bearing_within_allowable),
            actions.gross_service_pressure_kn_per_m2,
            "kN/m²",
            actions.input.actions.allowable_gross_bearing_pressure_kn_per_m2,
        )
    )
    for cut in (
        *strength.longitudinal_one_way_shear,
        strength.transverse_one_way_shear,
    ):
        transverse = cut is strength.transverse_one_way_shear
        checks.append(
            CheckSummary(
                "one_way_shear." + cut.section,
                _outcome(cut.is_safe_without_shear_reinforcement),
                cut.nominal_shear_stress_nmm2,
                "N/mm²",
                cut.concrete_design_shear_strength_nmm2,
                direction="transverse" if transverse else "longitudinal",
                effective_depth_mm=cut.effective_depth_mm,
                width_mm=cut.design_width_mm,
                shear_kn=cut.factored_shear_demand_kn,
                shear_utilization=cut.utilization,
                reason="Shear on a one-metre strip." if transverse else None,
            )
        )
    for perimeter in strength.punching:
        checks.append(
            CheckSummary(
                "punching." + perimeter.column,
                _outcome(perimeter.is_safe_without_punching_reinforcement),
                perimeter.nominal_punching_stress_nmm2,
                "N/mm²",
                perimeter.concrete_capacity_nmm2,
                effective_depth_mm=perimeter.effective_depth_mm,
                shear_kn=perimeter.factored_punching_shear_kn,
                shear_utilization=perimeter.utilization,
            )
        )
    bound = actions.geometry.maximum_supporting_area_each_mm2
    for transfer in strength.load_transfer:
        checks.append(
            CheckSummary(
                transfer.column + ".supporting_area",
                _outcome(transfer.effective_supporting_area_mm2 <= bound),
                transfer.effective_supporting_area_mm2,
                "mm²",
                bound,
            )
        )
        checks.append(
            CheckSummary(
                transfer.column + ".dowel.area",
                _outcome(transfer.reinforcement_area_is_safe),
                transfer.provided_transfer_steel_area_mm2,
                "mm²",
                transfer.required_transfer_steel_area_mm2,
            )
        )
        checks.append(
            CheckSummary(
                transfer.column + ".dowel.footing",
                _outcome(transfer.footing_development_is_safe),
                transfer.available_development_into_footing_mm,
                "mm",
                transfer.required_development_into_footing_mm,
            )
        )
        checks.append(
            CheckSummary(
                transfer.column + ".dowel.column",
                _outcome(transfer.column_development_is_safe),
                transfer.available_development_into_column_mm,
                "mm",
                transfer.required_development_into_column_mm,
            )
        )
    pending = strength.pending_checks
    checks.extend(
        CheckSummary(name, "HOLD", reason=reason) for name, reason in pending.items()
    )
    if c.status == "FAIL":
        checks.extend(
            CheckSummary(reason, "FAIL")
            for reason in strength.reasons
            if reason not in pending.values()
        )
    return checks


def _pad_checks(c: footing_api.ConcentricIsolatedFootingResult) -> list[CheckSummary]:
    checks: list[CheckSummary] = []
    checks.extend(CheckSummary(item, "FAIL") for item in c.failed_checks)
    checks.extend(CheckSummary(item, "HOLD") for item in c.hold_reasons)
    checks.append(
        CheckSummary(
            "soil_pressure",
            _outcome(c.bearing.is_safe),
            c.bearing.q_max_kPa,
            "kPa",
            c.bearing.q_safe_kPa,
            combination_id=c.provenance.service_load_combination_id,
        )
    )
    transfer = c.load_transfer
    checks.append(
        CheckSummary(
            "transfer.area",
            _outcome(transfer.reinforcement_area_is_safe),
            transfer.provided_transfer_steel_area_mm2,
            "mm²",
            transfer.required_transfer_steel_area_mm2,
        )
    )
    bound = transfer.limits.get("maximum_contained_A1_mm2")
    if isinstance(bound, (float, int)):
        checks.append(
            CheckSummary(
                "transfer.supporting_area",
                _outcome(transfer.effective_supporting_area_A1_mm2 <= bound),
                transfer.effective_supporting_area_A1_mm2,
                "mm²",
                bound,
            )
        )
    if c.punching:
        checks.append(
            CheckSummary(
                "punching",
                _outcome(c.punching.is_safe),
                c.punching.tau_v_nmm2,
                "N/mm²",
                c.punching.tau_c_nmm2,
                effective_depth_mm=c.punching.d_mm,
                shear_kn=c.punching.Vu_punch_kN,
                shear_utilization=c.punching.utilization_ratio,
                combination_id=c.provenance.factored_load_combination_id,
            )
        )
    elif "depth_selection" in c.failed_checks:
        for trial in c.depth_candidates:
            checks.append(
                CheckSummary(
                    "depth_trial",
                    trial.status,
                    trial.overall_thickness_mm,
                    "mm",
                    effective_depth_mm=trial.effective_depth_L_mm,
                    reason=", ".join(trial.reasons),
                    shear_utilization=trial.punching_shear_utilization,
                )
            )
    if c.detailing:
        cage = c.detailing.cage
        if cage:
            checks.append(
                CheckSummary(
                    "bottom.cage",
                    cage.nominal_status,
                    cage.end_gap_lower_mm,
                    "mm",
                    0.0,
                    reason=", ".join(cage.end_parts) or None,
                )
            )
            checks.append(
                CheckSummary(
                    "bottom.placement",
                    cage.placement_status,
                    cage.adverse_end_lower_mm,
                    "mm",
                    0.0,
                    reason=", ".join(cage.reasons) or None,
                )
            )
        for mat in (c.detailing.lower, c.detailing.upper):
            if mat:
                layer = mat.supplied_flexure
                check = CheckSummary(
                    "bottom." + mat.direction,
                    _outcome(layer.strain_passed and layer.moment_passed is True),
                    mat.Mu_kNm,
                    "kN·m",
                    layer.resistance_kn_m,
                    "bottom",
                    mat.direction,
                    mat.physical_effective_depth_mm,
                    c.bearing.B_mm if mat.direction == "L" else c.bearing.L_mm,
                )
                checks.append(check)
                cut = mat.physical_one_way_shear
                checks.append(
                    CheckSummary(
                        "one_way_shear." + mat.direction,
                        _outcome(cut.is_safe),
                        cut.tau_v_nmm2,
                        "N/mm²",
                        cut.tau_c_nmm2,
                        "bottom",
                        mat.direction,
                        cut.d_mm,
                        check.width_mm,
                        shear_kn=cut.Vu_kN,
                        shear_utilization=cut.utilization_ratio,
                        combination_id=c.provenance.factored_load_combination_id,
                    )
                )
                checks.append(
                    replace(
                        check,
                        check=check.check + ".strain",
                        status=_outcome(layer.strain_passed),
                        unit="strain",
                        value=layer.tension_strain,
                        limit=layer.minimum_tension_strain,
                    )
                )
                checks.append(
                    replace(
                        check,
                        check=check.check + ".anchorage",
                        status=_outcome(mat.end_anchorage.anchorage_is_adequate),
                        unit="mm",
                        value=mat.end_anchorage.total_available_development_length_mm,
                        limit=mat.development_length_unrounded_mm,
                    )
                )
    path = c.dowel_path_check
    if path:
        checks.append(
            CheckSummary(
                "dowel_path",
                path.status,
                reason=", ".join((*path.failures, *path.holds)) or None,
            )
        )
        if path.stress_basis is not None:
            checks.append(
                CheckSummary(
                    "dowel_path.column_transfer",
                    _outcome("COLUMN_TRANSFER_CAPACITY" not in path.failures),
                    transfer.excess_force_kN,
                    "kN",
                    float(transfer.limits["paired_column_capacity_kN"]),
                    combination_id=c.provenance.factored_load_combination_id,
                )
            )
        for name, usable, required in (
            (
                "footing",
                path.usable_footing_mm,
                c.load_transfer.required_dowel_development_length_into_footing_mm,
            ),
            ("column", path.usable_column_mm, path.required_lap_mm),
            (
                "column_development",
                path.usable_column_mm,
                transfer.required_dowel_development_length_into_supported_member_mm,
            ),
            ("mat_clearance", path.mat_clearance_mm, path.required_mat_clearance_mm),
        ):
            if usable is not None and required is not None:
                checks.append(
                    CheckSummary(
                        "dowel_path." + name,
                        _outcome(usable >= required),
                        usable,
                        "mm",
                        required,
                    )
                )
    return checks


def _strap_checks(
    c: PropertyLineStrapFootingDesignResult, governing: dict[str, str]
) -> list[CheckSummary]:
    s = c.strength
    f, p = s.flexure, s.placement
    governing.update(
        flexure=f.controlling_face.value,
        peak_moment=f.governing_tension_face.value,
        shear=s.shear.tension_face.value,
    )
    checks = [
        CheckSummary(
            "bearing",
            _outcome(s.actions.gross_service_bearing_within_allowable),
            max(
                s.actions.service.exterior_gross_pressure_kn_per_m2,
                s.actions.service.interior_gross_pressure_kn_per_m2,
            ),
            "kN/m²",
            s.actions.allowable_gross_bearing_pressure_kn_per_m2,
        ),
        CheckSummary(
            "placement",
            _outcome(s.side_face.row_fit_is_possible),
            reason=(
                "Supplied row centres"
                if p.rows_supplied
                else "Declared common depth only. Actual placement remains unverified."
            ),
        ),
        CheckSummary(
            "cover",
            _outcome(f.nominal_cover_is_safe),
            f.nominal_cover_mm,
            "mm",
            f.required_nominal_cover_mm,
        ),
        CheckSummary(
            "side_face.area",
            _outcome(s.side_face.area_is_safe),
            s.side_face.provided_area_each_face_mm2,
            "mm²",
            s.side_face.required_area_each_face_mm2,
        ),
        CheckSummary("side_face.spacing", _outcome(s.side_face.spacing_is_safe)),
    ]
    for face in ("top", "bottom"):
        layer = getattr(f, face + "_supplied_flexure")
        depth = getattr(p, face + "_effective_depth_mm")
        base = CheckSummary(
            face + ".depth",
            _outcome(getattr(f, face + "_effective_depth_is_possible")),
            depth,
            "mm",
            getattr(f, face + "_maximum_effective_depth_mm"),
            face,
            effective_depth_mm=depth,
            width_mm=s.input.analysis.geometry.strap_width_mm,
        )
        checks.extend(
            [
                base,
                replace(
                    base,
                    check=face + ".moment",
                    status=(
                        "HOLD"
                        if layer.moment_passed is None
                        else _outcome(layer.moment_passed)
                    ),
                    value=getattr(f, face + "_moment_signed_kn_m"),
                    unit="kN·m",
                    limit=layer.resistance_kn_m,
                    flexure_utilization=getattr(f, face + "_moment_utilization"),
                ),
                replace(
                    base,
                    check=face + ".strain",
                    status=_outcome(layer.strain_passed),
                    value=layer.tension_strain,
                    unit="strain",
                    limit=layer.minimum_tension_strain,
                ),
                replace(
                    base,
                    check=face + ".area",
                    status=_outcome(getattr(f, face + "_area_is_safe")),
                    value=getattr(f, face + "_steel_provided_mm2"),
                    unit="mm²",
                    limit=getattr(f, face + "_steel_required_mm2"),
                ),
                replace(
                    base,
                    check=face + ".spacing",
                    status=_outcome(getattr(f, face + "_clear_spacing_is_safe")),
                    value=getattr(f, face + "_clear_spacing_mm"),
                    limit=getattr(f, "minimum_" + face + "_clear_spacing_mm"),
                ),
            ]
        )
        for pad in ("exterior", "interior"):
            key = face + "_anchorage_" + pad
            checks.append(
                replace(
                    base,
                    check=f"{face}.anchorage.{pad}",
                    status=_outcome(getattr(f, key + "_is_safe")),
                    value=getattr(f, key + "_available_mm"),
                    limit=getattr(f, face + "_development_length_required_mm"),
                    reason=f"Maximum straight run {getattr(f,pad+'_anchorage_maximum_mm'):g} mm",
                )
            )
    for region in s.shear_checks:
        checks.append(
            CheckSummary(
                region.tension_face.value + ".shear",
                _outcome(region.is_safe),
                region.shear_signed_kn,
                "kN",
                face=region.tension_face.value,
                effective_depth_mm=region.effective_depth_mm,
                shear_kn=region.shear_signed_kn,
                row_id=f"x={region.shear_x_mm:g} mm",
            )
        )
    return checks


def _wall_checks(c: BracedWallDesignResult) -> list[CheckSummary]:
    axial, steel = c.axial, c.reinforcement
    bars = steel.input
    checks = [
        CheckSummary(
            "axial",
            axial.status,
            axial.axial_demand_kn_per_m,
            "kN/m",
            axial.axial_capacity_kn_per_m,
        ),
        CheckSummary(
            "effective_height",
            "CALCULATED",
            axial.geometry.effective_height_mm,
            "mm",
            reason=bars.geometry.rotation_restraint.value,
        ),
        CheckSummary(
            "eccentricity",
            "CALCULATED",
            axial.design_eccentricity_mm,
            "mm",
            axial.minimum_eccentricity_mm,
        ),
        CheckSummary(
            "slenderness_eccentricity",
            "CALCULATED",
            axial.additional_eccentricity_mm,
            "mm",
        ),
        CheckSummary(
            "grid.thickness",
            steel.thickness_status,
            bars.geometry.wall_thickness_mm,
            "mm",
            steel.minimum_grid_thickness_mm,
        ),
    ]
    for name, row in (("vertical", steel.vertical), ("horizontal", steel.horizontal)):
        checks.extend(
            (
                CheckSummary(
                    f"{name}.area",
                    row.area_status,
                    row.provided_area_mm2_per_m,
                    "mm²/m",
                    row.required_area_mm2_per_m,
                    direction=name,
                ),
                CheckSummary(
                    f"{name}.pitch",
                    row.spacing_status,
                    row.provided_spacing_mm,
                    "mm",
                    row.maximum_spacing_mm,
                    direction=name,
                ),
                CheckSummary(
                    f"{name}.clear",
                    row.clear_spacing_status,
                    row.clear_spacing_mm,
                    "mm",
                    row.minimum_clear_spacing_mm,
                    direction=name,
                ),
            )
        )
    if steel.cover_status is not None and steel.aggregate_status is not None:
        checks.extend(
            (
                CheckSummary(
                    "grid.cover",
                    steel.cover_status,
                    bars.nominal_cover_mm,
                    "mm",
                    steel.minimum_nominal_cover_mm,
                ),
                CheckSummary(
                    "grid.aggregate",
                    steel.aggregate_status,
                    bars.maximum_aggregate_size_mm,
                    "mm",
                    steel.maximum_allowed_aggregate_size_mm,
                ),
            )
        )
    if steel.transverse_enclosure_required:
        checks.append(
            CheckSummary(
                "vertical.enclosure",
                "FAIL",
                steel.vertical.provided_ratio,
                "ratio",
                reason="The enclosure exemption was not established. This route cannot design ties.",
            )
        )
    return checks


def _deep_beam_checks(c: SimplySupportedDeepBeamDesignResult) -> list[CheckSummary]:
    r = c.reinforcement
    t, p, a = r.positive_tie, r.placement, r.anchorage
    checks = [
        CheckSummary(
            "positive_tie",
            t.status,
            t.provided_area_mm2,
            "mm²",
            t.required_area_mm2,
            effective_depth_mm=t.effective_depth_mm,
        ),
        CheckSummary(
            "tie_force", t.force_status, t.required_force_kn, "kN", t.provided_force_kn
        ),
        CheckSummary(
            "minimum_tie",
            _outcome(t.provided_area_mm2 >= t.minimum_area_mm2),
            t.provided_area_mm2,
            "mm²",
            t.minimum_area_mm2,
        ),
        CheckSummary(
            "maximum_tie",
            _outcome(t.provided_area_mm2 <= t.maximum_area_mm2),
            t.provided_area_mm2,
            "mm²",
            t.maximum_area_mm2,
        ),
        CheckSummary("continuity", r.continuity_status),
        CheckSummary(
            "tie_zone",
            p.zone_status,
            p.furthest_bar_edge_mm,
            "mm",
            p.permitted_zone_depth_mm,
        ),
        CheckSummary(
            "tie_packing",
            p.packing_status,
            r.input.main_bar_count,
            "bars",
            p.maximum_aligned_bar_count,
        ),
    ]
    if r.input.tie_layout is None:
        checks.append(
            CheckSummary(
                "tie_layout",
                "HOLD",
                reason="Supply bar centres, cover, aggregate, bearing widths and end distances.",
            )
        )
    else:
        for name, status in (
            ("tie_cover", p.cover_status),
            ("side_space", p.side_space_status),
            ("tie_alignment", p.aligned_status),
            ("aggregate", p.aggregate_status),
        ):
            checks.append(CheckSummary(name, status or "HOLD"))
        checks.extend(
            (
                CheckSummary(
                    "horizontal_gap",
                    p.horizontal_gap_status or "HOLD",
                    p.horizontal_clear_gap_mm,
                    "mm",
                    p.minimum_horizontal_gap_mm,
                ),
                CheckSummary(
                    "vertical_gap",
                    p.vertical_gap_status or "HOLD",
                    p.vertical_clear_gap_mm,
                    "mm",
                    p.minimum_vertical_gap_mm,
                ),
            )
        )
    for end, length, available in (
        ("left", a.left_embedment_mm, a.left_available_mm),
        ("right", a.right_embedment_mm, a.right_available_mm),
    ):
        checks.append(
            CheckSummary(
                end + "_development",
                _outcome(length >= a.required_embedment_mm),
                length,
                "mm",
                a.required_embedment_mm,
            )
        )
        if available is not None:
            checks.append(
                CheckSummary(
                    end + "_end_fit",
                    _outcome(length <= available),
                    length,
                    "mm",
                    available,
                )
            )
    for direction, side in (
        ("vertical", r.vertical_side_face),
        ("horizontal", r.horizontal_side_face),
    ):
        checks.extend(
            (
                CheckSummary(
                    direction + "_side_area",
                    side.area_status,
                    side.provided_area_mm2_per_m,
                    "mm²/m",
                    side.required_area_mm2_per_m,
                ),
                CheckSummary(
                    direction + "_side_pitch",
                    side.spacing_status,
                    side.provided_spacing_mm,
                    "mm",
                    side.maximum_spacing_mm,
                ),
                CheckSummary(
                    direction + "_side_gap",
                    side.gap_status,
                    side.clear_gap_mm,
                    "mm",
                    side.minimum_clear_gap_mm,
                ),
            )
        )
    return checks


def _family_checks(c: object, governing: dict[str, str]) -> list[CheckSummary]:
    checks: list[CheckSummary] = []
    if isinstance(
        c,
        (
            CompleteOneWaySlabDesignResult,
            ContinuousOneWaySlabDesignResult,
            TwoWaySlabPanelWorkflowResult,
            SlabCapacityFailureResult,
        ),
    ):
        return _slab_checks(c)
    if isinstance(c, TorsionResult):
        checks.append(
            CheckSummary(
                "torsion",
                _outcome(c.is_safe),
                c.Mu_knm,
                "kN·m",
                shear_kn=c.Vu_kn,
                torsion_knm=c.Tu_knm,
            )
        )
    elif isinstance(c, SlabActionSetResultV1):
        return _action_checks(c, governing)
    elif isinstance(c, RegularInteriorFlatSlabDesignResult):
        return _flat_slab_checks(c)
    elif isinstance(c, SymmetricCombinedFootingDesignResult):
        return _combined_checks(c)
    elif isinstance(c, footing_api.ConcentricIsolatedFootingResult):
        return _pad_checks(c)
    elif isinstance(c, PropertyLineStrapFootingDesignResult):
        return _strap_checks(c, governing)
    elif isinstance(c, StraightFlightStaircaseResult):
        design = c.design
        checks.extend(CheckSummary(item, "HOLD") for item in design.review_reasons)
        for segment in (design, design.lower_landing, design.upper_landing):
            if segment is None:
                continue
            checks.append(
                CheckSummary(
                    segment.segment,
                    segment.section_status,
                    segment.factored_moment_knm_per_m,
                    "kN·m/m",
                    segment.provided_capacity_knm_per_m,
                    effective_depth_mm=segment.effective_depth_mm,
                )
            )
            # Keep individual failures visible, including both sides of a junction.
            checks.extend(
                CheckSummary(
                    f"{segment.segment}.{item.check_id}",
                    _outcome(item.passed),
                    item.actual,
                    item.unit,
                    item.limit,
                    reason=item.comparison,
                )
                for item in segment.section_checks
            )
        checks.append(
            CheckSummary(
                "span_depth",
                (
                    "PASS"
                    if design.serviceability_status == "basic_ratio_satisfied"
                    else "HOLD"
                ),
                design.actual_span_to_depth_ratio,
                "ratio",
                design.basic_span_to_depth_limit,
                reason="Basic screen over the complete span using the shallowest known section.",
            )
        )
    elif isinstance(c, BracedWallDesignResult):
        return _wall_checks(c)
    elif isinstance(c, SimplySupportedDeepBeamDesignResult):
        return _deep_beam_checks(c)
    elif isinstance(c, dict) and "governing_check" in c:
        if c["governing_check"]:
            governing["column"] = c["governing_check"]
        biaxial = c.get("checks", {}).get("biaxial")
        if biaxial is not None and hasattr(biaxial, "interaction_ratio"):
            checks.append(
                CheckSummary(
                    "biaxial",
                    _outcome(biaxial.is_safe),
                    biaxial.interaction_ratio,
                    "ratio",
                    1.0,
                )
            )
    return checks


def _instantaneous_checks(calculation: dict[str, Any]) -> list[CheckSummary]:
    data = calculation["instantaneous"]
    if data is None:
        return []
    displacement, limit = data["deflection_mm"], data["deflection_limit_mm"]
    checks = [
        CheckSummary(
            "instantaneous.deflection",
            _outcome(displacement <= limit),
            displacement,
            "mm",
            limit,
        )
    ]
    for section in data["sections"]:
        crack = section["crack"]
        if crack is None:
            continue
        outputs = crack["outputs"]
        decision = crack["engineering"]
        checks.append(
            CheckSummary(
                f"crack_width.{section['station_id']}",
                decision.upper() if decision in ("pass", "fail") else "HOLD",
                outputs.get("calculated_crack_width_mm"),
                "mm",
                data["crack_width_limit_mm"],
                face=section["tension_face"],
                effective_depth_mm=outputs.get("effective_depth_mm"),
            )
        )
    return checks


def _station_checks(
    result: beam_continuous._BeamStationCheckResult[Any],
) -> list[CheckSummary]:
    checks = []
    for row in result.rows:
        if row.kind != "ULS" or row.diagnostic_only:
            continue
        action = row.action
        section = (
            result.flexural_sections.get(row.tension_face) if row.tension_face else None
        )
        outputs = section.outputs if section else {}
        # Status belongs to the entire concurrent section row, including shear.
        checks.append(
            CheckSummary(
                f"actions.{action.row_id}",
                row.section_status or "NOT_EVALUATED",
                action.mu_knm,
                "kN·m",
                outputs.get("capacity_knm"),
                row.tension_face.value if row.tension_face else None,
                effective_depth_mm=outputs.get("effective_depth_mm"),
                row_id=action.row_id,
                combination_id=action.combination_id,
                shear_kn=action.vu_kn,
                torsion_knm=action.supplied_torsion_knm,
                reason=" ".join(issue.message for issue in row.flexure_issues) or None,
                shear_utilization=row.shear_utilization,
                flexure_utilization=row.flexure_utilization,
            )
        )
    return checks


def _beam_design(
    result: BeamDesignResultV1, governing: dict[str, str]
) -> list[CheckSummary]:
    calc = result.calculation
    checks = [CheckSummary(check, "FAIL") for check in calc.failed_checks]
    for name, ratio in calc.utilizations.items():
        if ratio is not None and ratio == calc.governing_utilization:
            governing[name] = calc.case_id
    checks.append(
        CheckSummary(
            "required_steel",
            "CALCULATED" if calc.flexure.is_safe else "FAIL",
            calc.flexure.area_mm2,
            "mm²",
        )
    )
    return checks


def _local(
    result: (
        FlexureResult | SlabStripCheck | footing_api.ConcentricIsolatedFootingResult
    ),
    current_request: object | None,
) -> DesignSummary:
    if isinstance(result, footing_api.ConcentricIsolatedFootingResult):
        checks = _pad_checks(result)
        if (
            result.provenance.library_content_identity != get_library_content_identity()
            or (
                current_request is not None
                and (
                    not isinstance(
                        current_request, footing_api.ConcentricIsolatedFootingInput
                    )
                    or footing_api._provenance(current_request, result.load_transfer)
                    != result.provenance
                )
            )
        ):
            checks.append(
                CheckSummary(
                    "input", "STALE", reason="Recalculate the changed footing request."
                )
            )
            return DesignSummary(
                "isolated_footing.concentric",
                result.case_id,
                "STALE",
                result.status,
                tuple(checks),
                limitations=result.exclusions,
            )
        return DesignSummary(
            "isolated_footing.concentric",
            result.case_id,
            result.status,
            result.status,
            tuple(checks),
            limitations=result.exclusions,
        )
    if current_request is not None:
        raise TypeError(
            "This local calculation has no bound request. Recalculate with the current inputs."
        )
    if isinstance(result, SlabStripCheck):
        status = _outcome(result.is_adequate)
        return DesignSummary(
            "slab.strip.flexure", None, status, status, tuple(_strip("strip", result))
        )
    status = "CALCULATED" if result.is_safe else "FAIL"
    checks = [CheckSummary("required_steel", status, result.area_mm2, "mm²")]
    if not result.is_safe:
        checks.extend(
            CheckSummary(error.code, "FAIL", reason=error.message)
            for error in result.errors
        )
    return DesignSummary(
        "beam.flexure.sizing",
        None,
        status,
        "NOT_EVALUATED" if result.is_safe else "FAIL",
        tuple(checks),
    )


def summarize(
    result: object, *, current_request: object | None = None
) -> DesignSummary:
    """Read a live native result without re-running calculations or selecting bars."""
    if isinstance(
        result,
        (FlexureResult, SlabStripCheck, footing_api.ConcentricIsolatedFootingResult),
    ):
        return _local(result, current_request)

    request: Any
    governing: dict[str, str] = {}
    limits: tuple[str, ...] = ()
    if isinstance(
        result,
        (
            CanonicalFamilyResultV1,
            BeamDesignResultV1,
            BeamDesignAndDetailResultV1,
            BeamDetailingResultV1,
        ),
    ):
        request = result.request
        envelope = result.envelope
        limits = getattr(result, "limitations", ())
        if isinstance(result, CanonicalFamilyResultV1):
            matched = result._matches_source(current_request)
            checks = (
                _instantaneous_checks(result.calculation)
                if matched and result.workflow_id == _INSTANTANEOUS
                else _family_checks(result.calculation, governing)
            )
        elif isinstance(result, BeamDesignResultV1):
            matched = result._matches_source()
            checks = _beam_design(result, governing)
        else:
            detail = (
                result.detailing
                if isinstance(result, BeamDesignAndDetailResultV1)
                else result
            )
            envelope = result._current_envelope()
            matched = envelope.freshness_status is FreshnessStatus.CURRENT
            checks = (
                _beam_design(result.design, governing)
                if isinstance(result, BeamDesignAndDetailResultV1)
                else []
            )
            checks.append(
                CheckSummary(
                    "detailing",
                    detail._current_envelope().overall_status.value,
                )
            )
        if (
            not isinstance(result, CanonicalFamilyResultV1)
            and current_request is not None
        ):
            matched = (
                matched
                and isinstance(current_request, type(result.request))
                and _matches_request(current_request, envelope.result_identity)
            )
    elif isinstance(result, beam_continuous._BeamStationCheckResult):
        request = result.request
        envelope = result.result_envelope
        expected = beam_continuous._input_hash(request)
        matched = (
            envelope.result_identity is not None
            and envelope.result_identity.input_hash == expected
            and result._matches_source()
        )
        if isinstance(current_request, type(request)):
            matched = matched and expected == beam_continuous._input_hash(
                current_request
            )
            current_request = None
        governing.update(result.governing_rows)
        checks = _station_checks(result)
        limits = (
            "Supplied ULS only. Serviceability " + result.serviceability_status + ".",
        )
        if any(row.action.supplied_torsion_knm is None for row in result.rows):
            limits += (
                "Omitted torsion uses the v1 zero assumption for bending and shear only.",
            )
    elif isinstance(result, BeamSuppliedCheckResultV2):
        request = result.request
        envelope = result.result_envelope
        matched = (
            envelope.result_identity is not None
            and envelope.result_identity.input_hash == _input_hash(request)
            and envelope.result_identity.calculation_identity
            == _SUPPLIED_CALCULATION_ID
            and result._matches_source()
        )
        limits = result.limitations
        checks = [
            CheckSummary("longitudinal", result.longitudinal.status),
            CheckSummary(
                "shear",
                result.shear.status,
                request.actions.vu_kn,
                "kN",
                result.shear.total_capacity_kn,
                effective_depth_mm=result.effective_depth_resolution["d_mm"],
            ),
        ]
        physical = result.longitudinal.checks.get("physical_flexure")
        if isinstance(physical, dict):
            checks.append(
                CheckSummary(
                    "physical_flexure",
                    physical["status"],
                    physical.get("signed_moment_knm"),
                    "kN·m",
                    physical.get("capacity_knm"),
                    physical.get("tension_face"),
                    effective_depth_mm=physical.get("effective_depth_mm"),
                    flexure_utilization=physical.get("utilization"),
                    reason=" ".join(
                        issue.message
                        for issue in envelope.issues
                        if issue.code.startswith("FLEXURE.")
                    )
                    or None,
                )
            )
    else:
        raise TypeError(
            "Expected a live design result. Load the saved request and rerun the original check."
        )

    identity = envelope.result_identity
    if (
        not matched
        or identity is None
        or not identity.is_current_build
        or (current_request is not None and current_request != request)
    ):
        envelope = replace(envelope, freshness_status=FreshnessStatus.STALE)
    if envelope.freshness_status is FreshnessStatus.STALE:
        checks.append(
            CheckSummary(
                "input", "STALE", reason="Recheck the current request before comparing."
            )
        )
    if envelope.review_status is ReviewStatus.REVIEWED_REJECTED:
        checks.append(CheckSummary("review", "HOLD", reason="Review rejected."))
    for issue in envelope.issues:
        if issue.code in {
            "BEAM_ACTION_MISSING",
            "BEAM_MEMBER_COVERAGE_MISSING",
            "BEAM_STATION_SIDE_MISSING",
            "BEAM_SUPPORT_WIDTH_BASIS_NOT_SUPPLIED",
            "SLAB_REVIEWED_SERVICE_HELD",
        } or issue.code.endswith("_HELD"):
            if not any(c.check == issue.path and c.status == "HOLD" for c in checks):
                checks.append(CheckSummary(issue.path, "HOLD", reason=issue.message))
        elif issue.code == "BEAM_ANCHORAGE_FAIL":
            checks.append(CheckSummary(issue.path, "FAIL", reason=issue.message))
    if envelope.engineering_status == "FAIL" and not any(
        c.status == "FAIL" for c in checks
    ):
        checks.append(
            CheckSummary(
                "engineering",
                "FAIL",
                reason=envelope.issues[0].message if envelope.issues else None,
            )
        )
    if envelope.overall_status not in ("PASS", "FAIL") and not any(
        c.status not in ("PASS", "FAIL", "CALCULATED") for c in checks
    ):
        checks.append(
            CheckSummary(
                "result",
                envelope.overall_status.value,
                reason=envelope.issues[0].message if envelope.issues else None,
            )
        )
    subject = getattr(request, "identity", None)
    case_id = getattr(subject, "case_id", None) or getattr(request, "member_id", None)
    scope = (identity.calculation_identity if identity else None) or type(
        result
    ).__name__
    if isinstance(result, BeamDetailingResultV1):
        scope = result.schema_version
    if isinstance(result, BeamDesignAndDetailResultV1):
        scope = result.schema_version
    return DesignSummary(
        scope,
        case_id,
        envelope.overall_status.value,
        envelope.engineering_status.value,
        tuple(checks),
        governing,
        limits,
        issues=envelope.issues,
    )
