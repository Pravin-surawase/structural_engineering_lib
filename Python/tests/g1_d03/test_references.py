"""Regress D03 evidence without requiring StructLib or any external solver."""

import json
import math
from pathlib import Path

import pytest


@pytest.fixture
def reference(monkeypatch):
    folder = Path(__file__).resolve().parents[3] / "docs/verification"
    monkeypatch.syspath_prepend(str(folder.parents[1]))
    monkeypatch.syspath_prepend(str(folder))
    from docs.verification import check_g1_d03_reference

    return check_g1_d03_reference


def governing(pairs):
    peak = max(pairs.values())
    return sorted(
        key for key, val in pairs.items() if math.isclose(val, peak, abs_tol=1e-8)
    )


def test_bound_trace_and_governing_cases(reference):
    targets = reference.verify()
    assert targets["status"] == "HOLD"
    result = targets["expected"]
    expected = targets["governing"]
    beam = result["beam_line"]
    assert beam["moment_shear_only_method"] == "UNSUPPORTED"
    for key, index in (("beam_abs_moment", 6), ("beam_vertical_shear", 2)):
        values = {
            f"{case}/{span}/{station}": abs(cut[index])
            for case, spans in beam["cuts"].items()
            if case.startswith("U")
            for span, stations in spans.items()
            for station, cut in stations.items()
        }
        assert governing(values) == sorted(expected[key])
    ratios = {
        f"{case}/{segment}/{end}": row[end]["section_ratio"]
        for case, segments in result["column_stack"].items()
        for segment, row in segments.items()
        for end in "ij"
    }
    assert governing(ratios) == sorted(expected["column_section_ratio"])
    pad = result["PAD-B2"]
    pressures = {
        f"{case}/{corner}": q
        for case, row in pad["contact"].items()
        if case.startswith("S")
        for corner, q in zip(pad["corner_order"], row["corner_kPa"], strict=True)
    }
    assert governing(pressures) == sorted(expected["service_peak_pressure"])
    assert (
        max(pressures.values())
        < reference.read(reference.BASIS)["foundation"]["trial_gross_service_kPa"]
    )
    actions = reference.read(reference.ACTIONS)["rows"]
    assert governing({case: r["F-B2"][2] for case, r in actions.items()}) == [
        expected["peak_base_compression"]
    ]
    assert result["slab_L1-P-A1"]["governing"] == expected["slab_flexure"] == "U0"


def test_two_spans_have_opposite_cut_shears_and_physical_stations(reference):
    row = reference.read(reference.TARGETS)["expected"]["beam_line"]["cuts"]["U0"]
    left, right = row["L1-X-2-AB"], row["L1-X-2-BC"]
    assert left["j_face"][0] == 4775 and right["i_face"][0] == 225
    assert left["j_face"][2] == pytest.approx(-right["i_face"][2])
    assert left["j_face"][6] == pytest.approx(right["i_face"][6])
    assert left["sagging"][6] < 0 < left["j_face"][6]
    # Model changes matter. A constant-EI beam on three simple supports has
    # zero outer end moments, unlike the full rigid frame.
    end = reference.read(reference.ACTIONS)["rows"]["U0"]["L1-X-2-AB"]
    ideal = -52.5 * 5**2 / 8
    assert end[4] != 0 and -end[10] != pytest.approx(ideal)
    assert -left["j_face"][6] == pytest.approx(
        -end[10] + end[8] * 0.225 - 52.5 * 0.225**2 / 2
    )


def test_slab_revisions_include_a_failure_and_update_effective_depth(reference):
    cases = reference.read(reference.TARGETS)["expected"]["slab_L1-P-A1"]["revisions"]
    assert [cases[k]["flexure_only"] for k in ("P1", "P2", "P3")] == [
        "PASS",
        "FAIL",
        "PASS",
    ]
    assert cases["P2"]["d_mm"] == 126
    assert (
        cases["P2"]["resistance_kNm_m"]
        < 24
        < cases["P1"]["resistance_kNm_m"]
        < cases["P3"]["resistance_kNm_m"]
    )


