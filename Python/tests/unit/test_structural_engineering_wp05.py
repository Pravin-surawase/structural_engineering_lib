from dataclasses import replace
from math import pi, sqrt

import pytest

from structural_lib.beam import (
    AnchorageBend,
    AnchorageCheckRequest,
    AnchorageDirection,
    AnchorageLocation,
    AnchoragePath,
    BarSurface,
    BeamEnd,
    CircularObstacle,
    CurtailmentDetail,
    CutoffShearScope,
    DependentJointCheck,
    DevelopmentLengthRequest,
    LapBarRun,
    LapCurtailmentCheckRequest,
    LinkCage,
    LongitudinalBarPath,
    PlacementOpening,
    QualifiedCheckReference,
    ReinforcementArrangementCheckRequest,
    ReinforcementRole,
    SeismicAnchorageCheck,
    SeismicApplicability,
    SeismicBeamContext,
    SeismicDetailingCheckRequest,
    SeismicLinkZone,
    ShearAxis,
    ShearCapacityRequest,
    ShearCheckRequest,
    ShearDemand,
    SimpleSupportAnchorageEvidence,
    SpliceDetail,
    SpliceKind,
    StationSteelDemand,
    StationZone,
    StressState,
    TransverseLink,
    check_anchorage,
    check_laps_and_curtailment,
    check_reinforcement_arrangement,
    check_seismic_detailing,
    check_shear,
    development_length,
)
from structural_lib.beam.semantics import (
    ApplicabilityState,
    CompletenessState,
    EngineeringState,
    ExecutionState,
    FreshnessState,
    OperationResult,
)


def _development(
    *,
    surface: BarSurface = BarSurface.DEFORMED,
    stress_state: StressState = StressState.TENSION,
    bundle_size: int = 1,
) -> DevelopmentLengthRequest:
    return DevelopmentLengthRequest(
        "IS456-WP05",
        20,
        0.87 * 415,
        415,
        20,
        surface,
        stress_state,
        bundle_size,
    )


def _qualified(operation: str = "qualified.operation/v1") -> QualifiedCheckReference:
    return QualifiedCheckReference(
        operation,
        f"result:{operation}",
        ExecutionState.COMPLETED,
        ApplicabilityState.APPLICABLE,
        EngineeringState.PASS,
        CompletenessState.COMPLETE_FOR_SCOPE,
        FreshnessState.CURRENT,
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("bar_diameter_mm", True),
        ("bar_stress_n_per_mm2", True),
        ("bar_diameter_mm", float("nan")),
    ],
)
def test_development_length_rejects_malformed_dimensions_and_stress(field, value):
    result = development_length(replace(_development(), **{field: value}))
    assert result.execution == "rejected_input"
    assert result.diagnostics[0].code == "INPUT.INVALID"
    assert result.diagnostics[0].field_or_location == field
    assert not result.outputs


def _bar(
    bar_id: str,
    role: ReinforcementRole,
    x_mm: float,
    y_mm: float,
    *,
    diameter_mm: float = 20,
    layer: int = 1,
    start_mm: float = 0,
    end_mm: float = 6000,
) -> LongitudinalBarPath:
    return LongitudinalBarPath(
        bar_id,
        f"MARK-{bar_id}",
        role,
        diameter_mm,
        layer,
        x_mm,
        y_mm,
        start_mm,
        end_mm,
        0.87 * 415,
    )


def test_development_length_reports_all_modifiers_and_amendment_6_epoxy() -> None:
    deformed = development_length(_development())
    epoxy = development_length(
        _development(surface=BarSurface.FUSION_BONDED_EPOXY_DEFORMED)
    )
    compression = development_length(_development(stress_state=StressState.COMPRESSION))
    bundle = development_length(_development(bundle_size=4))

    assert deformed.outputs["design_bond_stress_n_per_mm2"] == pytest.approx(1.92)
    assert deformed.outputs["required_development_length_mm"] == pytest.approx(
        940.234375
    )
    assert epoxy.outputs["required_development_length_mm"] == pytest.approx(
        1175.29296875
    )
    assert compression.outputs["required_development_length_mm"] == pytest.approx(
        752.1875
    )
    assert bundle.outputs["required_development_length_mm"] == pytest.approx(
        940.234375 * 1.33
    )


def test_development_length_rejects_stress_above_bounded_profile() -> None:
    request = _development()
    result = development_length(
        DevelopmentLengthRequest(
            request.profile_id,
            request.bar_diameter_mm,
            0.9 * request.steel_yield_strength_n_per_mm2,
            request.steel_yield_strength_n_per_mm2,
            request.concrete_grade_n_per_mm2,
            request.bar_surface,
            request.stress_state,
        )
    )

    assert result.execution == "rejected_input"
    assert result.diagnostics[0].code == "STRESS.OUTSIDE_PROFILE"


def test_simple_support_anchorage_uses_moment_over_shear_plus_lo() -> None:
    result = check_anchorage(
        AnchorageCheckRequest(
            "IS456-WP05",
            "B1",
            "reinforcement:R1",
            (
                AnchoragePath(
                    "B1-BOT-1",
                    "right-support-face",
                    AnchorageLocation.SIMPLE_SUPPORT,
                    AnchorageDirection.INCREASING_X,
                    0,
                    6200,
                    5800,
                    "SUP-R",
                    5800,
                    5900,
                    (),
                    None,
                    _development(),
                    SimpleSupportAnchorageEvidence(
                        85_000_000,
                        100_000,
                        ("action:ULS-right",),
                    ),
                ),
            ),
        )
    )

    check = result.outputs["checks"][0]
    assert result.engineering == "pass"
    assert check["moment_shear_contribution_mm"] == pytest.approx(850)
    assert check["anchorage_beyond_support_centre_mm"] == pytest.approx(300)
    assert check["available_for_criterion_mm"] == pytest.approx(1150)


