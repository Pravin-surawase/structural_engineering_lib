"""Replay the frozen Packet D station correction through the public operation."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from structural_lib import beam

REFERENCE = json.loads(
    (
        Path(__file__).resolve().parents[3]
        / "docs/verification/library-027-torsion-station.json"
    ).read_text(encoding="utf-8")
)


def request(case):
    data = case["inputs"]
    bars = tuple(
        beam.BarPosition(name, data["longitudinal_diameter_mm"], x, y, face)
        for name, x, y, face in (
            ("TL", 50, 50, beam.Face.TOP),
            ("TR", 250, 50, beam.Face.TOP),
            ("BL", 50, 350, beam.Face.BOTTOM),
            ("BR", 250, 350, beam.Face.BOTTOM),
        )
    )
    links = data["link"]
    return beam.TorsionCheckRequest(
        "LIB-027-D-STATION",
        beam.ConcurrentActionRow(
            "ULS-1",
            "interior",
            beam.ActionBasis.STATIC_CONCURRENT,
            data["v2_kn"],
            0,
            data["torsion_knm"],
            0,
            data["m3_knm"],
            "independent-static-row",
        ),
        beam.FlexuralCapacityRequest(
            "LIB-027-D-STATION",
            beam.SectionKind.RECTANGULAR,
            data["b_mm"],
            data["D_mm"],
            25,
            415,
            bars,
            beam.Face.BOTTOM,
        ),
        beam.TransverseLink(
            "S8",
            links["diameter_mm"],
            2,
            2,
            links["spacing_mm"],
            415,
            True,
            links["centre_width_mm"],
            links["centre_depth_mm"],
        ),
        ("TL", "TR", "BL", "BR"),
    )


@pytest.mark.parametrize(
    "torque",
    [True, None, "5", float("nan"), 10**400],
    ids=["bool", "null", "text", "nan", "large"],
)
def test_station_rejects_malformed_torque_before_calculation(torque):
    valid = request(REFERENCE["cases"][0])
    result = beam.check_torsion(
        replace(valid, action=replace(valid.action, torsion_knm=torque))
    )

    assert result.execution == "rejected_input"
    assert not result.outputs
    assert result.diagnostics[0].code == "INPUT.RANGE"
    assert result.diagnostics[0].field_or_location == "action.torsion_knm"


@pytest.mark.parametrize(
    ("field", "value"),
    [("closed", "false"), ("spacing_mm", float("inf")), ("legs_v2", 2.5)],
)
def test_station_rejects_malformed_transverse_link(field, value):
    valid = request(REFERENCE["cases"][0])
    result = beam.check_torsion(
        replace(valid, link=replace(valid.link, **{field: value}))
    )

    assert result.execution == "rejected_input"
    assert not result.outputs
    assert result.diagnostics[0].field_or_location == f"link.{field}"


def test_station_rejects_zero_tension_bar_area():
    valid = request(REFERENCE["cases"][0])
    section = valid.flexural_capacity
    bars = tuple(
        replace(bar, diameter_mm=0) if bar.face is beam.Face.BOTTOM else bar
        for bar in section.bars
    )

    result = beam.check_torsion(
        replace(valid, flexural_capacity=replace(section, bars=bars))
    )
    assert result.execution == "rejected_input"
    assert not result.outputs
    assert result.diagnostics[0].field_or_location == "flexural_capacity.bars"


@pytest.mark.parametrize("case", REFERENCE["cases"], ids=lambda case: case["id"])
def test_station_uses_longitudinal_corner_centres(case):
    result = beam.check_torsion(request(case))
    assert result.engineering == case["engineering"]
    assert result.provenance.method_revision_id == "is456-torsion-check-wp02-v4"
    for field, expected in case["expected"].items():
        assert result.outputs[field] == pytest.approx(expected, abs=1e-9, rel=0)
    assert result.outputs["longitudinal_pass"] is True
    if case["engineering"] == "fail":
        assert result.outputs["transverse_pass"] is False
        assert {d.code for d in result.diagnostics} == {
            "TORSION.TRANSVERSE_REINFORCEMENT"
        }


def test_different_link_dimensions_do_not_change_the_corner_bar_equation():
    original = request(REFERENCE["cases"][0])
    changed = replace(
        original, link=replace(original.link, centre_width_mm=260, centre_depth_mm=360)
    )
    a, b = beam.check_torsion(original), beam.check_torsion(changed)
    assert (
        b.outputs["required_link_area_per_spacing_mm"]
        == a.outputs["required_link_area_per_spacing_mm"]
    )
    assert b.outputs["maximum_spacing_mm"] != a.outputs["maximum_spacing_mm"]


def test_unresolved_or_unaligned_corner_geometry_has_no_invented_capacity():
    original = request(REFERENCE["cases"][0])
    for changed in (
        replace(original, perimeter_bar_ids=("TL", "TR", "BL")),
        replace(
            original,
            flexural_capacity=replace(
                original.flexural_capacity,
                bars=tuple(
                    replace(bar, y_from_top_mm=60) if bar.bar_id == "TL" else bar
                    for bar in original.flexural_capacity.bars
                ),
            ),
        ),
    ):
        result = beam.check_torsion(changed)
        assert result.engineering == "not_evaluated"
        assert not result.outputs
        assert {d.code for d in result.diagnostics} == {
            "TORSION.CORNER_GEOMETRY_REQUIRED"
        }


@pytest.mark.parametrize(("width", "depth"), [(150, 330), (230, 250), (150, 250)])
def test_impossible_link_enclosure_fails_independently_of_corner_identity(width, depth):
    original = request(REFERENCE["cases"][0])
    result = beam.check_torsion(
        replace(
            original,
            link=replace(
                original.link,
                centre_width_mm=width,
                centre_depth_mm=depth,
                spacing_mm=100,
            ),
        )
    )

    assert result.engineering == "fail"
    assert result.outputs["corner_geometry_pass"] is True
    assert result.outputs["perimeter_pass"] is False
    assert result.outputs["link_enclosure_status"] == "FAIL"
    assert {diagnostic.code for diagnostic in result.diagnostics} == {
        "TORSION.LINK_ENCLOSURE"
    }


def test_dimensionally_possible_link_retains_calculation_and_holds_physical_fit():
    original = request(REFERENCE["cases"][0])
    result = beam.check_torsion(
        replace(
            original,
            link=replace(original.link, centre_width_mm=230, centre_depth_mm=330),
        )
    )

    assert result.engineering == "pass"
    assert result.outputs["link_enclosure_status"] == "HOLD"


@pytest.mark.parametrize("top_left_depth", (50, 60))
def test_zero_torsion_uses_ordinary_shear(top_left_depth):
    original = request(REFERENCE["cases"][0])
    result = beam.check_torsion(
        replace(
            original,
            action=replace(original.action, torsion_knm=0),
            flexural_capacity=replace(
                original.flexural_capacity,
                bars=tuple(
                    (
                        replace(bar, y_from_top_mm=top_left_depth)
                        if bar.bar_id == "TL"
                        else bar
                    )
                    for bar in original.flexural_capacity.bars
                ),
            ),
        )
    )
    assert result.engineering == "pass"
    assert result.provenance.method_revision_id == "is456-torsion-check-wp02-v4"
    assert "corner_width_mm" not in result.outputs
    assert result.outputs["equivalent_shear_kn"] == 60
    assert result.outputs["perimeter_pass"] is True


@pytest.mark.parametrize("moment", (15, -15))
def test_both_equivalent_bending_faces_use_the_same_concurrent_row(moment):
    original = request(REFERENCE["cases"][0])
    result = beam.check_torsion(
        replace(original, action=replace(original.action, m3_knm=moment))
    )
    assert result.engineering == "pass"
    assert result.outputs["primary_equivalent_moment_knm"] == pytest.approx(
        35.588235294117645
    )
    assert result.outputs["opposite_equivalent_moment_knm"] == pytest.approx(
        5.588235294117645
    )


@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("grade", [250, 415, 500])
def test_physical_hoop_grade_and_equivalent_shear_floor(grade, sign):
    from math import pi

    station = request(REFERENCE["cases"][1])
    # 2T20 on the tension face. Solve for the maximum pitch from each
    # resistance, distinguishing the 200 x 300 corner rectangle from the hoop.
    tc = 0.49 + 0.08 * (200 * pi / 1050 - 0.5) / 0.25
    for v in (60, 150):
        direct = (15e6 / 200 + v * 400) / (300 * 0.87 * grade)
        shear = ((v + 80) * 1000 / 350 - 300 * tc) / (0.87 * min(grade, 415))
        limit = 32 * pi / max(shear, direct)
        for pitch in (limit, limit + 1e-7, 125):
            out = beam.check_torsion(
                replace(
                    station,
                    action=replace(
                        station.action, torsion_knm=sign * 15, v2_kn=-sign * v
                    ),
                    link=replace(
                        station.link,
                        steel_yield_strength_n_per_mm2=grade,
                        spacing_mm=pitch,
                    ),
                )
            )
            assert out.outputs["required_link_area_per_spacing_mm"] == pytest.approx(
                max(shear, direct)
            )
            assert out.outputs["transverse_pass"] is (pitch <= min(limit, 146))


def test_internal_legs_cannot_double_closed_hoop_area():
    station = request(REFERENCE["cases"][1])
    assert beam.check_torsion(station).engineering == "fail"
    result = beam.check_torsion(replace(station, link=replace(station.link, legs_v2=4)))
    assert result.applicability == "not_applicable"
    assert result.diagnostics[0].code == "TORSION.HOOP_UNRESOLVED"
    assert (
        beam.check_torsion(replace(station, profile_id="different")).execution
        == "rejected_input"
    )
