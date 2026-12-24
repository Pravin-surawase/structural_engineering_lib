"""F01. Zero axial force, mm, N/mm² and kN·m. See engineering-verification.md."""

import math
from dataclasses import replace

import pytest

from structural_lib import beam as section
from structural_lib.codes.is456.beam.flexure import (
    calculate_ast_required,
    calculate_mu_lim,
    design_doubly_reinforced,
    design_singly_reinforced,
)
from structural_lib.codes.is456.common.supplied_flexure import check_supplied_layer
from structural_lib.design import summarize
from structural_lib.design.is456 import beam

BOTTOM = tuple(
    section.BarPosition(f"B{i}", dia, x, 450, section.Face.BOTTOM)
    for i, (x, dia) in enumerate(((50, 20), (100, 14), (150, 14), (200, 20)))
)
TOP = tuple(
    section.BarPosition(f"T{i}", 12, x, 50, section.Face.TOP)
    for i, x in enumerate((50, 200))
)
SINGLE = section.FlexuralCapacityRequest(
    "F01",
    section.SectionKind.RECTANGULAR,
    250,
    500,
    20,
    415,
    BOTTOM,
    section.Face.BOTTOM,
)


def _check(request, sagging, hogging=None):
    return section.check_flexure(section.FlexureCheckRequest(request, sagging, hogging))


def _layer(area, moment, fy=415, fck=20):
    return check_supplied_layer(
        width_mm=250,
        d_mm=450,
        area_mm2=area,
        moment_kn_m=moment,
        fck_n_per_mm2=fck,
        fy_n_per_mm2=fy,
    )


@pytest.mark.parametrize("sign", [1, -1])
def test_lesson_6_revised_load_sizing_and_provision_are_different_decisions(sign):
    # IIT Kharagpur Lesson 6, §3.6.4.10. Solve the quadratic using the
    # unrounded force-block coefficient. Check the chosen bars independently.
    m = sign * 121.5
    sized = design_singly_reinforced(250, 450, 500, m, 20, 415)
    assert summarize(sized).status == "CALCULATED"
    assert not summarize(sized).eligible
    raw = calculate_ast_required(250, 450, m, 20, 415)
    assert raw == pytest.approx(899.1855235801175, abs=1e-6)
    assert sized.area_mm2 == pytest.approx(899.6351163419076, abs=1e-8)
    proposed = _layer(sized.area_mm2, m)
    assert proposed.resistance_kn_m == pytest.approx(abs(m), abs=1e-9)
    assert proposed.moment_passed and proposed.strain_passed
    checked = _layer(raw, m)
    assert checked.resistance_kn_m == pytest.approx(121.451564532566, abs=1e-6)
    assert checked.moment_passed is False

    provided = _layer(298 * math.pi, m)
    assert provided.moment_passed is True
    assert provided.resistance_kn_m == pytest.approx(125.397508943542, abs=1e-6)
    if sign > 0:
        actual = _check(SINGLE, m)
    else:
        bars = tuple(
            replace(bar, face=section.Face.TOP, y_from_top_mm=50) for bar in BOTTOM
        )
        actual = _check(replace(SINGLE, bars=bars), None, m)
    assert actual.engineering == "pass"
    assert actual.outputs["checks"][0]["capacity_knm"] == pytest.approx(
        provided.resistance_kn_m, abs=1e-6
    )


@pytest.mark.parametrize(
    "face,x_ref,m_ref,opposite_force",
    [
        (section.Face.BOTTOM, 146.245245422693, 132.130649059571, 74602.7003865),
        (section.Face.TOP, 49.443793326674, 35.252465783055, -7372.05538865),
    ],
)
def test_signed_equilibrium_about_compression_fibre(face, x_ref, m_ref, opposite_force):
    # Frozen independent Brent roots. The near row is in tension for hogging.
    result = section.flexural_capacity(
        replace(SINGLE, bars=BOTTOM + TOP, tension_face=face)
    )
    out = result.outputs
    x = out["equilibrium_neutral_axis_depth_mm"]
    assert x == pytest.approx(x_ref, abs=1e-6)
    positions = {bar.bar_id: bar.y_from_top_mm for bar in BOTTOM + TOP}
    forces = {row["bar_id"]: row["net_force_n"] for row in out["bar_responses"]}
    assert forces.keys() == positions.keys()
    if face == section.Face.TOP:
        positions = {k: 500 - y for k, y in positions.items()}
    assert sum(f for k, f in forces.items() if positions[k] == 50) == pytest.approx(
        opposite_force, abs=1e-4
    )
    concrete = 0.36 * 20 * 250 * x
    assert abs(concrete + sum(forces.values())) <= 1e-4
    m = -(concrete * 0.42 * x + sum(f * positions[k] for k, f in forces.items())) / 1e6
    assert m == pytest.approx(m_ref, abs=1e-6)
    assert out["capacity_knm"] == pytest.approx(m, abs=1e-6)