@pytest.mark.parametrize("left", (True, False))
@pytest.mark.parametrize("extension", (5, 115, 940.234375 / 3, 400))
def test_simple_support_requires_real_extension_even_when_moment_over_shear_passes(
    left, extension
) -> None:
    path = AnchoragePath(
        "B1",
        "face",
        AnchorageLocation.SIMPLE_SUPPORT,
        AnchorageDirection.DECREASING_X if left else AnchorageDirection.INCREASING_X,
        200 - extension if left else 0,
        5000 if left else 4800 + extension,
        200 if left else 4800,
        "support",
        200 if left else 4800,
        0 if left else 5000,
        (),
        None,
        _development(),
        SimpleSupportAnchorageEvidence(90e6, 30e3, ("ULS",)),
    )
    result = check_anchorage(AnchorageCheckRequest("IS456-WP05", "B1", "r1", (path,)))
    assert result.execution == "completed"
    assert result.engineering == ("fail" if extension in (5, 115) else "pass")
    assert result.outputs["checks"][0]["available_for_criterion_mm"] == pytest.approx(
        3 * extension
    )
    reversed_path = replace(
        path,
        direction=(
            AnchorageDirection.INCREASING_X if left else AnchorageDirection.DECREASING_X
        ),
    )
    contradicted = check_anchorage(
        AnchorageCheckRequest("IS456-WP05", "B1", "r1", (reversed_path,))
    )
    assert contradicted.execution == "rejected_input"
    assert contradicted.diagnostics[0].code == "SUPPORT.DIRECTION_MISMATCH"


@pytest.mark.parametrize(
    "end,required,state",
    ((6000, 600, "pass"), (5900, 600, "not_evaluated"), (6000, 700, "fail")),
)
def test_unspliced_member_requires_continuous_paths_and_sufficient_station_steel(
    end, required, state
) -> None:
    bars = tuple(
        LongitudinalBarPath(
            name,
            name,
            ReinforcementRole.BOTTOM_LONGITUDINAL,
            20,
            1,
            x,
            450,
            0,
            end,
            0.87 * 415,
        )
        for name, x in (("B1", 50), ("B2", 250))
    )
    result = check_laps_and_curtailment(
        LapCurtailmentCheckRequest(
            "IS456-WP05",
            "B1",
            "S1",
            "ULS-r1",
            "detail-r1",
            0,
            6000,
            450,
            25,
            415,
            BarSurface.DEFORMED,
            bars,
            (
                StationSteelDemand(
                    "mid",
                    3000,
                    ReinforcementRole.BOTTOM_LONGITUDINAL,
                    required,
                    0,
                    100e3,
                    "ULS-mid",
                ),
            ),
            (),
            (),
        )
    )
    assert result.execution == "completed"
    assert result.engineering == state
    if state == "pass":
        assert result.completeness == "complete_for_scope"
        assert (
            result.outputs["splice_checks"]
            == result.outputs["curtailment_checks"]
            == []
        )


def test_anchorage_rejects_support_centreline_as_face() -> None:
    result = check_anchorage(
        AnchorageCheckRequest(
            "IS456-WP05",
            "B1",
            "reinforcement:R1",
            (
                AnchoragePath(
                    "B1-BOT-1",
                    "wrong-centreline-section",
                    AnchorageLocation.CONTINUOUS_SUPPORT,
                    AnchorageDirection.INCREASING_X,
                    0,
                    6000,
                    5900,
                    "SUP-R",
                    5800,
                    5900,
                    (),
                    None,
                    _development(),
                ),
            ),
        )
    )

    assert result.execution == "rejected_input"
    assert result.diagnostics[0].code == "SUPPORT.FACE_REQUIRED"


def _lap_curtailment_request(
    *,
    splice_start_mm: float = 2500,
    splice_end_mm: float = 3500,
) -> LapCurtailmentCheckRequest:
    bars = (
        _bar(
            "B1", ReinforcementRole.BOTTOM_LONGITUDINAL, 60, 440, end_mm=splice_end_mm
        ),
        _bar(
            "B2",
            ReinforcementRole.BOTTOM_LONGITUDINAL,
            100,
            440,
            start_mm=splice_start_mm,
        ),
        _bar(
            "B3",
            ReinforcementRole.BOTTOM_LONGITUDINAL,
            240,
            440,
            end_mm=5000,
        ),
        _bar("B4", ReinforcementRole.BOTTOM_LONGITUDINAL, 175, 440),
    )
    return LapCurtailmentCheckRequest(
        "IS456-WP05",
        "B1",
        "SPAN-1",
        "demand:R1",
        "reinforcement:R1",
        0,
        6000,
        450,
        20,
        415,
        BarSurface.DEFORMED,
        bars,
        (
            StationSteelDemand(
                "D-5000",
                5000,
                ReinforcementRole.BOTTOM_LONGITUDINAL,
                600,
                60_000,
                120_000,
                "action:ULS-5000",
            ),
        ),
        (
            SpliceDetail(
                "SP-1",
                SpliceKind.LAP,
                ("B1", "B2"),
                splice_start_mm,
                splice_end_mm,
                StressState.TENSION,
                False,
                50,
                "STAGGER-A",
            ),
        ),
        (
            CurtailmentDetail(
                "CUT-1",
                "B3",
                4000,
                5000,
                AnchorageDirection.INCREASING_X,
                "D-5000",
                600,
                ("B2", "B4"),
                _qualified("is456.beam.anchorage.check/v1"),
                _qualified("is456.beam.shear.check/v1"),
                False,
            ),
        ),
        (StationZone("NO-LAP-END", 0, 1000),),
        lap_bar_runs=(
            LapBarRun("run-1", ("B1", "B2")),
            LapBarRun("run-2", ("B3",)),
            LapBarRun("run-3", ("B4",)),
        ),
    )


