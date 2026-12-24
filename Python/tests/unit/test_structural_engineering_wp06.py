from dataclasses import dataclass, replace
from math import pi

import pytest

from structural_lib.beam import (
    BarPathRequest,
    BarPathRole,
    BarPathSeed,
    BeamDesignProfile,
    BeamProject,
    BeamProjectDefinition,
    BeamProjectRequest,
    BendKind,
    CheckScope,
    DesignCheckRule,
    DesignCriterion,
    EffectiveDepthIteration,
    LinkCage,
    LongitudinalBarPath,
    MemberDesignRequest,
    MemberLeafEvidence,
    MemberLocalCoordinateSystem,
    MemberScopeInstance,
    PathNode,
    PathPoint,
    ReinforcementArrangementCheckRequest,
    ReinforcementRole,
    RevisionBinding,
    SeismicApplicability,
    SeismicDesignProfile,
    SeismicDetailingCheckRequest,
    StructuralUnitBasis,
    check_reinforcement_arrangement,
    check_seismic_detailing,
    create_beam_project,
    design_member,
    resolve_bar_paths,
)
from structural_lib.beam.semantics import (
    ApplicabilityState,
    CompletenessState,
    EngineeringState,
    ExecutionState,
    FreshnessState,
    Provenance,
    canonical_json_bytes,
    completed_result,
)


def _project_request() -> BeamProjectRequest:
    return BeamProjectRequest(
        BeamProjectDefinition("PROJECT-1", "Office beam design", "project-r1"),
        StructuralUnitBasis("mm", "N", "Nmm", "N/mm2"),
        (RevisionBinding("is456", "is456-r1", "IS 456 project source"),),
        BeamDesignProfile(
            "PROFILE-1",
            "profile-r1",
            "IS 456:2000",
            SeismicDesignProfile.ORDINARY_IS456,
            (
                DesignCheckRule(
                    "flexure",
                    "is456.beam.flexure.check/v1",
                    CheckScope.MEMBER,
                    ApplicabilityState.APPLICABLE,
                    "IS 456 flexure",
                    "is456",
                ),
                DesignCheckRule(
                    "shear",
                    "is456.beam.shear.check/v1",
                    CheckScope.STATION,
                    ApplicabilityState.APPLICABLE,
                    "IS 456 shear",
                    "is456",
                ),
                DesignCheckRule(
                    "seismic",
                    "is456.beam.seismic_detailing.check/v1",
                    CheckScope.MEMBER,
                    ApplicabilityState.NOT_APPLICABLE,
                    "ordinary frame profile",
                    "is456",
                ),
            ),
            (DesignCriterion("nominal-cover", 25, "mm", "project durability basis"),),
        ),
        (RevisionBinding("rebar", "rebar-r1", "project bar catalogue"),),
    )


def _project() -> BeamProject:
    request = _project_request()
    created = create_beam_project(request)
    return BeamProject(
        created.outputs["project"]["project_basis_id"],
        request.project,
        request.unit_basis,
        request.code_data_revisions,
        request.catalogue_revisions,
        request.profile,
    )


def _leaf(
    leaf_id: str,
    operation: str,
    *,
    applicability: ApplicabilityState = ApplicabilityState.APPLICABLE,
    engineering: EngineeringState = EngineeringState.PASS,
    execution: ExecutionState = ExecutionState.COMPLETED,
    completeness: CompletenessState = CompletenessState.COMPLETE_FOR_SCOPE,
    freshness: FreshnessState = FreshnessState.CURRENT,
    utilization: float | None = 0.5,
) -> MemberLeafEvidence:
    return MemberLeafEvidence(
        leaf_id,
        operation,
        f"result:{leaf_id}",
        execution,
        applicability,
        engineering,
        completeness,
        freshness,
        "is456-r1",
        f"method:{leaf_id}",
        f"input:{leaf_id}",
        f"calculation:{leaf_id}" if execution is ExecutionState.COMPLETED else "",
        100,
        110,
        110,
        "Nmm",
        utilization,
    )


