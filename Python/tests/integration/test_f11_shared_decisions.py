"""Signed supplied steel. Same bending criterion, different physical models."""

from math import pi, sqrt

import pytest

from structural_lib import beam as section
from structural_lib.design import summarize
from structural_lib.design.is456 import beam, slab


def _strip(count, grade, face, diameter=12.0):
    y = 124 if face is section.Face.BOTTOM else 26
    bars = tuple(
        section.BarPosition(str(i), diameter, (i + 0.5) * 1000 / count, y, face)
        for i in range(count)
    )
    return section.FlexuralCapacityRequest(
        "strip", section.SectionKind.RECTANGULAR, 1000, 150, 20, grade, bars, face
    )


# Frozen independent roots. Interpolate Fig 23 stress from the strain plane,
# balance steel against 0.36 fck b x and sum moments about both concrete faces.
@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize(
    "grade,n,x,m,ductile",
    [
        (415, 8, 45.34820699964, 34.26814453796, True),
        (415, 10, 56.68525874955, 40.89182608766, True),
        (415, 12, 66.72113324008, 46.10665786332, False),
        (415, 16, 80.80218822138, 52.39651693305, False),
        (500, 8, 54.63639397547, 39.75232264825, True),
        (500, 10, 66.25505156171, 45.87796089738, False),
        (500, 12, 74.38644193349, 49.67938690180, False),
        (500, 16, 83.94523449639, 53.63677491694, False),
    ],
)
def test_same_physical_cut_in_bars_and_periodic_layers(sign, grade, n, x, m, ductile):
    face = section.Face.BOTTOM if sign > 0 else section.Face.TOP
    request = _strip(n, grade, face)
    response = section.flexural_capacity(request)
    raw = response.outputs
    assert raw["equilibrium_neutral_axis_depth_mm"] == pytest.approx(x, abs=1e-8)
    assert raw["equilibrium_moment_knm"] == pytest.approx(m, abs=1e-8)
    assert abs(raw["force_residual_n"]) < 1e-5
    assert raw["maximum_tension_strain"] == pytest.approx(
        0.0035 * (124 / x - 1), abs=1e-12
    )
    assert raw["minimum_tension_strain"] == pytest.approx(
        0.002 + grade / 230000, abs=1e-12
    )
    for factor in [1 - 1e-11, 1, 1 + 1e-11]:
        demand = sign * m * factor
        layer = slab.check_strip(
            bars=slab.ProvidedSlabBars(12, 1000 / n),
            moment_knm_per_m=demand,
            thickness_mm=150,
            clear_cover_mm=20,
            fck_n_per_mm2=20,
            fy_n_per_mm2=grade,
        )
        assert layer.tension_face == face.value
        assert layer.strain_passed is ductile
        assert layer.neutral_axis_mm == pytest.approx(x, abs=1e-8)
        assert layer.equilibrium_moment_knm_per_m == pytest.approx(m, abs=1e-8)
        assert abs(layer.force_residual_n_per_m) < 1e-5
        result = section.check_flexure(
            section.FlexureCheckRequest(
                request, demand if sign > 0 else None, demand if sign < 0 else None
            )
        )
        (row,) = result.outputs["checks"]
        assert row["moment_pass"] is layer.moment_passed
        assert (
            (result.engineering == "pass")
            == layer.is_adequate
            == (ductile and factor <= 1)
        )
        if ductile:
            assert layer.resistance_knm_per_m == pytest.approx(m, abs=1e-8)
            assert (
                row["capacity_knm"] == raw["capacity_knm"] == pytest.approx(m, abs=1e-8)
            )
            assert row["utilization"] == pytest.approx(factor, abs=1e-12)
            assert row["moment_pass"] is (factor <= 1)
        else:
            assert raw["capacity_knm"] is layer.resistance_knm_per_m is None
            assert (
                row["capacity_knm"] is row["moment_pass"] is row["utilization"] is None
            )
            assert row["failure_codes"] == ["FLEXURE.OVER_REINFORCED"]


@pytest.mark.parametrize(
    "grade,area", [(415, 1185.4698795180725), (500, 936.5547875354108)]
)
def test_same_strain_boundary_at_extreme_bar(grade, area):
    # At equality x = .0035 d/(.0055 + fy/230000), As = .36 fck b x/(fy/1.15).
    for factor in (1 - 1e-10, 1, 1 + 1e-10):
        diameter = sqrt(area * factor * 4 / (10 * pi))
        bars = _strip(10, grade, section.Face.BOTTOM, diameter)
        physical = section.flexural_capacity(bars)
        periodic = slab.check_strip(
            bars=slab.ProvidedSlabBars(diameter, 100),
            moment_knm_per_m=10,
            thickness_mm=150,
            effective_depth_mm=124,
            fck_n_per_mm2=20,
            fy_n_per_mm2=grade,
        )
        assert (
            periodic.strain_passed == (physical.engineering == "pass") == (factor <= 1)
        )