def _cutoff_with_sources(
    request: LapCurtailmentCheckRequest,
    *,
    continuing_area_mm2: float = 200 * pi,
    anchor_member_id: str | None = None,
    shear_demand_revision_id: str | None = None,
    shear_station_id: str | None = None,
) -> tuple[LapCurtailmentCheckRequest, tuple[OperationResult, ...]]:
    (cutoff,) = request.curtailments
    (demand,) = request.demands
    shear_station = shear_station_id or demand.station_id
    bar = next(bar for bar in request.bars if bar.bar_id == cutoff.bar_id)
    anchorage = check_anchorage(
        AnchorageCheckRequest(
            request.profile_id,
            anchor_member_id or request.member_id,
            request.reinforcement_revision_id,
            (
                AnchoragePath(
                    bar.bar_id,
                    cutoff.cutoff_id,
                    AnchorageLocation.DISCONTINUITY,
                    cutoff.direction,
                    bar.start_station_mm,
                    bar.end_station_mm,
                    cutoff.theoretical_cutoff_x_mm,
                    None,
                    None,
                    None,
                    (),
                    None,
                    _development(),
                ),
            ),
        )
    )
    shear = check_shear(
        ShearCheckRequest(
            (
                ShearCapacityRequest(
                    request.profile_id,
                    ShearAxis.V2,
                    300,
                    request.effective_depth_mm,
                    request.concrete_grade_n_per_mm2,
                    continuing_area_mm2,
                    TransverseLink("L8", 8, 2, 2, 200, 415, True, 240, 390),
                ),
            ),
            (ShearDemand(shear_station, ShearAxis.V2, demand.shear_demand_n / 1000),),
            CutoffShearScope(
                request.member_id,
                request.physical_span_id,
                shear_demand_revision_id or request.demand_revision_id,
                request.reinforcement_revision_id,
                cutoff.cutoff_id,
                cutoff.bar_id,
                shear_station,
                demand.station_x_mm,
                demand.action_row_id,
            ),
        )
    )
    return (
        replace(
            request,
            demands=(
                replace(
                    demand,
                    shear_capacity_n=shear.outputs["checks"][0]["capacity_kn"] * 1000,
                ),
            ),
            curtailments=(
                replace(
                    cutoff,
                    anchorage_check=QualifiedCheckReference.from_result(anchorage),
                    shear_cutoff_check=QualifiedCheckReference.from_result(shear),
                ),
            ),
        ),
        (anchorage, shear),
    )


def test_lap_and_curtailment_checks_actual_schedule_and_demand() -> None:
    request, sources = _cutoff_with_sources(_lap_curtailment_request())
    result = check_laps_and_curtailment(request, source_results=sources)

    assert result.engineering == "pass"
    splice = result.outputs["splice_checks"][0]
    cutoff = result.outputs["curtailment_checks"][0]
    assert splice["required_length_mm"] == pytest.approx(940.234375)
    assert splice["actual_length_mm"] == 1000
    assert splice["original_run_id"] == "run-1"
    assert splice["simultaneous_splicing"] == {
        "station_mm": 2500,
        "spliced_run_count": 1,
        "active_run_count": 3,
        "percentage": pytest.approx(100 / 3),
    }
    assert cutoff["actual_extension_mm"] == 1000
    assert cutoff["continuing_area_mm2"] == pytest.approx(628.3185307179587)
    assert cutoff["action_row_id"] == "action:ULS-5000"
    assert cutoff["anchorage_ok"] is True
    assert cutoff["shear_cutoff_ok"] is True


def test_lap_length_is_limited_by_the_actual_participating_bars() -> None:
    request = _lap_curtailment_request()
    bars = (
        request.bars[0],
        replace(request.bars[1], start_station_mm=3000),
        *request.bars[2:],
    )
    result = check_laps_and_curtailment(replace(request, bars=bars))
    splice = result.outputs["splice_checks"][0]
    assert result.engineering == "fail"
    assert splice["actual_length_mm"] == 500
    assert splice["required_length_mm"] == pytest.approx(940.234375)


@pytest.mark.parametrize("percentage", [True, float("nan")])
def test_invalid_lap_percentage_cannot_qualify(percentage) -> None:
    request = _lap_curtailment_request()
    splice = replace(request.splices[0], percentage_spliced_at_section=percentage)
    result = check_laps_and_curtailment(replace(request, splices=(splice,)))
    assert result.execution == "rejected_input"
    assert not result.outputs


def test_lap_in_prohibited_zone_is_completed_failure() -> None:
    result = check_laps_and_curtailment(
        _lap_curtailment_request(splice_start_mm=200, splice_end_mm=1200)
    )

    assert result.execution == "completed"
    assert result.engineering == "fail"
    assert result.outputs["splice_checks"][0]["zone_allowed"] is False


@pytest.mark.parametrize(
    ("second_start", "second_path_start", "expected"),
    [
        (2500, 2500, "fail"),
        (3550, 3550, "fail"),
        (4000, 3400, "fail"),
        (4000, 4000, "pass"),
    ],
)
def test_laps_check_run_counts_and_actual_stagger_distance(
    second_start: float, second_path_start: float, expected: str
) -> None:
    request = _lap_curtailment_request()
    second_end = second_start + 1000
    bars = (
        *request.bars[:2],
        replace(request.bars[2], end_station_mm=second_end),
        replace(request.bars[3], start_station_mm=second_path_start),
        _bar("B5", ReinforcementRole.BOTTOM_LONGITUDINAL, 280, 440),
    )
    second = replace(
        request.splices[0],
        splice_id="SP-2",
        bar_ids=("B3", "B4"),
        start_x_mm=second_start,
        end_x_mm=second_end,
        stagger_group="STAGGER-B",
    )
    result = check_laps_and_curtailment(
        replace(
            request,
            bars=bars,
            splices=(*request.splices, second),
            curtailments=(),
            lap_bar_runs=(
                request.lap_bar_runs[0],
                LapBarRun("run-2", second.bar_ids),
                LapBarRun("run-3", ("B5",)),
            ),
        )
    )

    assert result.engineering == expected
    for splice in result.outputs["splice_checks"]:
        count = splice["simultaneous_splicing"]
        spliced_runs = 2 if expected == "fail" else 1
        assert count["spliced_run_count"] == spliced_runs
        assert count["active_run_count"] == 3
        assert count["percentage"] == pytest.approx(100 * spliced_runs / 3)


