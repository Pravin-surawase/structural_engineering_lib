"""F09 · Independent SE6 strip and support cases. All displacements in mm.

Targets frozen before source edits by analytical integration and a separate
16-element solution with imposed supports. See engineering-verification.md.
"""

import json
from pathlib import Path

import pytest

from structural_lib.design.is456 import slab


def _request(panel="P3", span=3825, story="L", sustained=5.0, total=8.0):
    fixture = (
        Path(__file__).resolve().parents[3]
        / "docs/verification/library-030-serv03-b01-service.json"
    )
    data = json.loads(fixture.read_bytes())["cases"]["b01_service_history"]["request"]
    data.update(
        effective_span_mm=span,
        transverse_panel_span_mm=5000,
        analysis_revision="SE6",
        reinforcement_revision=panel,
        source_reference="SE6 conditional simple Y strip",
    )
    data["identity"].update(case_id=f"{panel}-{span}-{story}", member_id=panel)
    section = data["section"]
    n = {"P1": 33, "P3": 40}[panel]
    pitch = 5000 / n
    section.update(
        fck_nmm2=25,
        layout_width_mm=5000,
        main_pitch_mm=pitch,
        main_bars=[
            {
                "bar_id": f"Y-{idx}",
                "x_from_left_mm": (idx + 0.5) * pitch,
                "y_from_top_mm": 125,
                "diameter_mm": 10,
            }
            for idx in range(n)
        ],
    )
    for name, q in (("total", total), ("sustained", sustained)):
        data["service_loads"][name].update(
            uniform_area_load_kn_per_m2=q,
            midspan_moment_knm=q * span**2 / 8e6,
            support_shear_kn=q * span / 2000,
            analysis_revision="SE6",
            reinforcement_revision=panel,
            combination_id=name,
            action_row_id=f"{panel}-{span}-{name}",
        )
    early = {"age_days": 28, "creep_coefficient": 0, "shrinkage_strain": 0}
    history = data["history"]
    history.update(
        source_reference="SE6 prescribed cumulative effects and support movements",
        relative_humidity_percent=60,
        notional_size_mm=150,
        finishes=(
            early
            if story == "E"
            else {
                "age_days": 365,
                "creep_coefficient": 0.96,
                "shrinkage_strain": 0.00021,
            }
        ),
        assessment={
            "age_days": 18250,
            "creep_coefficient": 1.6,
            "shrinkage_strain": 0.0003,
        },
    )
    if story == "B":
        history["partition"] = early
    if story == "S":
        history.update(
            finish_added_load_kn_per_m2=1.25, finish_load_creep_at_assessment=1.1
        )
    seats = {
        "T": ((0, 0.4), (0, 2)),
        "U": ((0.2, 0.2), (1, 1)),
        "R": (
            (0.9014215472685104, 0.5698213886986775),
            (1.0355662112900579, 0.8343736125188124),
        ),
    }
    if story in seats:
        (
            history["finishes"]["support_displacements_mm"],
            history["assessment"]["support_displacements_mm"],
        ) = seats[story]
    return data


def _check(data):
    return slab.check_direct_service(slab.load_direct_service(data))


# E early, L late, B partition then finish, S split permanent load.
# U uniform, T tilted and R prescribed frame movements.
@pytest.mark.parametrize(
    "key,instant,final,post,earliest,station",
    [
        ("P1-4000-E", 14.122471602, 19.76968185, 17.399311479, 17.399311479, 2000.0),
        ("P1-4000-L", 14.122471602, 19.76968185, 13.825523565, 13.825523565, 2000.0),
        ("P1-4000-S", 14.122471602, 19.473385554, 14.098116158, 14.098116158, 2000.0),
        ("P1-4000-B", 14.122471602, 19.76968185, 13.825523565, 17.399311479, 2000.0),
        (
            "P1-4000-T",
            15.137225647,
            20.780388006,
            14.635233607,
            14.635233607,
            2048.55482,
        ),
        ("P1-4000-U", 15.122471602, 20.76968185, 14.625523565, 14.625523565, 2000.0),
        (
            "P1-4000-R",
            15.057590798,
            20.704760096,
            14.024936507,
            14.024936507,
            2003.9567,
        ),
        ("P1-3825-E", 10.751707391, 15.618783824, 13.636791343, 13.636791343, 1912.5),
        ("P1-3825-L", 10.751707391, 15.618783824, 10.546956637, 10.546956637, 1912.5),
        ("P1-3825-S", 10.751707391, 15.371034764, 10.774885773, 10.774885773, 1912.5),
        ("P1-3825-B", 10.751707391, 15.618783824, 10.546956637, 13.636791343, 1912.5),
        (
            "P1-3825-T",
            11.771089013,
            16.632369816,
            11.359703046,
            11.359703046,
            1973.45367,
        ),
        ("P1-3825-U", 11.751707391, 16.618783824, 11.346956637, 11.346956637, 1912.5),
        ("P3-4000-E", 12.413188587, 18.247648016, 15.877277645, 15.877277645, 2000.0),
        ("P3-4000-L", 12.413188587, 18.247648016, 12.172415304, 12.172415304, 2000.0),
        ("P3-4000-S", 12.413188587, 17.951351719, 12.445007897, 12.445007897, 2000.0),
        ("P3-4000-B", 12.413188587, 18.247648016, 12.172415304, 15.877277645, 2000.0),
        (
            "P3-4000-T",
            13.429974966,
            19.259282931,
            12.983463027,
            12.983463027,
            2055.24534,
        ),
        ("P3-4000-U", 13.413188587, 19.247648016, 12.972415304, 12.972415304, 2000.0),
        ("P3-4000-R", 13.348328339, 19.182735659, 12.37183713, 12.37183713, 2004.50167),
        ("P3-3825-E", 9.50743226, 14.545731978, 12.563739497, 12.563739497, 1912.5),
        ("P3-3825-L", 9.50743226, 14.545731978, 9.354048492, 9.354048492, 1912.5),
        ("P3-3825-S", 9.50743226, 14.297982918, 9.581977627, 9.581977627, 1912.5),
        ("P3-3825-B", 9.50743226, 14.545731978, 9.354048492, 12.563739497, 1912.5),
        (
            "P3-3825-T",
            10.529351965,
            15.560369595,
            10.168449217,
            10.168449217,
            1981.36761,
        ),
        ("P3-3825-U", 10.50743226, 15.545731978, 10.154048492, 10.154048492, 1912.5),
    ],
)
def test_strip_profiles(key, instant, final, post, earliest, station):
    panel, span, story = key.split("-")
    req = slab.load_direct_service(_request(panel, int(span), story))
    saved = req.model_dump_json()
    result = _check(json.loads(saved))
    assert result.request == req
    state = result.calculation["deflection"]
    assert state["initial_total_mm"] == pytest.approx(instant, abs=1e-7)
    assert state["at_assessment"]["total_deflection_mm"] == pytest.approx(
        final, abs=1e-7
    )
    assert state["after_finishes_mm"] == pytest.approx(post, abs=1e-7)
    assert state["profiles"]["after_finishes"]["station_mm"] == pytest.approx(
        station, abs=0.02
    )
    if story == "B":
        assert state["after_partition_mm"] == pytest.approx(earliest, abs=1e-7)
        assert state["governing_increment"] == "after_partition"
    assert state["final_pass"] == (final <= int(span) / 250)
    assert state["after_installation_pass"] == (earliest <= int(span) / 350)
    expected = "PASS" if key in ("P3-3825-L", "P3-3825-S") else "FAIL"
    assert state["status"] == result.engineering_status.value == expected


