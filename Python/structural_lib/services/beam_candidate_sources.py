"""Qualify maintained supplemental results against one exact beam candidate."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Literal

from structural_lib.beam.detailing import (
    IS456_CODE_DATA_REVISION as DETAILING_REVISION,
)
from structural_lib.beam.detailing import LAP_CURTAILMENT_CHECK_OPERATION
from structural_lib.beam.semantics import (
    ApplicabilityState,
    CompletenessState,
    EngineeringState,
    ExecutionState,
    FreshnessState,
    OperationResult,
    completed_result,
    semantic_hash,
)
from structural_lib.beam.serviceability import (
    CODE_DATA_REVISION as SERVICE_REVISION,
)
from structural_lib.beam.serviceability import (
    CRACK_WIDTH_CHECK_OPERATION,
    DEFLECTION_CHECK_OPERATION,
)
from structural_lib.beam.shear_torsion import CODE_DATA_REVISION as TORSION_REVISION
from structural_lib.beam.shear_torsion import TORSION_CHECK_OPERATION
from structural_lib.core.analysis_contracts import BeamActionRowV1
from structural_lib.services.beam_audit import canonical_beam_action_row_sha256_v1

if TYPE_CHECKING:
    from structural_lib.services.beam_candidate_evaluator import (
        BeamCandidateCheckEvidenceV2,
        BeamCandidateDefinitionDraftV2,
        BeamCandidateDefinitionV2,
        CandidateVerdict,
    )
    from structural_lib.services.beam_project_contracts import (
        BeamExistingPropertyV1,
        BeamMemberReinforcementScheduleV1,
        BeamTransverseZoneV1,
        ProjectBeamCriteriaV1,
    )

_SupplementalCheck = Literal["TORSION", "SERVICEABILITY", "LAP"]
# Explicit candidate qualification boundary. A new producer method must
# be reconciled here even when its code data and wire schema are unchanged.
_SOURCE_REVISIONS = {
    TORSION_CHECK_OPERATION: (TORSION_REVISION, "is456-torsion-check-wp02-v4"),
    DEFLECTION_CHECK_OPERATION: (SERVICE_REVISION, "is456-deflection-check-wp04-v1"),
    CRACK_WIDTH_CHECK_OPERATION: (
        SERVICE_REVISION,
        "is456-annex-f-crack-width-wp04-v1",
    ),
    LAP_CURTAILMENT_CHECK_OPERATION: (
        DETAILING_REVISION,
        "is456-lap-curtailment-evidence-check-wp05-v2",
    ),
}


def _zone_at(
    schedule: BeamMemberReinforcementScheduleV1, station_mm: float
) -> BeamTransverseZoneV1:
    if not 0 <= station_mm <= schedule.span_mm:
        raise ValueError("action-row station is outside the schedule span")
    for index, zone in enumerate(schedule.transverse_zones):
        if zone.start_mm <= station_mm < zone.end_mm or (
            index == len(schedule.transverse_zones) - 1 and station_mm == zone.end_mm
        ):
            return zone
    raise ValueError("action-row station is not covered by a transverse zone")


def beam_candidate_check_profile_id(
    candidate: BeamCandidateDefinitionDraftV2,
    /,
    *,
    check: _SupplementalCheck,
    scenario_id: str | None = None,
    service_action_rows: tuple[BeamActionRowV1, ...] = (),
) -> str:
    """Return the profile ID to supply when calculating a supplemental check.

    Bind torsion to the candidate's strength scenario. For serviceability
    supply the service scenario ID and its sealed analysis rows. For a
    full-span continuity check omit the scenario and service rows. The
    profile includes the physical candidate basis without the supplemental
    references, which are added after the original result has been produced.
    """

    basis = candidate.model_dump(
        mode="json",
        exclude={
            "schema_version",
            "candidate_sha256",
            "supplemental_checks",
            "source_references",
            "limitations",
        },
    )
    return semantic_hash(
        "beam_candidate_check_profile",
        {
            "candidate": basis,
            "check": check,
            "scenario_id": scenario_id,
            "service_rows": sorted(row.row_sha256 for row in service_action_rows),
        },
    )


def _verified_source(source: OperationResult) -> bool:
    if (
        _SOURCE_REVISIONS.get(source.operation_semantic_id)
        != (
            source.provenance.code_data_revision_id,
            source.provenance.method_revision_id,
        )
        or source.execution is not ExecutionState.COMPLETED
        or source.applicability is not ApplicabilityState.APPLICABLE
        or source.completeness is not CompletenessState.COMPLETE_FOR_SCOPE
        or source.freshness is not FreshnessState.CURRENT
        or source.engineering not in (EngineeringState.PASS, EngineeringState.FAIL)
    ):
        return False
    try:
        replay = completed_result(
            source.operation_semantic_id,
            source.effective_inputs,
            source.outputs,
            engineering=source.engineering,
            diagnostics=source.diagnostics,
            provenance=source.provenance,
        )
    except (TypeError, ValueError):
        return False
    return (
        replay.schema_version == source.schema_version
        and replay.normalized_input_id == source.normalized_input_id
        and replay.calculation_id == source.calculation_id
        and replay.result_id == source.result_id
    )


def _same_number(actual: object, expected: float) -> bool:
    return (
        isinstance(actual, (int, float))
        and not isinstance(actual, bool)
        and math.isclose(actual, expected, rel_tol=0, abs_tol=1e-8)
    )


def _positioned_layers_match(
    bars: list[dict[str, Any]],
    candidate: BeamCandidateDefinitionV2,
    property_value: BeamExistingPropertyV1,
    stirrup_diameter_mm: float,
    *,
    path_roles: bool = False,
) -> bool:
    if len({bar["bar_id"] for bar in bars}) != len(bars):
        return False
    if len(bars) != sum(
        layer.bar_count for layer in candidate.schedule.longitudinal_layers
    ):
        return False
    for layer in candidate.schedule.longitudinal_layers:
        face = layer.face.lower()
        key, label = ("role", f"{face}_longitudinal") if path_roles else ("face", face)
        placed = sorted(
            (bar for bar in bars if bar.get(key) == label),
            key=lambda bar: bar["x_from_left_mm"],
        )
        if len(placed) != layer.bar_count:
            return False
        edge = (
            candidate.clear_cover_mm + stirrup_diameter_mm + layer.bar_diameter_mm / 2
        )
        spacing = (property_value.width_t2_mm - 2 * edge) / (layer.bar_count - 1)
        y = edge if layer.face == "TOP" else property_value.depth_t3_mm - edge
        if not all(
            bar.get("layer") == layer.layer_index
            and _same_number(bar.get("diameter_mm"), layer.bar_diameter_mm)
            and _same_number(bar.get("x_from_left_mm"), edge + index * spacing)
            and _same_number(bar.get("y_from_top_mm"), y)
            for index, bar in enumerate(placed)
        ):
            return False
    return True


def _torsion_matches(
    source: OperationResult,
    profile: str,
    candidate: BeamCandidateDefinitionV2,
    property_value: BeamExistingPropertyV1,
    zone: BeamTransverseZoneV1,
) -> bool:
    if source.operation_semantic_id != TORSION_CHECK_OPERATION:
        return False
    values = {key: item["value"] for key, item in source.effective_inputs.items()}
    row = candidate.action_row
    action = values.get("action", {})
    capacity = values.get("flexural_capacity", {})
    link = values.get("link") or {}
    if (
        values.get("profile_id") != profile
        or candidate.strength_action_basis is None
        or action.get("action_basis") != candidate.strength_action_basis
        or action.get("row_id") != row.row_id
        or action.get("station_id") != row.station_id
        or action.get("source_identity") != row.row_sha256
        or row.p_kn != 0
        or not all(
            _same_number(action.get(key), expected)
            for key, expected in (
                ("v2_kn", row.v2_kn),
                ("v3_kn", row.v3_kn),
                ("torsion_knm", row.t_knm),
                ("m2_knm", row.m2_knm),
                ("m3_knm", row.m3_knm),
            )
        )
        or capacity.get("section_kind") != "rectangular"
        or capacity.get("tension_face") != candidate.primary_tension_face.lower()
        or not all(
            _same_number(capacity.get(key), expected)
            for key, expected in (
                ("web_width_mm", property_value.width_t2_mm),
                ("depth_mm", property_value.depth_t3_mm),
                ("concrete_strength_n_per_mm2", property_value.fck_nmm2),
                ("steel_yield_strength_n_per_mm2", property_value.fy_longitudinal_nmm2),
                ("axial_force_kn", row.p_kn),
            )
        )
        or link.get("closed") is not True
        or link.get("legs_v2") != zone.legs
        or link.get("legs_v3") != zone.legs
    ):
        return False
    inset = candidate.clear_cover_mm + zone.stirrup_diameter_mm / 2
    return all(
        _same_number(link.get(key), expected)
        for key, expected in (
            ("diameter_mm", zone.stirrup_diameter_mm),
            ("spacing_mm", zone.spacing_mm),
            ("steel_yield_strength_n_per_mm2", zone.grade_nmm2),
            ("centre_width_mm", property_value.width_t2_mm - 2 * inset),
            ("centre_depth_mm", property_value.depth_t3_mm - 2 * inset),
        )
    ) and _positioned_layers_match(
        capacity.get("bars", []), candidate, property_value, zone.stirrup_diameter_mm
    )


def _lap_matches(
    source: OperationResult,
    profile: str,
    candidate: BeamCandidateDefinitionV2,
    property_value: BeamExistingPropertyV1,
    zone: BeamTransverseZoneV1,
    effective_depth_mm: float,
    required_steel_mm2: float,
) -> bool:
    if source.operation_semantic_id != LAP_CURTAILMENT_CHECK_OPERATION:
        return False
    request = source.effective_inputs.get("request", {}).get("value", {})
    row = candidate.action_row
    if (
        request.get("profile_id") != profile
        or request.get("member_id") != candidate.member_identity.member_id
        or request.get("demand_revision_id") != row.row_sha256
        or request.get("reinforcement_revision_id")
        != candidate.schedule.schedule_sha256
        or request.get("bar_surface") != candidate.bar_type
        or request.get("splices") != []
        or request.get("curtailments") != []
        or any(
            item.stirrup_diameter_mm != zone.stirrup_diameter_mm
            for item in candidate.schedule.transverse_zones
        )
        or not all(
            _same_number(request.get(key), expected)
            for key, expected in (
                ("member_start_x_mm", 0),
                ("member_end_x_mm", candidate.schedule.span_mm),
                ("effective_depth_mm", effective_depth_mm),
                ("concrete_grade_n_per_mm2", property_value.fck_nmm2),
                ("steel_yield_strength_n_per_mm2", property_value.fy_longitudinal_nmm2),
            )
        )
    ):
        return False
    bars = request.get("bars", [])
    if any(
        not _same_number(bar.get("start_station_mm"), 0.0)
        or not _same_number(bar.get("end_station_mm"), candidate.schedule.span_mm)
        for bar in bars
    ):
        return False
    return _positioned_layers_match(
        bars, candidate, property_value, zone.stirrup_diameter_mm, path_roles=True
    ) and any(
        demand.get("station_id") == row.station_id
        and demand.get("action_row_id") == row.row_id
        and demand.get("role")
        == f"{candidate.primary_tension_face.lower()}_longitudinal"
        and _same_number(demand.get("station_x_mm"), row.object_station_mm)
        and _same_number(demand.get("required_area_mm2"), required_steel_mm2)
        and _same_number(demand.get("shear_demand_n"), abs(row.v2_kn) * 1000)
        for demand in request.get("demands", ())
    )


def _service_rows(
    candidate: BeamCandidateDefinitionV2,
    selections: tuple[str, ...],
    supplied: tuple[BeamActionRowV1, ...],
) -> tuple[BeamActionRowV1, ...]:
    strength = candidate.action_row
    rows = tuple(
        row
        for row in supplied
        if row.selection_id in selections
        and row.member_id == strength.member_id
        and row.model_identity_sha256 == strength.model_identity_sha256
        and row.baseline_sha256 == strength.baseline_sha256
        and row.catalogue_sha256 == strength.catalogue_sha256
    )
    if (
        {row.selection_id for row in rows} != set(selections)
        or len({row.row_id for row in rows}) != len(rows)
        or any(
            canonical_beam_action_row_sha256_v1(row) != row.row_sha256 for row in rows
        )
    ):
        return ()
    return rows


def _deflection_matches(
    request: Mapping[str, Any],
    candidate: BeamCandidateDefinitionV2,
    rows: tuple[BeamActionRowV1, ...],
) -> bool:
    calculated = request.get("calculated") or {}
    row_ids = {row.row_id for row in rows}
    return (
        request.get("method") == "calculated_components"
        and calculated.get("reinforcement_revision_id")
        == candidate.schedule.schedule_sha256
        and _same_number(
            calculated.get("effective_span_mm"), candidate.schedule.span_mm
        )
        and set(calculated.get("total_service_action_row_ids", ())) == row_ids
        and set(calculated.get("sustained_service_action_row_ids", ())) <= row_ids
    )


def _crack_matches(
    request: Mapping[str, Any],
    candidate: BeamCandidateDefinitionV2,
    property_value: BeamExistingPropertyV1,
    row: BeamActionRowV1,
    criteria: ProjectBeamCriteriaV1,
) -> bool:
    face = (
        criteria.positive_m3_tension_face
        if row.m3_knm >= 0
        else criteria.negative_m3_tension_face
    )
    zone = _zone_at(candidate.schedule, row.object_station_mm)
    return (
        request.get("member_id") == row.member_id
        and request.get("station_id") == row.station_id
        and request.get("service_action_row_id") == row.row_id
        and request.get("reinforcement_revision_id")
        == candidate.schedule.schedule_sha256
        and request.get("tension_face") == face.lower()
        and _same_number(request.get("section_width_mm"), property_value.width_t2_mm)
        and _same_number(request.get("section_depth_mm"), property_value.depth_t3_mm)
        and _same_number(
            request.get("steel_yield_strength_n_per_mm2"),
            property_value.fy_longitudinal_nmm2,
        )
        and _positioned_layers_match(
            request.get("bars", []), candidate, property_value, zone.stirrup_diameter_mm
        )
    )


def _service_matches(
    sources: tuple[OperationResult, ...],
    candidate: BeamCandidateDefinitionV2,
    criteria: ProjectBeamCriteriaV1,
    property_value: BeamExistingPropertyV1,
    supplied_rows: tuple[BeamActionRowV1, ...],
) -> tuple[OperationResult, ...]:
    matched: list[OperationResult] = []
    complete = True
    for scenario in criteria.service_scenarios:
        rows = _service_rows(candidate, scenario.selection_ids, supplied_rows)
        if not rows:
            complete = False
            continue
        profile = beam_candidate_check_profile_id(
            candidate,
            check="SERVICEABILITY",
            scenario_id=scenario.scenario_id,
            service_action_rows=rows,
        )
        deflections = []
        cracks: dict[str, list[OperationResult]] = {}
        for source in sources:
            request = source.effective_inputs.get("request", {}).get("value", {})
            if request.get("profile_id") != profile:
                continue
            if (
                source.operation_semantic_id == DEFLECTION_CHECK_OPERATION
                and _deflection_matches(request, candidate, rows)
            ):
                deflections.append(source)
            if source.operation_semantic_id == CRACK_WIDTH_CHECK_OPERATION:
                for row in rows:
                    if _crack_matches(
                        request, candidate, property_value, row, criteria
                    ):
                        cracks.setdefault(row.row_id, []).append(source)
        if len(deflections) != 1 or any(len(items) != 1 for items in cracks.values()):
            complete = False
        if dict(criteria.scope_dispositions).get("crack_width") == "MANDATORY" and len(
            cracks
        ) != len(rows):
            complete = False
        matched.extend(deflections)
        matched.extend(item for items in cracks.values() for item in items)
    # A verified failure survives a missing companion check.
    if not complete:
        return tuple(
            item for item in matched if item.engineering is EngineeringState.FAIL
        )
    return tuple(matched)


def supplemental_verdict(
    evidence: BeamCandidateCheckEvidenceV2,
    candidate: BeamCandidateDefinitionV2,
    criteria: ProjectBeamCriteriaV1,
    property_value: BeamExistingPropertyV1,
    zone: BeamTransverseZoneV1,
    supplied: Mapping[str, Any],
    sources_by_id: Mapping[str, OperationResult],
    service_action_rows: tuple[BeamActionRowV1, ...],
) -> tuple[CandidateVerdict, tuple[str, ...]]:
    sources = tuple(
        source
        for reference in evidence.source_references
        if (source := sources_by_id.get(reference)) is not None
        and _verified_source(source)
    )
    if not sources:
        return "HOLD", ()
    name = evidence.check
    try:
        if name == "TORSION" and evidence.scenario_ids == (
            candidate.strength_scenario_id,
        ):
            profile = beam_candidate_check_profile_id(
                candidate, check="TORSION", scenario_id=candidate.strength_scenario_id
            )
            matched = tuple(
                source
                for source in sources
                if _torsion_matches(source, profile, candidate, property_value, zone)
            )
        elif name == "LAP" and not evidence.scenario_ids:
            profile = beam_candidate_check_profile_id(candidate, check="LAP")
            longitudinal = supplied["longitudinal"]
            required_area = longitudinal["ast_required_mm2"]
            checks = longitudinal["checks"]
            if checks["physical_flexure"]["status"] == "PASS":
                # A verified alternative below the seed must continue its
                # entire supplied tension area through this no-lap profile.
                required_area = min(
                    required_area, checks["tension_area"]["provided_mm2"]
                )
            matched = tuple(
                source
                for source in sources
                if _lap_matches(
                    source,
                    profile,
                    candidate,
                    property_value,
                    zone,
                    supplied["effective_depth_resolution"]["d_mm"],
                    required_area,
                )
            )
        elif (
            name == "SERVICEABILITY"
            and evidence.scenario_ids == candidate.service_scenario_ids
        ):
            matched = _service_matches(
                sources, candidate, criteria, property_value, service_action_rows
            )
        else:
            return "HOLD", ()
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        return "HOLD", ()
    if not matched:
        return "HOLD", ()
    identities = tuple(sorted({source.result_id for source in matched}))
    if any(source.engineering is EngineeringState.FAIL for source in matched):
        return "FAIL", identities
    if set(identities) != set(evidence.source_references) or (
        name != "SERVICEABILITY" and len(matched) != 1
    ):
        return "HOLD", ()
    return ("PASS" if evidence.status == "PASS" else "HOLD"), identities