@pytest.mark.parametrize("keep_incomplete_inventory", [False, True])
def test_lap_percentage_declaration_alone_cannot_qualify(
    keep_incomplete_inventory: bool,
) -> None:
    request = _lap_curtailment_request()
    inventory = request.lap_bar_runs[:-1] if keep_incomplete_inventory else ()
    result = check_laps_and_curtailment(replace(request, lap_bar_runs=inventory))

    assert result.execution == "completed"
    assert result.engineering == "not_evaluated"
    assert result.completeness == "partial"
    assert result.diagnostics[0].field_or_location == "lap_bar_runs"
    assert not result.outputs


@pytest.mark.parametrize(
    "source_mismatch", ["member", "demand_revision", "station", "missing"]
)
def test_curtailment_holds_without_matching_original_results(
    source_mismatch: str,
) -> None:
    request, sources = _cutoff_with_sources(
        _lap_curtailment_request(),
        anchor_member_id="wrong-member" if source_mismatch == "member" else None,
        shear_demand_revision_id=(
            "old-actions" if source_mismatch == "demand_revision" else None
        ),
        shear_station_id="wrong-station" if source_mismatch == "station" else None,
    )
    assert all(source.engineering is EngineeringState.PASS for source in sources)
    result = check_laps_and_curtailment(
        request, source_results=() if source_mismatch == "missing" else sources
    )

    assert result.engineering == "not_evaluated"
    assert result.completeness == "partial"
    assert result.diagnostics[0].code == "CURTAILMENT.SOURCE_UNBOUND"
    (check,) = result.outputs["curtailment_checks"]
    assert check["anchorage_ok"] is (
        True if source_mismatch in ("demand_revision", "station") else None
    )
    assert check["shear_cutoff_ok"] is (True if source_mismatch == "member" else None)


def test_curtailment_uses_two_thirds_of_the_bound_shear_capacity() -> None:
    request, _ = _cutoff_with_sources(_lap_curtailment_request())
    (demand,) = request.demands
    request, sources = _cutoff_with_sources(
        replace(
            request,
            demands=(replace(demand, shear_demand_n=0.7 * demand.shear_capacity_n),),
        )
    )
    assert sources[1].engineering is EngineeringState.PASS
    result = check_laps_and_curtailment(request, source_results=sources)

    assert result.engineering == "fail"
    assert result.outputs["curtailment_checks"][0]["shear_cutoff_ok"] is False


def test_curtailment_rejects_source_context_changed_after_calculation() -> None:
    request, (anchor, shear) = _cutoff_with_sources(
        _lap_curtailment_request(), shear_demand_revision_id="previous-actions"
    )
    modified_inputs = shear.to_dict()["effective_inputs"]
    modified_inputs["cutoff_scope"]["value"][
        "demand_revision_id"
    ] = request.demand_revision_id
    edited_shear = replace(shear, effective_inputs=modified_inputs)
    result = check_laps_and_curtailment(request, source_results=(anchor, edited_shear))

    assert result.engineering == "not_evaluated"
    assert result.outputs["curtailment_checks"][0]["shear_cutoff_ok"] is None


def test_generic_shear_pass_cannot_qualify_extra_links() -> None:
    request, _ = _cutoff_with_sources(_lap_curtailment_request())
    (demand,) = request.demands
    request, sources = _cutoff_with_sources(
        replace(
            request,
            demands=(replace(demand, shear_demand_n=0.7 * demand.shear_capacity_n),),
        )
    )
    (cutoff,) = request.curtailments
    result = check_laps_and_curtailment(
        replace(
            request,
            curtailments=(
                replace(
                    cutoff,
                    extra_links_required=True,
                    extra_links_check=cutoff.shear_cutoff_check,
                ),
            ),
        ),
        source_results=sources,
    )

    assert result.engineering == "not_evaluated"
    assert result.diagnostics[0].code == "CURTAILMENT.EXTRA_LINK_DETAIL_REQUIRED"


@pytest.mark.parametrize("extra_declared_length_mm", [0, 500])
def test_curtailment_binds_the_bar_endpoint_in_the_termination_direction(
    extra_declared_length_mm: float,
) -> None:
    request = _lap_curtailment_request()
    cutoff = replace(
        request.curtailments[0],
        theoretical_cutoff_x_mm=4000,
        actual_end_x_mm=3000 - extra_declared_length_mm,
        direction=AnchorageDirection.DECREASING_X,
    )
    forward_cutoff = replace(
        request.curtailments[0], actual_end_x_mm=5000 + extra_declared_length_mm
    )
    for candidate in (cutoff, forward_cutoff):
        (demand,) = request.demands
        actual_end = 3000 if candidate is cutoff else 5000
        candidate_request, sources = _cutoff_with_sources(
            replace(
                request,
                bars=(
                    *request.bars[:2],
                    replace(request.bars[2], start_station_mm=3000),
                    request.bars[3],
                ),
                demands=(replace(demand, station_x_mm=actual_end),),
                curtailments=(candidate,),
            )
        )
        result = check_laps_and_curtailment(candidate_request, source_results=sources)
        if extra_declared_length_mm:
            assert result.execution == "rejected_input"
            assert result.diagnostics[0].code == "CURTAILMENT.PATH_MISMATCH"
        else:
            assert result.engineering == "pass"
            assert (
                result.outputs["curtailment_checks"][0]["actual_extension_mm"] == 1000
            )