def test_moving_seats_are_not_curvature_or_a_difference_of_peaks():
    q = _request(story="T")
    response = _check(q)
    p = response.calculation["deflection"]["profiles"]
    assert p["at_assessment"]["chord_peak_mm"] == pytest.approx(14.54573198)
    assert p["at_assessment"]["station_mm"] == pytest.approx(1968.496014)
    assert p["after_finishes"]["peak_mm"] != pytest.approx(
        p["at_assessment"]["peak_mm"] - p["at_finishes"]["peak_mm"]
    )
    q["history"]["assessment"]["support_displacements_mm"] = (0, 60)
    endpoint = _check(q)
    assert (
        endpoint.calculation["deflection"]["profiles"]["after_finishes"]["station_mm"]
        == 3825
    )
    assert (
        endpoint.envelope.result_identity.input_hash
        != response.envelope.result_identity.input_hash
    )


@pytest.mark.parametrize(
    "sign,cracked,instant",
    [(-1, False, 3.11111110637), (0, False, 3.11111111111), (1, True, 8.18082302349)],
)
def test_reconciled_udl_governs_at_cracking(sign, cracked, instant):
    q = _request(span=4000, total=6.5625 + sign * 1e-8)
    # A rounded analysis export can straddle Mr while still reconciling.
    q["service_loads"]["total"]["midspan_moment_knm"] = 13.125 - sign * 2e-8
    calc = _check(q).calculation
    assert calc["section"]["cracked_at_assessment"] is cracked
    assert calc["deflection"]["initial_total_mm"] == pytest.approx(instant, abs=1e-7)
    assert (calc["crack"]["width_mm"] > 0) is cracked


def test_width_and_creep_use_physical_row_and_loading_age():
    q = _request("P1", 4000)
    q["crack_width_limit_mm"] = 0.2
    calc = _check(q).calculation
    assert calc["section"]["main_steel_area_mm2"] == pytest.approx(518.3627878423159)
    assert calc["crack"]["width_mm"] == pytest.approx(0.20020198854836)
    assert calc["crack"]["status"] == "FAIL"
    split = _check(_request(story="S")).calculation
    assert split["crack"]["width_mm"] == pytest.approx(0.14236400783735)
    assert split["crack"]["assessment_elastic_steel_stress_nmm2"] == pytest.approx(
        208.26662106655
    )
    held = _check(_request("P1", 4000, sustained=7))
    assert held.engineering_status.value == "HOLD"
    assert held.calculation["deflection"]["final_deflection_mm"] is None


@pytest.mark.parametrize(
    "gap",
    ["seat", "rebound", "peak", "added", "partition", "cracked_split", "continuous"],
)
def test_incomplete_or_unsupported_history_cannot_pass(gap):
    q = _request(story="T")
    h = q["history"]
    if gap == "seat":
        del h["finishes"]["support_displacements_mm"]
    elif gap == "rebound":
        h["assessment"]["support_displacements_mm"] = (0, 0.1)
    elif gap == "peak":
        h["prior_peak_load_kn_per_m2"] = 8
    elif gap == "partition":
        h["partition"] = {
            "age_days": 28,
            "creep_coefficient": 0.1,
            "shrinkage_strain": 0,
            "support_displacements_mm": [0, 0],
        }
    elif gap == "added":
        h["finish_added_load_kn_per_m2"] = 1.25
    elif gap == "cracked_split":
        q = _request(story="S", sustained=7.5)
    else:
        q["support_edges"]["x_min"] = "continuous"
    result = _check(q)
    assert result.engineering_status.value == "HOLD"
    assert result.calculation == {}