@pytest.mark.parametrize("fy", [250, 415, 500])
@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_strain_boundary_uses_signed_law_and_extreme_depth(fy, offset):
    # At limiting strain the tension plateau balances the concrete block.
    x_limit = 450 * 0.0035 / (0.0035 + 0.002 + fy / 230000)
    area = 1800 * x_limit * 1.15 / fy * (1 + offset * 1e-7)
    bars = tuple(replace(bar, diameter_mm=math.sqrt(area / math.pi)) for bar in BOTTOM)
    layer = _layer(area, 1, fy)
    actual = _check(replace(SINGLE, bars=bars, steel_yield_strength_n_per_mm2=fy), 1)
    assert layer.limiting_neutral_axis_mm == pytest.approx(x_limit, abs=1e-6)
    assert layer.strain_passed is (offset <= 0)
    assert (layer.resistance_kn_m is None) is (offset > 0)
    assert actual.engineering == ("fail" if offset > 0 else "pass")


@pytest.mark.parametrize("delta", [-1e-6, 0, 1e-6])
def test_exact_moment_and_both_sides_of_the_limit(delta):
    demand = 125.39750894354174 + delta
    assert _layer(298 * math.pi, demand).moment_passed is (delta <= 0)
    assert _check(SINGLE, demand).engineering == ("pass" if delta <= 0 else "fail")


@pytest.mark.parametrize("fck,fy", [(10, 415), (100, 415), (20, 249), (20, 551)])
def test_outside_material_domain_never_receives_rectangular_resistance(fck, fy):
    with pytest.raises(ValueError):
        calculate_mu_lim(250, 450, fck, fy)
    with pytest.raises(ValueError):
        calculate_ast_required(250, 450, 10, fck, fy)
    assert not design_singly_reinforced(250, 450, 500, 10, fck, fy).is_safe
    with pytest.raises(ValueError):
        _layer(900, 10, fy, fck)
    request = replace(
        SINGLE, concrete_strength_n_per_mm2=fck, steel_yield_strength_n_per_mm2=fy
    )
    assert _check(request, 10).applicability == "not_applicable"


@pytest.mark.parametrize(
    "area,moment", [(0, 1), (True, 10), (900, math.nan), (math.inf, 0)]
)
def test_invalid_layer_never_counts_as_zero_demand(area, moment):
    with pytest.raises(ValueError):
        _layer(area, moment)


@pytest.mark.parametrize(
    "extra",
    [
        BOTTOM[0],
        replace(BOTTOM[0], x_from_left_mm=100),
        replace(BOTTOM[0], bar_id="ghost"),
        replace(BOTTOM[0], bar_id="ghost", x_from_left_mm=69),
        replace(BOTTOM[0], bar_id="ghost", x_from_left_mm=241),
        replace(BOTTOM[0], bar_id="ghost", y_from_top_mm=491),
    ],
)
def test_only_distinct_physical_bars_can_contribute_to_capacity(extra):
    real = BOTTOM[::3]
    original = _check(replace(SINGLE, bars=real), 110)
    assert original.engineering == "fail"
    assert original.outputs["checks"][0]["capacity_knm"] == pytest.approx(
        90.03744979, abs=1e-6
    )
    invalid = _check(replace(SINGLE, bars=real + (extra,)), 110)
    assert invalid.execution == "rejected_input"
    assert not invalid.outputs


@pytest.mark.parametrize(
    "bars,sag,hog,known",
    [
        (BOTTOM, 140, -50, "fail"),
        (TOP, 121, -50, "fail"),
        (BOTTOM, 121, -50, "not_evaluated"),
    ],
)
def test_missing_face_keeps_the_resolved_direction_without_granting_pass(
    bars, sag, hog, known
):
    result = _check(replace(SINGLE, bars=bars), sag, hog)
    assert result.engineering == known
    assert result.completeness == "partial"
    assert result._has_valid_result_identity()
    assert len(result.outputs["checks"]) == 1
    assert "AXIS.UNRESOLVED" in {d.code for d in result.diagnostics}