def test_curtailment_applies_the_minimum_extension_to_the_actual_path() -> None:
    request = _lap_curtailment_request()
    bars = (
        *request.bars[:2],
        replace(request.bars[2], end_station_mm=4400),
        request.bars[3],
    )
    cutoff = replace(
        request.curtailments[0], actual_end_x_mm=4400, required_extension_mm=1
    )
    result = check_laps_and_curtailment(
        replace(request, bars=bars, curtailments=(cutoff,))
    )

    assert result.engineering == "fail"
    (check,) = result.outputs["curtailment_checks"]
    assert check["actual_extension_mm"] == 400
    assert check["required_extension_mm"] == 450


def test_curtailment_counts_the_two_lapped_pieces_as_one_continuing_bar() -> None:
    request = _lap_curtailment_request()
    cutoff = replace(request.curtailments[0], continuing_bar_ids=("B1", "B2"))
    demand = replace(request.demands[0], station_x_mm=3000)
    result = check_laps_and_curtailment(
        replace(request, demands=(demand,), curtailments=(cutoff,))
    )

    assert result.engineering == "fail"
    (check,) = result.outputs["curtailment_checks"]
    assert check["continuing_area_mm2"] == pytest.approx(314.1592653589793)
    assert check["remaining_steel_ok"] is False


def test_qualified_coupler_allows_large_bar_and_extra_links_are_conditional() -> None:
    request = _lap_curtailment_request()
    large_bars = tuple(
        replace(bar, diameter_mm=40) if bar.bar_id in {"B1", "B2"} else bar
        for bar in request.bars
    )
    coupler = replace(
        request.splices[0],
        kind=SpliceKind.QUALIFIED_COUPLER,
        coupler_qualification_reference="coupler:qualification:R1",
        installation_reference="coupler:installation:R1",
    )
    cutoff = replace(
        request.curtailments[0],
        extra_links_required=False,
        extra_links_check=None,
    )
    request, sources = _cutoff_with_sources(
        replace(
            request,
            bars=large_bars,
            splices=(coupler,),
            curtailments=(cutoff,),
        ),
        continuing_area_mm2=500 * pi,
    )
    result = check_laps_and_curtailment(request, source_results=sources)

    assert result.engineering == "pass"
    assert result.outputs["splice_checks"][0]["required_length_mm"] is None
    assert result.outputs["splice_checks"][0]["lap_permitted_for_diameter"] is True
    assert result.outputs["curtailment_checks"][0]["extra_links_ok"] is True


def _seismic_context() -> SeismicBeamContext:
    bars = (
        _bar("T1", ReinforcementRole.TOP_LONGITUDINAL, 60, 60),
        _bar("T2", ReinforcementRole.TOP_LONGITUDINAL, 240, 60),
        _bar("B1", ReinforcementRole.BOTTOM_LONGITUDINAL, 60, 440),
        _bar("B2", ReinforcementRole.BOTTOM_LONGITUDINAL, 240, 440),
    )
    return SeismicBeamContext(
        "SMRF-1",
        "seismic:R1",
        "B1",
        "SPAN-1",
        "J-L",
        "J-R",
        200,
        5800,
        300,
        500,
        450,
        30,
        415,
        bars,
        (
            SeismicLinkZone("L-END", 200, 1100, 100, 10, True, 135, 50),
            SeismicLinkZone("R-END", 4900, 5800, 100, 10, True, 135, 50),
        ),
        (),
        60_000,
        20_000,
        100_000_000,
        100_000_000,
        100_000_000,
        100_000_000,
        100_000,
        _qualified("is456.beam.shear.check/v1"),
        tuple(
            SeismicAnchorageCheck(
                beam_end,
                role,
                replace(
                    _qualified("is456.beam.anchorage.check/v1"),
                    result_id=f"result:anchorage:{beam_end.value}:{role.value}",
                ),
            )
            for beam_end in (BeamEnd.LEFT, BeamEnd.RIGHT)
            for role in (
                ReinforcementRole.TOP_LONGITUDINAL,
                ReinforcementRole.BOTTOM_LONGITUDINAL,
            )
        ),
        (
            DependentJointCheck("J-L", _qualified("joint:left")),
            DependentJointCheck("J-R", _qualified("joint:right")),
        ),
    )


def test_seismic_detailing_uses_actual_reinforcement_and_capacity_shear() -> None:
    result = check_seismic_detailing(
        SeismicDetailingCheckRequest(
            "IS13920-WP05",
            SeismicApplicability.IS13920_2016,
            _seismic_context(),
        )
    )

    assert result.engineering == "pass"
    assert result.outputs["continuous_top_bar_ids"] == ["T1", "T2"]
    assert result.outputs["continuous_bottom_bar_ids"] == ["B1", "B2"]
    assert result.outputs["governing_shear_n"] == pytest.approx(70_000)
    assert len(result.outputs["steel_face_checks"]) == 4


def test_geometry_only_seismic_input_is_not_evaluated() -> None:
    result = check_seismic_detailing(
        SeismicDetailingCheckRequest(
            "IS13920-WP05",
            SeismicApplicability.IS13920_2016,
            None,
        )
    )

    assert result.execution == "completed"
    assert result.engineering == "not_evaluated"
    assert result.completeness == "partial"


def test_seismic_detailing_requires_anchorage_operation_identity() -> None:
    context = _seismic_context()
    wrong_context = replace(
        context,
        anchorage_checks=tuple(
            replace(
                binding,
                check=_qualified("is456.beam.flexure.check/v1"),
            )
            for binding in context.anchorage_checks
        ),
    )
    wrong = check_seismic_detailing(
        SeismicDetailingCheckRequest(
            "IS13920-WP05",
            SeismicApplicability.IS13920_2016,
            wrong_context,
        )
    )
    assert wrong.engineering == "fail"
    assert any(
        item["rule_id"] == "ANCHORAGE_RESULTS" and not item["passed"]
        for item in wrong.outputs["rule_checks"]
    )


