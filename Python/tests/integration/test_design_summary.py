# SPDX-License-Identifier: MIT
"""Developer workflow controls against the independent section and family cases."""

import json
from dataclasses import replace

import pytest

from structural_lib.codes.is456.beam.flexure import design_singly_reinforced
from structural_lib.design import summarize
from structural_lib.design.is456 import beam, slab

LAYOUT = {
    "member_id": "B1",
    "analysis_revision": "R2",
    "current_analysis_revision": "R2",
    "reinforcement_revision": "C1",
    "source_reference": "Synthetic example",
    "width_mm": 300,
    "depth_mm": 550,
    "fck_nmm2": 25,
    "fy_nmm2": 500,
    "clear_cover_mm": 34,
    "aggregate_size_mm": 20,
    "top": (3, 16),
    "bottom": (4, 12),
    "link_legs": 2,
    "link_diameter_mm": 8,
    "link_spacing_mm": 150,
    "link_fy_nmm2": 415,
    "station_id": "S1",
    "station_x_mm": 1200,
    "required_uls": ["U1", "U2"],
    "actions": [
        {
            "row_id": "A",
            "combination_id": "U1",
            "mu_knm": 91.2091777363,
            "vu_kn": 60,
            "tu_knm": 0,
        },
        {
            "row_id": "B",
            "combination_id": "U2",
            "mu_knm": -80,
            "vu_kn": -50,
            "tu_knm": 0,
        },
    ],
}


def _section(**changes):
    return beam.rectangular_section(**{**LAYOUT, **changes})


@pytest.mark.parametrize(
    "depth,area", [(502, 444.28922572498703), (494, 452.4917820341394)]
)
def test_sizing_is_a_value_only(depth, area):
    inputs = {
        "width_mm": 300,
        "depth_mm": 550,
        "effective_depth_mm": depth,
        "fck_nmm2": 25,
        "fy_nmm2": 500,
        "moment_magnitude_knm": 91.2091777363,
    }
    value = beam.required_steel(**inputs)
    assert value == design_singly_reinforced(300, depth, 550, 91.2091777363, 25, 500)
    view = summarize(value)
    assert value.area_mm2 == pytest.approx(area, abs=1e-9)
    assert view.checks[0].value == value.area_mm2 and view.checks[0].unit == "mm²"
    assert view.status == "CALCULATED" and not view.eligible
    too_large = beam.required_steel(**{**inputs, "moment_magnitude_knm": 1000})
    assert too_large.area_mm2 is None and summarize(too_large).failed_checks
    for invalid in (-50, True, float("nan")):
        with pytest.raises(beam.InputContractError):
            beam.required_steel(**{**inputs, "moment_magnitude_knm": invalid})


def test_single_layer_request_has_exact_placed_coordinates_and_link_dependency():
    request = _section()
    result = beam.check_section(request)
    # Coordinates from cover, link and the supplied bar radii, measured independently.
    explicit = request.model_dump(mode="json")
    explicit["bars"] = [
        {
            "bar_id": face[0].upper() + str(i),
            "face": face,
            "diameter_mm": diameter,
            "x_from_left_mm": x,
            "y_from_top_mm": y,
        }
        for face, diameter, y, xs in (
            ("top", 16, 50, (50, 150, 250)),
            ("bottom", 12, 502, (48, 116, 184, 252)),
        )
        for i, x in enumerate(xs, 1)
    ]
    assert beam.check_section(beam.load_section(explicit)).to_dict() == result.to_dict()
    view = summarize(result)
    assert view.eligible and view.review_required
    assert view.governing == {"sagging": "A", "hogging": "B", "shear": "A"}
    a, b = view.checks
    assert (a.row_id, a.combination_id, a.face, a.effective_depth_mm, a.shear_kn) == (
        "A",
        "U1",
        "bottom",
        502,
        60,
    )
    assert (b.face, b.value, b.unit, b.shear_kn, b.torsion_knm) == (
        "top",
        -80,
        "kN·m",
        -50,
        0,
    )
    changed = _section(link_diameter_mm=16)
    fresh = summarize(beam.check_section(changed))
    assert fresh.checks[0].effective_depth_mm == 494
    assert fresh.status == "FAIL" and not fresh.eligible
    assert "actions.A" in fresh.failed_checks
    replay = beam.check_section(
        beam.load_section(json.loads(request.model_dump_json()))
    )
    assert summarize(replay) == view
    with pytest.raises(TypeError, match="saved request"):
        summarize(result.to_dict())


def test_stale_evidence_and_missing_combinations_exclude_exactly_the_changed_input():
    q = _section()
    result = beam.check_section(q)
    for changed in (
        _section(bottom=(4, 16)),
        _section(current_analysis_revision="R3"),
        _section(reinforcement_revision="C2"),
        _section(required_uls=["U1", "U2", "U3"]),
        _section(actions=[{**LAYOUT["actions"][0], "vu_kn": 80}, LAYOUT["actions"][1]]),
    ):
        old = summarize(result, current_request=changed)
        assert (
            old.status == "STALE"
            and old.engineering_status == "PASS"
            and not old.eligible
        )
        assert summarize(replace(result, request=changed)).status == "STALE"
    assert summarize(
        result, current_request=_section(actions=LAYOUT["actions"][::-1])
    ).eligible
    stale = beam.check_section(_section(current_analysis_revision="R3"))
    assert summarize(stale).status == "STALE"
    for mu, status in ((70, "HOLD"), (180, "FAIL")):
        partial = _section(actions=[dict(LAYOUT["actions"][0], mu_knm=mu)])
        view = summarize(beam.check_section(partial))
        assert view.status == status and not view.eligible
        assert "combinations.U2.S1" in view.open_checks
    torque = _section(
        actions=[dict(LAYOUT["actions"][0], tu_knm=-10), LAYOUT["actions"][1]]
    )
    held = summarize(beam.check_section(torque))
    assert held.status == "HOLD" and held.checks[0].torsion_knm == -10


@pytest.mark.parametrize(
    "changes",
    [
        {"link_legs": 4},
        {"top": (1, 12)},
        {"bottom": (True, 12)},
        {"actions": [{k: v for k, v in LAYOUT["actions"][0].items() if k != "tu_knm"}]},
        {"actions": [dict(LAYOUT["actions"][0], station_id="other")]},
        {"actions": [dict(LAYOUT["actions"][0], axial_kn=150)]},
        {"required_uls": "U1"},
    ],
)
def test_simple_route_never_discards_unsupported_layouts_or_forces(changes):
    with pytest.raises(beam.InputContractError):
        _section(**changes)


@pytest.mark.parametrize("moment,face", [(9.8, "bottom"), (-9.8, "top")])
def test_local_strip_cannot_be_reused_as_a_member_check(moment, face):
    choices = []
    for pitch in (100, 125):
        section = slab.check_strip(
            bars=slab.ProvidedSlabBars(12, pitch),
            thickness_mm=150,
            clear_cover_mm=20,
            fck_n_per_mm2=20,
            fy_n_per_mm2=500,
            moment_knm_per_m=moment,
        )
        view = summarize(section)
        assert view.scope == "slab.strip.flexure" and view.checks[0].face == face
        assert view.checks[0].value == moment and view.checks[0].unit == "kN·m/m"
        if pitch == 100:
            assert "strip.strain" in view.failed_checks and view.checks[0].limit is None
        if view.eligible:
            choices.append(pitch)
        with pytest.raises(TypeError, match="Recalculate"):
            summarize(section, current_request={})
    assert choices == [125]