def _shear_source(stations, engineering=EngineeringState.PASS):
    return completed_result(
        "is456.beam.shear.check/v1",
        {"stations": stations},
        {"checks": [{"station_id": station} for station in stations]},
        engineering=engineering,
        provenance=Provenance("is456-r1", "test-station-check", ()),
    )


def _member_request(
    stations: tuple[str, ...] = ("S1",),
    *,
    shear_engineering: EngineeringState = EngineeringState.PASS,
) -> MemberDesignRequest:
    source = _shear_source(stations, shear_engineering)
    leaves = (
        _leaf("flexure@B1", "is456.beam.flexure.check/v1", utilization=0.7),
        *(
            MemberLeafEvidence.from_result(
                f"shear@{station}", source, governing_utilization=0.6
            )
            for station in stations
        ),
        _leaf(
            "seismic@B1",
            "is456.beam.seismic_detailing.check/v1",
            applicability=ApplicabilityState.NOT_APPLICABLE,
            engineering=EngineeringState.NOT_EVALUATED,
            utilization=None,
        ),
    )
    return MemberDesignRequest(
        _project(),
        "B1",
        "topology-r1",
        "actions-r1",
        "reinforcement-r1",
        "scope-r1",
        tuple(
            MemberScopeInstance(station, CheckScope.STATION, "scope-r1")
            for station in stations
        ),
        (
            EffectiveDepthIteration(
                1,
                "reinforcement-r1",
                450,
                (leaves[0].result_id, source.result_id),
                True,
            ),
        ),
        leaves,
        station_source_results=(source,),
    )


def _axes() -> MemberLocalCoordinateSystem:
    return MemberLocalCoordinateSystem(
        "B1-local",
        "member_station_x",
        "section_x_from_left",
        "section_y_from_top",
    )


def _path_request(
    *paths: BarPathSeed, stock: tuple[float, ...] = (12000,)
) -> BarPathRequest:
    return BarPathRequest(
        "PROFILE-1",
        "project-basis-1",
        "criteria-r1",
        "B1",
        "SPAN-1",
        "topology-r1",
        "detail-r1",
        _axes(),
        0,
        6000,
        300,
        500,
        paths,
        stock,
    )


def _straight(
    bar_id: str,
    mark: str,
    start: float,
    end: float,
    *,
    y_mm: float = 50,
) -> BarPathSeed:
    return BarPathSeed(
        bar_id,
        mark,
        BarPathRole.TOP_LONGITUDINAL,
        1,
        20,
        415,
        (
            PathNode(f"{bar_id}-1", PathPoint(start, 50, y_mm)),
            PathNode(f"{bar_id}-2", PathPoint(end, 50, y_mm)),
        ),
    )


def test_create_project_freezes_profile_units_and_revisions() -> None:
    request = _project_request()
    first = create_beam_project(request)
    second = create_beam_project(request)

    assert first.engineering == "pass"
    assert (
        first.outputs["project"]["project_basis_id"]
        == second.outputs["project"]["project_basis_id"]
    )
    assert first.outputs["project"]["unit_basis"] == {
        "length_unit": "mm",
        "force_unit": "N",
        "moment_unit": "Nmm",
        "stress_unit": "N/mm2",
    }


def test_output_projection_connects_project_to_member_without_losing_identity() -> None:
    result = create_beam_project(_project_request())
    original = result.to_dict()
    project = result.output_as("project", BeamProject)
    assert project.profile.check_rules[0].scope is CheckScope.MEMBER
    assert isinstance(project.code_data_revisions, tuple)
    assert canonical_json_bytes(project) == canonical_json_bytes(
        result.outputs["project"]
    )
    member = design_member(replace(_member_request(), project=project))
    assert member.engineering is EngineeringState.PASS
    assert result.to_dict() == original


def test_output_projection_rejects_missing_wrong_and_lossy_types() -> None:
    result = create_beam_project(_project_request())

    @dataclass(frozen=True)
    class IncompleteProject:
        project_basis_id: str

    with pytest.raises(KeyError):
        result.output_as("absent", BeamProject)
    with pytest.raises(TypeError, match="dataclass"):
        result.output_as("project", dict)
    with pytest.raises(ValueError, match="data loss"):
        result.output_as("project", IncompleteProject)
    with pytest.raises(ValueError):
        result.output_as("project", StructuralUnitBasis)