def _multilayer(actions):
    def group(face, layer, dia, y, xs):
        return [
            {
                "bar_id": f"{face}.{layer}.{i}",
                "face": face,
                "layer": layer,
                "diameter_mm": dia,
                "x_from_left_mm": x,
                "y_from_top_mm": y,
            }
            for i, x in enumerate(xs)
        ]

    xs = [65 + 320 * i / 3 for i in range(4)]
    bars = (
        group("top", 1, 25, 45.5, xs)
        + group("top", 2, 25, 95.5, xs)
        + group("bottom", 1, 20, 407, [65, 145, 225, 305, 385])
        + group("bottom", 2, 12, 366, [145, 225, 305])
    )
    return beam.load_section(
        {
            "member_id": "probe",
            "analysis_revision": "one",
            "current_analysis_revision": "one",
            "reinforcement_revision": "trial",
            "source_reference": "Synthetic probe only",
            "width_mm": 450,
            "depth_mm": 450,
            "fck_nmm2": 30,
            "fy_nmm2": 500,
            "clear_cover_mm": 25,
            "aggregate_size_mm": 20,
            "link_diameter_mm": 8,
            "link_spacing_mm": 90,
            "link_fy_nmm2": 415,
            "bars": bars,
            "stations": [{"station_id": "s", "x_mm": 0, "side": "CONTINUOUS"}],
            "combinations": [
                {"combination_id": k, "kind": "ULS", "required_station_ids": ["s"]}
                for k in actions
            ],
            "actions": [
                {
                    "combination_id": k,
                    "row_id": k,
                    "station_id": "s",
                    "mu_knm": m,
                    "vu_kn": 5,
                    "tu_knm": t,
                }
                for k, (m, t) in actions.items()
            ],
        }
    )


@pytest.mark.parametrize(
    "m,t,status",
    [
        (-100, 0, "FAIL"),
        (-100, 1, "FAIL"),
        (100, 0, "PASS"),
        (600, 0, "FAIL"),
        (100, 1, "HOLD"),
    ],
)
def test_independent_failure_and_unchecked_torsion_survive_projection(m, t, status):
    request = _multilayer({"r": (m, t)})
    result = beam.check_section(request)
    summary = summarize(result, current_request=request)
    assert summary.status == result.ultimate_status == status
    assert bool(summary.open_checks) == bool(t)
    assert bool(summary.failed_checks) == (status == "FAIL")
    assert result.geometry.engineering == "pass"
    top = result.flexural_sections["top"].outputs
    assert top["equilibrium_moment_knm"] == pytest.approx(524.19288938983, abs=1e-8)
    assert top["maximum_tension_strain"] == pytest.approx(0.00391369011335, abs=1e-12)
    assert top["capacity_knm"] is None
    report = beam.render_section_html(result)
    assert "M resistance = 524.193" not in report and "0.191" not in report
    assert "Diagnostic equilibrium moment = 524.193" in report
    check = summary.checks[0]
    assert check.torsion_knm == t
    codes = {i.code for i in summary.issues}
    assert ("FLEXURE.OVER_REINFORCED" in codes) == (m < 0)
    assert ("FLEXURE.MOMENT_EXCEEDED" in codes) == (m == 600)
    if m < 0:
        assert check.limit is check.flexure_utilization is None
        assert "strain" in check.reason and "0.004173913" in check.reason
        assert summary.governing["hogging"] == "r"
    else:
        assert check.limit == pytest.approx(307.56134698882, abs=1e-8)
        assert check.flexure_utilization == pytest.approx(m / 307.56134698882)


def test_signed_pair_cannot_substitute_a_passing_ratio_for_a_failed_face():
    request = _multilayer({"b": (280, 0), "h": (-100, 0), "a": (-35, 0)})
    result = beam.check_section(request)
    assert result.governing_rows["hogging"] == "h"
    assert result.governing_rows["sagging"] == "b"
    physical = tuple(
        section.BarPosition(
            b.bar_id,
            b.diameter_mm,
            b.x_from_left_mm,
            b.y_from_top_mm,
            section.Face(b.face),
            b.layer,
        )
        for b in request.bars
    )
    low = section.FlexuralCapacityRequest(
        "pair",
        section.SectionKind.RECTANGULAR,
        450,
        450,
        30,
        500,
        physical,
        section.Face.BOTTOM,
    )
    direct = section.check_flexure(section.FlexureCheckRequest(low, 280, -100))
    assert direct.engineering == "fail"
    assert direct.outputs["governing_utilization"] is None
    assert direct.outputs["checks"][0]["utilization"] == pytest.approx(
        280 / 307.56134698882
    )
    assert direct.outputs["checks"][1]["utilization"] is None