def test_seismic_detailing_rejects_duplicate_dependency_bindings() -> None:
    context = _seismic_context()
    duplicate_face = replace(
        context,
        anchorage_checks=(
            context.anchorage_checks[0],
            context.anchorage_checks[0],
            *context.anchorage_checks[2:],
        ),
    )
    duplicate_joint = replace(
        context,
        dependent_joint_checks=(
            context.dependent_joint_checks[0],
            context.dependent_joint_checks[0],
        ),
    )

    for malformed in (duplicate_face, duplicate_joint):
        result = check_seismic_detailing(
            SeismicDetailingCheckRequest(
                "IS13920-WP05",
                SeismicApplicability.IS13920_2016,
                malformed,
            )
        )
        assert result.execution == "rejected_input"
        assert result.diagnostics[0].code == "DEPENDENCY.BINDING_INVALID"


def _arrangement_request(
    *,
    top_second_x_mm: float = 240,
    obstacles: tuple[CircularObstacle, ...] = (),
) -> ReinforcementArrangementCheckRequest:
    return ReinforcementArrangementCheckRequest(
        "IS456-WP05",
        "B1",
        "SPAN-1@MID",
        "reinforcement:R1",
        300,
        500,
        25,
        20,
        (
            _bar(
                "T1",
                ReinforcementRole.TOP_LONGITUDINAL,
                60,
                60,
                diameter_mm=16,
            ),
            _bar(
                "T2",
                ReinforcementRole.TOP_LONGITUDINAL,
                top_second_x_mm,
                60,
                diameter_mm=16,
            ),
            _bar(
                "B1",
                ReinforcementRole.BOTTOM_LONGITUDINAL,
                60,
                440,
                diameter_mm=16,
            ),
            _bar(
                "B2",
                ReinforcementRole.BOTTOM_LONGITUDINAL,
                240,
                440,
                diameter_mm=16,
            ),
        ),
        (LinkCage("L1", 8, 29, 271, 29, 471, 16, True),),
        (
            ReinforcementRole.TOP_LONGITUDINAL,
            ReinforcementRole.BOTTOM_LONGITUDINAL,
        ),
        10,
        obstacles,
        PlacementOpening("PO-1", 260, 460, "sequence:R1"),
        True,
    )


def test_full_arrangement_checks_surfaces_spacing_centroids_and_placement() -> None:
    result = check_reinforcement_arrangement(_arrangement_request())

    assert result.engineering == "pass"
    assert result.outputs["link_checks"][0]["surface_covers_mm"] == {
        "left": 25,
        "right": 25,
        "top": 25,
        "bottom": 25,
    }
    assert len(result.outputs["horizontal_clearance_checks"]) == 2
    centroids = {item["role"]: item for item in result.outputs["role_centroids"]}
    assert centroids["top_longitudinal"]["centroid_y_from_top_mm"] == pytest.approx(60)
    assert centroids["bottom_longitudinal"]["centroid_y_from_top_mm"] == pytest.approx(
        440
    )
    assert result.outputs["placement_check"]["passed"] is True


@pytest.mark.parametrize(
    ("bend_radius_mm", "inset_mm", "expected"),
    [
        (16, 41, "fail"),
        (16, 49 - 8 / sqrt(2), "pass"),
        (16, 44, "pass"),
        (4, 41, "pass"),
    ],
)
def test_arrangement_checks_bar_circles_at_all_rounded_link_corners(
    bend_radius_mm: float, inset_mm: float, expected: str
) -> None:
    request = _arrangement_request()
    coordinates = (
        (inset_mm, inset_mm),
        (300 - inset_mm, inset_mm),
        (inset_mm, 500 - inset_mm),
        (300 - inset_mm, 500 - inset_mm),
    )
    bars = tuple(
        replace(bar, x_from_left_mm=x, y_from_top_mm=y)
        for bar, (x, y) in zip(request.bars, coordinates, strict=True)
    )
    result = check_reinforcement_arrangement(
        replace(
            request,
            bars=bars,
            links=(replace(request.links[0], internal_bend_radius_mm=bend_radius_mm),),
        )
    )

    # At 45 degrees the 8 mm bar is tangent when its centre is 8/sqrt(2)
    # from the inner arc centre (49,49); a (41,41) centre crosses that arc.
    assert result.engineering == expected
    assert all(
        row["passed"] is (expected == "pass")
        for row in result.outputs["bar_enclosure_checks"]
    )
    assert all(row["passed"] for row in result.outputs["link_checks"])
    if expected == "fail":
        assert {item.code for item in result.diagnostics} == {"BAR.NOT_ENCLOSED"}


def test_tension_layer_only_cannot_qualify_full_arrangement() -> None:
    request = _arrangement_request()
    result = check_reinforcement_arrangement(
        ReinforcementArrangementCheckRequest(
            request.profile_id,
            request.member_id,
            request.station_id,
            request.reinforcement_revision_id,
            request.section_width_mm,
            request.section_depth_mm,
            request.nominal_cover_mm,
            request.maximum_aggregate_size_mm,
            request.bars[:2],
            request.links,
            (ReinforcementRole.TOP_LONGITUDINAL,),
            request.vertical_alignment_tolerance_mm,
        )
    )

    assert result.engineering == "not_evaluated"
    assert result.completeness == "partial"


def test_arrangement_obstacle_clash_is_completed_failure() -> None:
    result = check_reinforcement_arrangement(
        _arrangement_request(obstacles=(CircularObstacle("COUPLER", 60, 60, 20, 5),))
    )

    assert result.execution == "completed"
    assert result.engineering == "fail"
    assert result.outputs["obstacle_checks"][0]["passed"] is False


def test_arrangement_distinguishes_open_links_from_malformed_closure() -> None:
    request = _arrangement_request()
    (link,) = request.links
    for closure, execution in [(False, "completed"), ("false", "rejected_input")]:
        result = check_reinforcement_arrangement(
            replace(request, links=(replace(link, closed=closure),))
        )
        assert result.execution == execution
        assert result.diagnostics[0].code == (
            "LINK.NONCOMPLIANT" if closure is False else "LINK.INVALID"
        )
        assert result.engineering != "pass"