def test_leaf_factory_retains_missing_and_stale_evidence() -> None:
    request = _member_request()
    for result in (
        design_member(replace(request, leaf_results=())),
        design_member(
            replace(
                request,
                leaf_results=tuple(
                    replace(leaf, freshness=FreshnessState.STALE)
                    for leaf in request.leaf_results
                ),
            )
        ),
    ):
        leaf = MemberLeafEvidence.from_result("member@B1", result)
        assert leaf.engineering is EngineeringState.NOT_EVALUATED
        assert leaf.completeness is CompletenessState.PARTIAL
        assert leaf.freshness is result.freshness
        assert leaf.result_id == result.result_id
        assert leaf.normalized_input_id == result.normalized_input_id
        assert leaf.calculation_id == result.calculation_id
        assert leaf.code_data_revision_id == result.provenance.code_data_revision_id
        assert leaf.diagnostic_codes == tuple(item.code for item in result.diagnostics)


def test_create_project_rejects_conflicting_profile_and_seismic_rule() -> None:
    request = _project_request()
    duplicate_criteria = replace(
        request.profile,
        criteria=(request.profile.criteria[0], request.profile.criteria[0]),
    )
    conflict_rules = tuple(
        (
            replace(rule, expected_applicability=ApplicabilityState.APPLICABLE)
            if rule.rule_id == "seismic"
            else rule
        )
        for rule in request.profile.check_rules
    )

    duplicate = create_beam_project(replace(request, profile=duplicate_criteria))
    conflict = create_beam_project(
        replace(request, profile=replace(request.profile, check_rules=conflict_rules))
    )

    assert duplicate.execution == "rejected_input"
    assert duplicate.diagnostics[0].code == "PROFILE.CRITERIA"
    assert conflict.execution == "rejected_input"
    assert conflict.diagnostics[0].code == "PROFILE.SEISMIC_CONFLICT"


def test_create_project_rejects_duplicate_revision_and_operation_scope() -> None:
    request = _project_request()
    duplicate_catalogue = replace(
        request,
        catalogue_revisions=(
            RevisionBinding("is456", "catalogue-r1", "conflicting binding"),
        ),
    )
    duplicated_rule = replace(
        request.profile.check_rules[0],
        rule_id="flexure-conflict",
        expected_applicability=ApplicabilityState.NOT_APPLICABLE,
    )
    duplicate_rule = replace(
        request,
        profile=replace(
            request.profile,
            check_rules=(*request.profile.check_rules, duplicated_rule),
        ),
    )

    revision_result = create_beam_project(duplicate_catalogue)
    rule_result = create_beam_project(duplicate_rule)

    assert revision_result.diagnostics[0].code == "REVISION.INVALID"
    assert rule_result.diagnostics[0].code == "PROFILE.CHECK_RULE_CONFLICT"


def test_project_and_member_reject_ambiguous_or_unbound_scope_ids() -> None:
    project_request = _project_request()
    bad_rule = replace(project_request.profile.check_rules[0], rule_id="bad@rule")
    project_result = create_beam_project(
        replace(
            project_request,
            profile=replace(
                project_request.profile,
                check_rules=(bad_rule, *project_request.profile.check_rules[1:]),
            ),
        )
    )
    member_request = _member_request()
    member_result = design_member(
        replace(
            member_request,
            scope_instances=(
                replace(
                    member_request.scope_instances[0], source_revision_id="old-scope"
                ),
            ),
        )
    )

    assert project_result.diagnostics[0].code == "PROFILE.RULE_ID_INVALID"
    assert member_result.diagnostics[0].code == "SCOPE.INVALID"


def test_member_derives_complete_leaf_set_and_accepts_profile_resolved_na() -> None:
    result = design_member(_member_request())
    output = result.outputs["member_design"]

    assert result.engineering == "pass"
    assert output["qualified"] is True
    assert [item["leaf_id"] for item in output["expected_leaves"]] == [
        "flexure@B1",
        "shear@S1",
        "seismic@B1",
    ]
    assert output["governing_leaf_id"] == "flexure@B1"
    assert output["governing_utilization"] == pytest.approx(0.7)