def test_zero_missing_and_below_minimum_are_distinct():
    assert _check(SINGLE, 0).engineering == "pass"
    assert _check(SINGLE, None).execution == "rejected_input"
    assert _check(SINGLE, None, -1).execution == "rejected_input"
    bars = tuple(replace(b, diameter_mm=8) for b in BOTTOM[::3])
    assert _check(replace(SINGLE, bars=bars), 1).engineering == "fail"
    assert (
        _check(replace(SINGLE, axial_force_kn=1), 1).applicability == "not_applicable"
    )


def test_saved_station_keeps_the_same_signed_rows_through_summary_and_report():
    request = beam.rectangular_section(
        member_id="F01",
        analysis_revision="A1",
        current_analysis_revision="A1",
        reinforcement_revision="R1",
        source_reference="F01 synthetic",
        width_mm=250,
        depth_mm=500,
        fck_nmm2=20,
        fy_nmm2=415,
        clear_cover_mm=25,
        aggregate_size_mm=20,
        top=(2, 12),
        bottom=(4, 16),
        link_diameter_mm=8,
        link_spacing_mm=150,
        link_fy_nmm2=415,
        link_legs=2,
        station_id="S",
        station_x_mm=0,
        required_uls=["P", "N"],
        actions=[
            {"row_id": c, "combination_id": c, "mu_knm": m, "vu_kn": 10, "tu_knm": 0}
            for c, m in [("P", 121.5), ("N", -121.5)]
        ],
    )
    data = request.model_dump(mode="json")
    data["bars"] = [
        {
            "bar_id": b.bar_id,
            "diameter_mm": b.diameter_mm,
            "x_from_left_mm": b.x_from_left_mm,
            "y_from_top_mm": b.y_from_top_mm,
            "face": b.face.value,
        }
        for b in BOTTOM + TOP
    ]
    saved = beam.load_section(data).model_dump_json()
    result = beam.check_section(beam.load_section(saved))
    summary = summarize(result)
    assert summary.status == "FAIL"
    assert not summary.eligible
    rows = {c.row_id: c for c in summary.checks if c.row_id}
    assert (rows["P"].value, rows["P"].face, rows["P"].status) == (
        121.5,
        "bottom",
        "PASS",
    )
    assert (rows["N"].value, rows["N"].face, rows["N"].status) == (
        -121.5,
        "top",
        "FAIL",
    )
    assert rows["P"].limit == pytest.approx(132.130649059571, abs=1e-6)
    assert rows["N"].limit == pytest.approx(35.252465783055, abs=1e-6)
    html = beam.render_section_html(result)
    assert "Hogging · N" in html and "BEAM_SECTION_FAIL · actions.N" in html
    assert "35.252" in html and "132.131" in html
    changed = beam.load_section({**data, "current_analysis_revision": "A2"})
    assert summarize(result, current_request=changed).status == "STALE"
    stale = beam.check_section(changed)
    assert not stale.flexural_sections
    assert summarize(stale).status == "STALE"
    for partial in (
        [data["actions"][1]],
        [dict(data["actions"][0], tu_knm=1), data["actions"][1]],
    ):
        incomplete = summarize(
            beam.check_section(beam.load_section({**data, "actions": partial}))
        )
        assert incomplete.engineering_status == "FAIL"
        assert incomplete.open_checks
        assert "actions.N" in incomplete.failed_checks


def test_sizing_diagnostics_identify_the_governing_group():
    minimum = design_singly_reinforced(250, 300, 500, 1, 20, 500)
    assert minimum.Ast_required == pytest.approx(127.5)
    assert minimum.errors[0].code == "E_FLEXURE_002"
    assert "0.85*b*d/fy" in minimum.errors[0].recovery
    # At x=215.625 mm the additional 360.4933203125 kN m acts over
    # 300 mm. Net opposite stress includes the displaced concrete.
    result = design_doubly_reinforced(250, 450, 150, 500, 500, 20, 415)
    assert not result.is_safe
    assert result.Ast_required == pytest.approx(4405.385087223896, abs=1e-6)
    assert result.Asc_required == pytest.approx(5831.479400000154, abs=1e-6)
    assert result.Ast_max == 5000
    assert [(e.code, e.field, e.clause) for e in result.errors] == [
        ("E_FLEXURE_003", "Asc", "Cl. 26.5.1.2")
    ]