def test_arrangement_rejects_non_finite_section_before_result_hashing() -> None:
    request = replace(_arrangement_request(), nominal_cover_mm=float("nan"))
    result = check_reinforcement_arrangement(request)

    assert result.execution == "rejected_input"
    assert result.diagnostics[0].code == "INPUT.INVALID"
    assert not result.outputs


def test_arrangement_orders_face_relative_layers_by_physical_y() -> None:
    request = _arrangement_request()
    extra_bottom = (
        _bar(
            "B3",
            ReinforcementRole.BOTTOM_LONGITUDINAL,
            60,
            400,
            diameter_mm=16,
            layer=2,
        ),
        _bar(
            "B4",
            ReinforcementRole.BOTTOM_LONGITUDINAL,
            240,
            400,
            diameter_mm=16,
            layer=2,
        ),
    )
    result = check_reinforcement_arrangement(
        replace(request, bars=(*request.bars, *extra_bottom))
    )

    layer_gap = next(
        item
        for item in result.outputs["vertical_clearance_checks"]
        if item["kind"] == "physical_layer_gap"
    )
    assert result.engineering == "pass"
    assert layer_gap["upper_layer"] == 2
    assert layer_gap["lower_layer"] == 1
    assert layer_gap["actual_clear_mm"] == pytest.approx(24)


def test_arrangement_checks_obstacles_against_link_segments() -> None:
    result = check_reinforcement_arrangement(
        _arrangement_request(obstacles=(CircularObstacle("SLEEVE", 150, 29, 10, 0),))
    )

    assert result.engineering == "fail"
    assert any(
        item["reinforcement_kind"] == "link_segment" and not item["passed"]
        for item in result.outputs["obstacle_checks"]
    )


@pytest.mark.parametrize(("inset_mm", "expected"), [(27, "pass"), (39, "fail")])
def test_arrangement_checks_obstacles_against_rounded_link_bends(
    inset_mm: float, expected: str
) -> None:
    opposite_x = 300 - inset_mm
    opposite_y = 500 - inset_mm
    positions = (
        (inset_mm, inset_mm),
        (opposite_x, inset_mm),
        (opposite_x, opposite_y),
        (inset_mm, opposite_y),
    )
    # The bend is centred 29 + 16 + 4 mm from either face.
    expected_distance = abs(sqrt(2) * (49 - inset_mm) - 20)
    for part_index, (x_mm, y_mm) in enumerate(positions, start=5):
        result = check_reinforcement_arrangement(
            _arrangement_request(
                obstacles=(CircularObstacle("SLEEVE", x_mm, y_mm, 10, 0),)
            )
        )

        assert result.engineering == expected
        bend = next(
            item
            for item in result.outputs["obstacle_checks"]
            if item["reinforcement_kind"] == "link_bend"
            and item["segment_index"] == part_index
        )
        assert bend["centre_distance_mm"] == pytest.approx(expected_distance)
        assert bend["required_distance_mm"] == 9
        assert bend["passed"] is (expected == "pass")


@pytest.mark.parametrize("offset,passed", [(0, True), (10, True), (10.0001, False)])
def test_placement_matches_axes_within_declared_tolerance(offset, passed):
    request = _arrangement_request()
    row = tuple(
        _bar(
            f"inner{i}",
            ReinforcementRole.BOTTOM_LONGITUDINAL,
            x,
            400,
            diameter_mm=16,
            layer=2,
        )
        for i, x in enumerate([240 - offset, 60 + offset])
    )
    result = check_reinforcement_arrangement(
        replace(request, bars=(*row, *request.bars))
    )
    assert (result.engineering == "pass") is passed
    assert ("SPACING.ALIGNMENT" in {d.code for d in result.diagnostics}) is not passed


def _f07_path(**changes):
    return replace(
        AnchoragePath(
            "P",
            "cut",
            AnchorageLocation.DISCONTINUITY,
            AnchorageDirection.INCREASING_X,
            -500,
            650,
            0,
            None,
            None,
            None,
            (AnchorageBend("A", 90),),
            "detail 4",
            _development(),
        ),
        **changes,
    )


def _f07_anchors(*paths):
    return check_anchorage(AnchorageCheckRequest("IS456-WP05", "B1", "r1", paths))


def test_angular_credit_cannot_develop_compression_or_reuse_a_turn():
    duplicate = (AnchorageBend("A", 90),) * 2
    assert _f07_anchors(_f07_path(bends=duplicate)).execution == "rejected_input"
    comp = _f07_path(development=_development(stress_state=StressState.COMPRESSION))
    assert _f07_anchors(comp).engineering == "not_evaluated"
    long = _f07_anchors(replace(comp, path_end_x_mm=760))
    assert (
        long.engineering == "pass"
        and long.outputs["checks"][0]["bend_anchorage_value_mm"] == 0
    )
    # A known tension shortage must survive an unresolved compression detail.
    short = _f07_path(bar_id="S", bends=())
    for paths in ((short, comp), (comp, short)):
        result = _f07_anchors(*paths)
        assert (result.engineering, result.completeness) == ("fail", "partial")
        assert result.outputs["checks"][0]["deficit_mm"] == pytest.approx(
            940.234375 - 650
        )


@pytest.mark.parametrize("sign", [-1, 1])
def test_support_requires_full_tensile_stress_and_verified_tangent(sign):
    # Ø20 M20 Fe415 needs 940.234375 mm. M1/V gives 800 mm.
    path = _f07_path(
        location=AnchorageLocation.SIMPLE_SUPPORT,
        direction=(
            AnchorageDirection.INCREASING_X
            if sign > 0
            else AnchorageDirection.DECREASING_X
        ),
        path_start_x_mm=-375,
        path_end_x_mm=375,
        support_id="S",
        support_near_face_x_mm=0,
        support_centre_x_mm=sign * 400,
        simple_support_evidence=SimpleSupportAnchorageEvidence(80e6, 100e3, ("U",)),
        development=replace(_development(), bar_stress_n_per_mm2=100),
    )
    result = _f07_anchors(path)
    assert result.engineering == "fail"
    row = result.outputs["checks"][0]
    assert row["required_development_length_mm"] == 940.234375
    assert row["anchorage_beyond_support_centre_mm"] == 0
    assert (
        _f07_anchors(replace(path, support_centre_x_mm=375 * sign)).engineering
        == "pass"
    )
    assert (
        _f07_anchors(
            replace(
                path, development=_development(stress_state=StressState.COMPRESSION)
            )
        ).engineering
        == "not_evaluated"
    )