def test_member_rejects_project_changed_after_basis_identity() -> None:
    request = _member_request()
    changed_profile = replace(
        request.project.profile,
        criteria=(replace(request.project.profile.criteria[0], value=40),),
    )
    changed_project = replace(request.project, profile=changed_profile)

    result = design_member(replace(request, project=changed_project))

    assert result.execution == "rejected_input"
    assert result.diagnostics[0].code == "PROJECT.BASIS_INVALID"


@pytest.mark.parametrize(
    ("replacement", "expected_code"),
    [
        (None, "LEAF.MISSING"),
        (
            {"engineering": EngineeringState.NOT_EVALUATED},
            "LEAF.NOT_EVALUATED",
        ),
        ({"freshness": FreshnessState.STALE}, "LEAF.STALE"),
        (
            {"applicability": ApplicabilityState.NOT_APPLICABLE},
            "LEAF.APPLICABILITY_MISMATCH",
        ),
    ],
)
def test_member_keeps_incomplete_required_leaf_visible(
    replacement: dict[str, object] | None,
    expected_code: str,
) -> None:
    request = _member_request()
    leaves = list(request.leaf_results)
    if replacement is None:
        del leaves[1]
    else:
        leaves[1] = replace(leaves[1], **replacement)

    result = design_member(replace(request, leaf_results=tuple(leaves)))

    assert result.execution == "completed"
    assert result.engineering == "not_evaluated"
    assert result.completeness == "partial"
    assert expected_code in {item.code for item in result.diagnostics}
    assert result.outputs["member_design"]["qualified"] is False


def test_member_reports_complete_engineering_failure() -> None:
    result = design_member(_member_request(shear_engineering=EngineeringState.FAIL))

    assert result.execution == "completed"
    assert result.completeness == "complete_for_scope"
    assert result.engineering == "fail"
    assert result.outputs["member_design"]["qualified"] is False


def test_real_link_bend_failure_cannot_qualify_member() -> None:
    arrangement = check_reinforcement_arrangement(
        ReinforcementArrangementCheckRequest(
            "PROFILE-1",
            "B1",
            "S1",
            "reinforcement-r1",
            300,
            500,
            25,
            20,
            (
                LongitudinalBarPath(
                    "T1",
                    "T1",
                    ReinforcementRole.TOP_LONGITUDINAL,
                    16,
                    1,
                    41,
                    41,
                    0,
                    6000,
                    300,
                ),
                LongitudinalBarPath(
                    "B1",
                    "B1",
                    ReinforcementRole.BOTTOM_LONGITUDINAL,
                    16,
                    1,
                    240,
                    440,
                    0,
                    6000,
                    300,
                ),
            ),
            (LinkCage("L1", 8, 29, 271, 29, 471, 16, True),),
            (ReinforcementRole.TOP_LONGITUDINAL, ReinforcementRole.BOTTOM_LONGITUDINAL),
            10,
        )
    )
    assert arrangement.engineering is EngineeringState.FAIL
    assert {item.code for item in arrangement.diagnostics} == {"BAR.NOT_ENCLOSED"}
    seismic = check_seismic_detailing(
        SeismicDetailingCheckRequest("PROFILE-1", SeismicApplicability.ORDINARY_IS456)
    )

    basis = _project_request()
    rule = DesignCheckRule(
        "arrangement",
        arrangement.operation_semantic_id,
        CheckScope.MEMBER,
        ApplicabilityState.APPLICABLE,
        "physical cage fit",
        "is456",
    )
    project = create_beam_project(
        replace(
            basis,
            profile=replace(
                basis.profile,
                check_rules=(
                    rule,
                    replace(
                        basis.profile.check_rules[-1], code_data_binding_id="is13920"
                    ),
                ),
            ),
            code_data_revisions=(
                RevisionBinding(
                    "is456",
                    arrangement.provenance.code_data_revision_id,
                    "IS 456 project source",
                ),
                RevisionBinding(
                    "is13920",
                    seismic.provenance.code_data_revision_id,
                    "IS 13920 project source",
                ),
            ),
        )
    ).output_as("project", BeamProject)
    leaf = MemberLeafEvidence.from_result("arrangement@B1", arrangement)
    result = design_member(
        replace(
            _member_request(),
            project=project,
            scope_instances=(),
            leaf_results=(leaf, MemberLeafEvidence.from_result("seismic@B1", seismic)),
            depth_iterations=(
                EffectiveDepthIteration(
                    1, "reinforcement-r1", 440, (leaf.result_id,), True
                ),
            ),
        )
    )

    assert result.completeness is CompletenessState.COMPLETE_FOR_SCOPE
    assert result.engineering is EngineeringState.FAIL
    assert result.outputs["member_design"]["qualified"] is False
    assert "LEAF.FAIL" in {item.code for item in result.diagnostics}