def test_joint_collision_and_changed_cage_remain_distinct_from_approval(reference):
    result = reference.read(reference.TARGETS)["expected"]
    joint = result["joint_L1-B2"]
    assert len(joint["member_ends"]) == 6
    assert len(joint["J1"]["intersections"]) == 8
    assert joint["J1"]["interference_only"] == "FAIL"
    assert joint["J2"]["intersections"] == []
    assert joint["J2"]["joint_acceptance"] == "HOLD"
    sections = result["beam_line"]["pure_bending_only"]
    assert (
        sections["B2"]["rounded_block"]["resistance_kNm"]
        < sections["B1"]["rounded_block"]["resistance_kNm"]
    )


def test_reversal_preserves_signed_concurrent_rows_and_weight_once(reference):
    result = reference.read(reference.TARGETS)["expected"]
    stack = result["column_stack"]
    for member in stack["U+"]:
        a, b = stack["U+"][member], stack["U-"][member]
        assert a["Pu_kN"] == pytest.approx(b["Pu_kN"])
        for end in "ij":
            assert a[end]["Mx_My_kNm"] == pytest.approx(
                [-v for v in b[end]["Mx_My_kNm"]]
            )
    pad = result["PAD-B2"]["contact"]
    assert pad["S+"]["corner_kPa"] == pytest.approx(pad["S-"]["corner_kPa"][::-1])
    assert pad["S0"]["concentric_method"] == "IN_SCOPE"
    for case in ("S+", "S-", "U+", "U-"):
        assert pad[case]["concentric_method"] == "UNSUPPORTED"
    base = reference.read(reference.ACTIONS)["rows"]["S+"]["F-B2"]
    assert sum(pad["S+"]["corner_kPa"]) / 4 * 2.4**2 == pytest.approx(base[2] + 72)
    assert pad["S+"]["Mx_My_kNm"] == pytest.approx(
        [base[3] - 0.5 * base[1], base[4] + 0.5 * base[0]]
    )


@pytest.mark.parametrize(
    "alteration", ["absent_column", "reversed_sign", "different_selector"]
)
def test_corrupted_joint_or_mixed_selection_cannot_balance(reference, alteration):
    actions = reference.read(reference.ACTIONS)["rows"]
    rows = actions["U+"]
    if alteration == "absent_column":
        del rows["C-B2-L1-RF"]
    elif alteration == "reversed_sign":
        rows["L1-X-2-AB"][10] *= -1
    else:
        rows["C-B2-L1-RF"][3] = actions["U-"]["C-B2-L1-RF"][3]
    with pytest.raises(ValueError, match="Incomplete|Unbalanced"):
        reference.equilibrium(reference.read(reference.PARENT), rows, 1.2, 1.2)


@pytest.mark.parametrize(
    "field", ["analysis_id", "revision", "bar_revision", "actions"]
)
def test_reference_is_stale_after_change(reference, tmp_path, monkeypatch, field):
    name = "ACTIONS" if field == "actions" else "BASIS"
    content = reference.read(getattr(reference, name))
    if field == "bar_revision":
        content["sections"]["L1-P-A1"]["revision"] = "P2"
    elif field == "actions":
        content["rows"]["U0"]["F-B2"][2] += 1
    else:
        content[field] = "changed"
    path = tmp_path / "changed.json"
    path.write_text(json.dumps(content))
    monkeypatch.setattr(reference, name, path)
    with pytest.raises(ValueError, match="STALE"):
        reference.verify()


def test_print_precision_cannot_excuse_a_solver_difference(reference):
    basis = reference.read(reference.BASIS)
    working = reference.published_example(basis["published_example"]["printed"])
    assert working["Mu_lim_kNm"] == 139.725
    with pytest.raises(ValueError, match="published precision"):
        reference.published_example(
            dict(basis["published_example"]["printed"], Ast_mm2="895.83")
        )
    limits = basis["comparison"]["derived_in_stated_units"]
    for actual in (139.72, float("nan")):
        with pytest.raises(ValueError):
            reference.compare(working["Mu_lim_kNm"], actual, limits)