@pytest.mark.parametrize(
    "delta, state", [(-1e-10, "fail"), (0, "pass"), (1e-10, "pass")]
)
def test_unrounded_straight_and_lap_limits(delta, state):
    length = 940.234375 + delta
    assert _f07_anchors(_f07_path(path_end_x_mm=length, bends=())).engineering == state
    req, sources = _cutoff_with_sources(
        _lap_curtailment_request(splice_end_mm=2500 + length)
    )
    assert check_laps_and_curtailment(req, source_results=sources).engineering == state


@pytest.mark.parametrize(
    "station, required, expected",
    [(3000, 950, "fail"), (3000, 940, "pass"), (5300, 630, "fail")],
)
def test_lap_demand_counts_active_runs_only(station, required, expected):
    # Three independent Ø20 runs in the overlap, only two after the cutoff.
    req, sources = _cutoff_with_sources(_lap_curtailment_request())
    extra = replace(
        req.demands[0],
        station_id="extra",
        station_x_mm=station,
        required_area_mm2=required,
    )
    result = check_laps_and_curtailment(
        replace(req, demands=(*req.demands, extra)), source_results=sources
    )
    assert result.engineering == expected
    if expected == "fail":
        assert result.diagnostics[0].code == "CONTINUITY.STEEL_DEFICIT"


@pytest.mark.parametrize(
    "dia,length,expected", [(32, 1600, "pass"), (34, 1800, "fail"), (36, 2000, "fail")]
)
def test_lap_diameter_limit_does_not_ban_continuous_bars(dia, length, expected):
    req = _lap_curtailment_request(splice_end_mm=2500 + length)
    # Isolate the diameter limit from low cover at the corner.
    bars = (
        replace(req.bars[0], diameter_mm=dia, x_from_left_mm=100),
        replace(req.bars[1], diameter_mm=dia, x_from_left_mm=165),
        *req.bars[2:],
    )
    result = check_laps_and_curtailment(replace(req, bars=bars, curtailments=()))
    assert result.engineering == expected
    assert result.outputs["splice_checks"][0]["lap_permitted_for_diameter"] == (
        dia <= 32
    )


def test_tension_lap_cover_and_unverified_spiral_are_distinct():
    base = _lap_curtailment_request(splice_end_mm=4500)
    splice = base.splices[0]
    request = replace(base, curtailments=())
    direct = check_laps_and_curtailment(
        replace(request, splices=(replace(splice, direct_tension=True),))
    )
    assert direct.engineering == "not_evaluated"
    assert direct.outputs["splice_checks"][0]["required_length_mm"] == 2 * 940.234375
    for x, factor in [(80, 1.4), (40, 2.0)]:
        top = tuple(
            replace(bar, role=ReinforcementRole.TOP_LONGITUDINAL, y_from_top_mm=40)
            for bar in base.bars
        )
        top = (replace(top[0], x_from_left_mm=x), *top[1:])
        req = replace(
            request, bars=top, demands=(replace(request.demands[0], role=top[0].role),)
        )
        result = check_laps_and_curtailment(req)
        assert result.outputs["splice_checks"][0][
            "required_length_mm"
        ] == pytest.approx(factor * 940.234375)


@pytest.mark.parametrize(
    "length,pitch,expected",
    [(100, 100, "fail"), (1000, 160, "fail"), (1000, 150, "not_evaluated")],
)
def test_seismic_lap_does_not_qualify_by_location_alone(length, pitch, expected):
    context = _seismic_context()
    splice = SpliceDetail(
        "L",
        SpliceKind.LAP,
        ("B1", "B2"),
        2200,
        2200 + length,
        StressState.TENSION,
        False,
        50,
        "A",
    )
    zone = SeismicLinkZone("lap", 1100, 4900, pitch, 10, True, 135, None)
    detail = replace(context, splices=(splice,), link_zones=(*context.link_zones, zone))
    result = check_seismic_detailing(
        SeismicDetailingCheckRequest(
            "IS13920-WP05", SeismicApplicability.IS13920_2016, detail
        )
    )
    assert result.engineering == expected
    assert result.completeness == "partial"


def test_support_extension_exact_endpoint_and_adjacent_stations():
    from math import inf, nextafter

    end = 4800 + 940.234375 / 3
    path = _f07_path(
        critical_section_x_mm=4800,
        support_near_face_x_mm=4800,
        support_centre_x_mm=5000,
        support_id="S",
        location=AnchorageLocation.SIMPLE_SUPPORT,
        bends=(),
        simple_support_evidence=SimpleSupportAnchorageEvidence(90e6, 30e3, ("U",)),
    )
    for x, state in [
        (nextafter(end, -inf), "fail"),
        (end, "pass"),
        (nextafter(end, inf), "pass"),
    ]:
        assert _f07_anchors(replace(path, path_end_x_mm=x)).engineering == state


@pytest.mark.parametrize(
    "grade,diameter,count,expected",
    [(30, 20, 2, 797.5), (25, 16, 4, 826.5)],
)
def test_compression_bundle_percentages_preserve_exact_lengths(
    grade, diameter, count, expected
):
    # Full Fe500 at 435 MPa with compression bond 3.0 and 2.8 MPa.
    request = DevelopmentLengthRequest(
        "IS456-WP05",
        diameter,
        435,
        500,
        grade,
        BarSurface.DEFORMED,
        StressState.COMPRESSION,
        count,
    )
    assert (
        development_length(request).outputs["required_development_length_mm"]
        == expected
    )