def test_stale_leaf_cannot_become_governing_member_evidence() -> None:
    request = _member_request()
    leaves = list(request.leaf_results)
    leaves[1] = replace(
        leaves[1], freshness=FreshnessState.STALE, governing_utilization=0.99
    )

    result = design_member(replace(request, leaf_results=tuple(leaves)))

    assert result.outputs["member_design"]["governing_leaf_id"] == "flexure@B1"
    assert result.outputs["member_design"]["governing_utilization"] == pytest.approx(
        0.7
    )


def test_member_requires_current_actual_depth_convergence() -> None:
    request = _member_request()
    unconverged = replace(request.depth_iterations[0], converged=False)

    result = design_member(replace(request, depth_iterations=(unconverged,)))

    assert result.completeness == "partial"
    assert "DEPTH.NOT_CONVERGED" in {item.code for item in result.diagnostics}


def test_member_depth_iteration_must_bind_every_applicable_leaf() -> None:
    request = _member_request()
    incomplete_binding = replace(
        request.depth_iterations[0],
        dependent_result_ids=(request.leaf_results[0].result_id,),
    )

    result = design_member(replace(request, depth_iterations=(incomplete_binding,)))

    assert result.completeness == "partial"
    assert "DEPTH.RESULT_BINDING" in {item.code for item in result.diagnostics}


def test_open_bar_resolves_tangent_straights_and_exact_bend_arc() -> None:
    seed = BarPathSeed(
        "BAR-1",
        "M1",
        BarPathRole.TOP_LONGITUDINAL,
        1,
        20,
        415,
        (
            PathNode("N1", PathPoint(0, 50, 50)),
            PathNode(
                "N2",
                PathPoint(1000, 50, 50),
                100,
                BendKind.HOOK,
            ),
            PathNode("N3", PathPoint(1000, 50, 250)),
        ),
    )

    result = resolve_bar_paths(_path_request(seed))
    resolved = result.outputs["reinforcement_schedule"]["paths"][0]

    assert result.engineering == "pass"
    assert [segment["kind"] for segment in resolved["segments"]] == [
        "tangent_straight",
        "bend_arc",
        "tangent_straight",
    ]
    bend_centre = resolved["segments"][1]["bend_centre"]
    assert bend_centre["station_x_mm"] == pytest.approx(900)
    assert bend_centre["section_x_from_left_mm"] == pytest.approx(50)
    assert bend_centre["section_y_from_top_mm"] == pytest.approx(150)
    assert resolved["segments"][1]["centreline_length_mm"] == pytest.approx(50 * pi)
    assert resolved["segments"][1]["bend_plane_normal"] == {
        "station_component": 0,
        "section_horizontal_component": -1,
        "section_vertical_component": 0,
    }
    assert resolved["segments"][1]["bend_sweep_degrees"] == pytest.approx(90)
    assert resolved["developed_centreline_length_mm"] == pytest.approx(1000 + 50 * pi)


def test_closed_link_is_continuous_and_has_four_bend_arcs() -> None:
    seed = BarPathSeed(
        "LINK-1",
        "L1",
        BarPathRole.TRANSVERSE_LINK,
        1,
        8,
        415,
        (
            PathNode("N1", PathPoint(1000, 50, 50), 20, BendKind.STANDARD_BEND),
            PathNode("N2", PathPoint(1000, 250, 50), 20, BendKind.STANDARD_BEND),
            PathNode("N3", PathPoint(1000, 250, 450), 20, BendKind.STANDARD_BEND),
            PathNode("N4", PathPoint(1000, 50, 450), 20, BendKind.STANDARD_BEND),
        ),
        closed=True,
    )

    result = resolve_bar_paths(_path_request(seed))
    segments = result.outputs["reinforcement_schedule"]["paths"][0]["segments"]

    assert len(segments) == 8
    assert sum(item["kind"] == "bend_arc" for item in segments) == 4
    assert sum(item["centreline_length_mm"] for item in segments) == pytest.approx(
        1040 + 40 * pi
    )
    for index, segment in enumerate(segments):
        assert segment["end"] == segments[(index + 1) % len(segments)]["start"]


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"closed": "false"}, "closed"),
        ({"diameter_mm": True}, "diameter_mm"),
        ({"bundle_size": 2.0}, "bundle_size"),
    ],
)
def test_path_seed_rejects_malformed_fabrication_fields(changes, field):
    seed = replace(_straight("BAR-1", "M1", 0, 1000), **changes)
    result = resolve_bar_paths(_path_request(seed))
    assert result.execution == "rejected_input"
    assert result.diagnostics[0].code == "PATH.INPUT_TYPE"
    assert result.diagnostics[0].field_or_location == f"paths[0].{field}"
    assert not result.outputs


def test_path_rejects_nonfinite_context_and_boolean_coordinates():
    seed = _straight("BAR-1", "M1", 0, 1000)
    request = _path_request(seed)
    invalid_node = replace(
        seed.nodes[0], point=replace(seed.nodes[0].point, station_x_mm=True)
    )
    invalid_seed = replace(seed, nodes=(invalid_node, *seed.nodes[1:]))
    for invalid, field in (
        (replace(request, geometry_tolerance_mm=float("nan")), "geometry_tolerance_mm"),
        (
            replace(request, paths=(invalid_seed,)),
            "paths[0].nodes[0].point.station_x_mm",
        ),
    ):
        result = resolve_bar_paths(invalid)
        assert result.execution == "rejected_input"
        assert result.diagnostics[0].field_or_location == field
        assert not result.outputs


def test_one_mark_can_count_translated_equal_paths() -> None:
    result = resolve_bar_paths(
        _path_request(
            _straight("BAR-1", "M1", 0, 1000, y_mm=50),
            _straight("BAR-2", "M1", 0, 1000, y_mm=80),
        )
    )

    mark = result.outputs["reinforcement_schedule"]["marks"][0]
    assert mark["bar_ids"] == ["BAR-1", "BAR-2"]
    assert mark["count"] == 2


def test_one_mark_rejects_different_fabrication_geometry() -> None:
    result = resolve_bar_paths(
        _path_request(
            _straight("BAR-1", "M1", 0, 1000),
            _straight("BAR-2", "M1", 0, 1100),
        )
    )

    assert result.execution == "rejected_input"
    assert result.diagnostics[0].code == "MARK.GEOMETRY_CONFLICT"


def test_one_mark_rejects_different_relative_bend_planes() -> None:
    first = BarPathSeed(
        "BAR-1",
        "M1",
        BarPathRole.TOP_LONGITUDINAL,
        1,
        20,
        415,
        (
            PathNode("A1", PathPoint(0, 50, 50)),
            PathNode("A2", PathPoint(1000, 50, 50), 50, BendKind.HOOK),
            PathNode("A3", PathPoint(1000, 50, 250), 50, BendKind.HOOK),
            PathNode("A4", PathPoint(1200, 50, 250)),
        ),
    )
    second = replace(
        first,
        bar_id="BAR-2",
        nodes=(
            PathNode("B1", PathPoint(0, 50, 50)),
            PathNode("B2", PathPoint(1000, 50, 50), 50, BendKind.HOOK),
            PathNode("B3", PathPoint(1000, 50, 250), 50, BendKind.HOOK),
            PathNode("B4", PathPoint(1000, 250, 250)),
        ),
    )

    result = resolve_bar_paths(_path_request(first, second))

    assert result.execution == "rejected_input"
    assert result.diagnostics[0].code == "MARK.GEOMETRY_CONFLICT"


def test_path_requires_bend_evidence_and_reports_stock_failure() -> None:
    no_bend = BarPathSeed(
        "BAR-1",
        "M1",
        BarPathRole.TOP_LONGITUDINAL,
        1,
        20,
        415,
        (
            PathNode("N1", PathPoint(0, 50, 50)),
            PathNode("N2", PathPoint(1000, 50, 50)),
            PathNode("N3", PathPoint(1000, 50, 250)),
        ),
    )
    rejected = resolve_bar_paths(_path_request(no_bend))
    stock_fail = resolve_bar_paths(
        _path_request(_straight("BAR-2", "M2", 0, 1000), stock=(900,))
    )

    assert rejected.execution == "rejected_input"
    assert rejected.diagnostics[0].code == "BEND.EVIDENCE_REQUIRED"
    assert stock_fail.execution == "completed"
    assert stock_fail.engineering == "fail"
    assert stock_fail.diagnostics[0].code == "PATH.STOCK_LENGTH_EXCEEDED"


def test_member_requires_current_source_coverage_for_every_station() -> None:
    full = _member_request(("S1", "S2"))
    assert design_member(full).engineering is EngineeringState.PASS

    short = _member_request()
    leaf = replace(short.leaf_results[1], leaf_id="shear@S2")
    relabelled = replace(
        short,
        scope_instances=full.scope_instances,
        leaf_results=(*short.leaf_results, leaf),
    )
    result = design_member(relabelled)
    assert result.completeness is CompletenessState.PARTIAL
    assert result.outputs["member_design"]["qualified"] is False
    assert "LEAF.STATION_SCOPE_MISSING" in {item.code for item in result.diagnostics}

    (source,) = short.station_source_results
    changed = replace(
        source, outputs={"checks": [{"station_id": "S1"}, {"station_id": "S2"}]}
    )
    for sources in ((), (changed,)):
        missing = design_member(replace(relabelled, station_source_results=sources))
        assert missing.completeness is CompletenessState.PARTIAL
        assert "LEAF.STATION_SOURCE_MISSING" in {
            item.code for item in missing.diagnostics
        }

    inconsistent = replace(full.leaf_results[2], method_revision_id="wrong-method")
    mismatched = design_member(
        replace(
            full,
            leaf_results=(*full.leaf_results[:2], inconsistent, full.leaf_results[-1]),
        )
    )
    assert mismatched.completeness is CompletenessState.PARTIAL
    assert "LEAF.STATION_SOURCE_MISMATCH" in {
        item.code for item in mismatched.diagnostics
    }


def test_partial_flexure_failure_follows_only_its_current_member_iteration():
    from structural_lib import beam

    req = _member_request()
    bars = tuple(
        beam.BarPosition(f"B{x}", 20, x, 450, beam.Face.BOTTOM) for x in (50, 200)
    )
    capacity = beam.FlexuralCapacityRequest(
        "B1",
        beam.SectionKind.RECTANGULAR,
        250,
        500,
        20,
        415,
        bars,
        beam.Face.BOTTOM,
        code_data_revision_id="is456-r1",
    )
    source = beam.check_flexure(beam.FlexureCheckRequest(capacity, 110, -50))
    leaf = MemberLeafEvidence.from_result("flexure@B1", source)
    iteration = replace(
        req.depth_iterations[0],
        dependent_result_ids=(leaf.result_id, req.leaf_results[1].result_id),
    )
    current = replace(
        req, depth_iterations=(iteration,), leaf_results=(leaf, *req.leaf_results[1:])
    )
    result = design_member(current)
    assert result.engineering == "fail"
    assert result.completeness == "partial"
    assert not result.outputs["member_design"]["qualified"]
    stale = replace(leaf, freshness=FreshnessState.STALE)
    assert (
        design_member(
            replace(current, leaf_results=(stale, *req.leaf_results[1:]))
        ).engineering
        == "not_evaluated"
    )
    assert (
        design_member(
            replace(current, depth_iterations=req.depth_iterations)
        ).engineering
        == "not_evaluated"
    )
