"""D2 frozen mechanics/physical checks, actual artifacts, and retained D3 HOLD."""

from __future__ import annotations

import csv
import json
import runpy
from dataclasses import replace
from pathlib import Path

import pytest
from pydantic import TypeAdapter

from structural_lib import beam as b
from structural_lib.codes.is456.beam.detailing import ordinary_link_anchorage_limits

ROOT = Path(__file__).resolve().parents[3]
EXAMPLE = runpy.run_path(str(ROOT / "Python/examples/physical_torsion_member.py"))
REFERENCE = json.loads(
    (ROOT / "docs/verification/library-027-torsion-physical.json").read_text(
        encoding="utf-8"
    )
)


@pytest.fixture(scope="module")
def workflow():
    return EXAMPLE["run_workflow"]()


def request_for(workflow, name, request_type):
    return TypeAdapter(request_type).validate_python(
        workflow.results[name].effective_inputs["request"]["value"]
    )


def test_frozen_primary_actions_and_signed_receiver_transfer(workflow):
    assert workflow.d2_status == "PASS"
    target = REFERENCE["expected"]
    rows = workflow.results["actions"].outputs["rows"]
    for row, expected in zip(rows, target["action_rows"], strict=True):
        assert row["object_station_mm"] == expected["station_mm"]
        for key, unit in (("v2", 1000), ("m3", 1e6), ("t", 1e6)):
            source_field = (
                "torsion_knm"
                if key == "t"
                else key + ("_kn" if key == "v2" else "_knm")
            )
            output_field = key + ("_n" if key == "v2" else "_nmm")
            assert row[output_field] / unit == pytest.approx(
                expected[source_field], abs=1e-8, rel=0
            )
        torsion = workflow.results[f"torsion-{row['object_station_mm']}"]
        assert (
            torsion.effective_inputs["action"]["value"]["source_identity"]
            == row["row_id"]
        )
    transfer = workflow.results["support_transfer"]
    assert transfer.engineering == "pass"
    assert transfer.outputs["global_equilibrium_pass"] is True
    for check in transfer.outputs["checks"]:
        assert (
            check["external_torque_knm"] == target["external_torque_reaction_each_knm"]
        )
        assert check["force_kn"] == target["vertical_reaction_each_kn"]
        assert check["receiver_moment_knm"] == pytest.approx(
            target["receiver_peak_moment_knm"], abs=1e-8
        )
        assert check["receiver_shear_kn"] == pytest.approx(
            target["receiver_peak_shear_kn"], abs=1e-8
        )
        assert [
            n["vertical_reaction_n"] / 1000
            for n in check["receiver_analysis"]["outputs"]["nodes"]
        ] == pytest.approx(target["receiver_reactions_kn"], abs=1e-8)
        for owner in ("receiver_geometry", "receiver_flexure", "receiver_shear"):
            assert check[owner]["engineering"] == "pass"


@pytest.mark.parametrize(
    ("sampled_moment_knm", "exact_peak_knm", "expected_status"),
    (
        (138.225, 138.241333333333, "pass"),
        (138.245, 138.261333333333, "fail"),
    ),
)
def test_receiver_governing_moment_is_independent_of_station_grid(
    sampled_moment_knm, exact_peak_knm, expected_status
):
    primary_load = (sampled_moment_knm - 16.875) / 1.75
    workflow = EXAMPLE["run_workflow"](
        load_n_per_mm=primary_load, torsion_eccentricity_mm=60 / primary_load
    )
    request = request_for(workflow, "support_transfer", b.TorsionSupportTransferRequest)
    for intervals in (30, 60):
        supports = tuple(
            replace(
                support,
                receiver_analysis=replace(
                    support.receiver_analysis, station_intervals=intervals
                ),
            )
            for support in request.supports
        )
        result = b.check_torsion_support_transfer(replace(request, supports=supports))
        assert result.engineering == expected_status
        checks = result.outputs["checks"]
        assert len(checks) == 2
        for check in checks:
            assert check["receiver_moment_knm"] == pytest.approx(
                exact_peak_knm, abs=1e-6, rel=0
            )
            assert check["receiver_flexure"]["engineering"] == expected_status
            stations = check["receiver_analysis"]["outputs"]["stations"]
            for station_mm, point_load_kn in (
                (1400, 1.25 * primary_load - 0.75),
                (1600, 1.25 * primary_load + 0.75),
            ):
                left, right = (row for row in stations if row["x_mm"] == station_mm)
                assert (left["side"], right["side"]) == ("left", "right")
                assert (right["v2_n"] - left["v2_n"]) / 1000 == pytest.approx(
                    -point_load_kn, abs=1e-6, rel=0
                )


@pytest.mark.parametrize("kind", ("concrete", "link_grade"))
def test_receiver_retains_unsupported_shear_and_cannot_pass(workflow, kind):
    request = request_for(workflow, "support_transfer", b.TorsionSupportTransferRequest)
    supports = tuple(
        replace(
            support,
            **(
                {
                    "receiver_section": replace(
                        support.receiver_section, concrete_strength_n_per_mm2=45
                    )
                }
                if kind == "concrete"
                else {
                    "receiver_links": replace(
                        support.receiver_links, steel_yield_strength_n_per_mm2=550
                    )
                }
            ),
        )
        for support in request.supports
    )
    result = b.check_torsion_support_transfer(replace(request, supports=supports))
    assert result.engineering == "fail"
    assert "SUPPORT.RECEIVER_STRENGTH" in {d.code for d in result.diagnostics}
    for check in result.outputs["checks"]:
        shear = check["receiver_shear"]
        assert shear["execution"] == "completed"
        assert shear["applicability"] == "not_applicable"
        assert shear["engineering"] == "not_evaluated"
        assert shear["completeness"] == "complete_for_scope"
        assert shear["diagnostics"][0]["code"] == "PROFILE.UNSUPPORTED"


def test_every_face_end_has_full_stress_direct_tension_anchorage(workflow):
    target = REFERENCE["expected"]
    anchors = [r for k, r in workflow.results.items() if k.startswith("anchorage-")]
    assert len(anchors) == 8
    for result in anchors:
        assert result.engineering == "pass"
        path = result.effective_inputs["request"]["value"]["paths"][0]
        assert path["development"]["stress_state"] == "tension"
        assert (
            path["development"]["bar_stress_n_per_mm2"]
            == target["tension_bar_stress_nmm2"]
        )
        check = result.outputs["checks"][0]
        assert check["criterion"] == "direct_development"
        assert check["required_development_length_mm"] == pytest.approx(
            target["tension_development_mm"], abs=1e-8
        )
        assert (
            check["available_straight_length_mm"]
            == target["available_direct_tension_mm"]
        )


def test_full_expected_set_and_d3_hold_survive_d2_pass(workflow):
    member = workflow.results["member"].output_as("member_design", b.MemberDesignOutput)
    assert len(member.expected_leaves) == 31
    assert sum(q.qualified for q in member.leaf_qualifications) == 28
    assert {
        q.expectation.rule_id for q in member.leaf_qualifications if not q.qualified
    } == {"crack", "deflection", "torsional_sls"}
    assert workflow.results["member"].engineering == "not_evaluated"
    assert member.qualified is False
    assert (
        workflow.results["package"].outputs["calculation_package"]["issue_state"]
        == "draft"
    )


def test_paths_hooks_and_all_exports_match_frozen_layout(workflow, tmp_path):
    target = REFERENCE["expected"]
    schedule = workflow.package_request.schedule
    assert len(schedule.paths) == target["physical_path_count"]
    hooks = workflow.results["hooks"]
    assert hooks.engineering == "pass"
    assert len(hooks.outputs["checks"]) == target["link_count"]
    for check in hooks.outputs["checks"]:
        assert check["tails_mm"] == target["actual_link_tails_mm"]
        assert check["minimum_tail_mm"] == target["ordinary_90_tail_minimum_mm"]
    for path in schedule.paths:
        expected = (
            target["link_path_length_mm"]
            if path.role is b.BarPathRole.TRANSVERSE_LINK
            else target["longitudinal_path_length_mm"]
        )
        assert path.developed_centreline_length_mm == pytest.approx(
            expected, abs=1e-8, rel=0
        )
    EXAMPLE["write_artifacts"](workflow, tmp_path)
    payload = json.loads((tmp_path / "calculation.json").read_text(encoding="utf-8"))
    report = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert payload["d2_status"] == "PASS" and payload["d3_status"] == "HOLD"
    assert "D2 PASS" in report and "D3 serviceability: HOLD" in report
    with (tmp_path / "bbs.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == len(schedule.paths)
    assert {r["issue_state"] for r in rows} == {"draft"}
    for row, path in zip(rows, schedule.paths, strict=True):
        assert row["bar_id"] == path.bar_id
        assert float(row["length_mm"]) == path.developed_centreline_length_mm
        assert row["path_result_id"] == workflow.results["paths"].result_id
        assert row["bbs_result_id"] == workflow.results["bbs"].result_id
    for q in workflow.package_request.member_result.leaf_qualifications:
        assert q.expectation.leaf_id in report
    assert workflow.results["paths"].result_id in report
    assert workflow.results["bbs"].result_id in report


def test_hook_request_rejects_malformed_closure_and_scope(workflow):
    request = request_for(workflow, "hooks", b.ClosedLinkDetailRequest)
    for invalid, field in (
        (replace(request, link=replace(request.link, closed="false")), "link.closed"),
        (replace(request, link=replace(request.link, legs_v2=2.0)), "link.legs_v2"),
        (replace(request, required_start_mm=float("nan")), "required_start_mm"),
    ):
        result = b.check_closed_link_detail(invalid)
        assert result.execution == "rejected_input"
        assert result.diagnostics[0].field_or_location == field


def test_durability_and_transfer_reject_invalid_numeric_evidence(workflow):
    durability = request_for(workflow, "durability", b.MildDurabilityRequest)
    invalid_durability = b.check_mild_durability(
        replace(durability, nominal_cover_mm=float("nan"))
    )
    assert invalid_durability.execution == "rejected_input"
    assert invalid_durability.diagnostics[0].field_or_location == "nominal_cover_mm"
    transfer = request_for(
        workflow, "support_transfer", b.TorsionSupportTransferRequest
    )
    invalid_transfer = b.check_torsion_support_transfer(
        replace(transfer, applied_torque_knm=True)
    )
    assert invalid_transfer.execution == "rejected_input"
    assert invalid_transfer.diagnostics[0].field_or_location == "applied_torque_knm"


@pytest.mark.parametrize(
    ("controls", "failed"),
    (
        ({"bar_start_mm": 0}, "anchorage-TL-left"),
        ({"hook_tail_node_mm": 112}, "hooks"),
        ({"link_pitch_mm": 125}, "hooks"),
        ({"reverse_right_couple": True}, "support_transfer"),
        ({"receiver_bar_diameter_mm": 6}, "support_transfer"),
        ({"load_n_per_mm": 100}, "flexure"),
    ),
)
def test_inadequate_physical_provision_fails_with_draft_artifacts(controls, failed):
    w = EXAMPLE["run_workflow"](**controls)
    assert w.d2_status == "FAIL"
    assert w.results[failed].engineering == "fail"
    assert w.results["package"].outputs["calculation_package"]["issue_state"] == "draft"


def test_missing_transfer_is_hold_and_cannot_shrink_expected_checks(workflow):
    w = EXAMPLE["run_workflow"](omit_checks=("support_transfer",))
    assert w.d2_status == "HOLD"
    member = w.results["member"].output_as("member_design", b.MemberDesignOutput)
    assert len(member.expected_leaves) == 31
    q = next(
        q
        for q in member.leaf_qualifications
        if q.expectation.rule_id == "support_transfer"
    )
    assert q.reason_codes == ("LEAF.MISSING",)
    req = request_for(workflow, "support_transfer", b.TorsionSupportTransferRequest)
    assert (
        b.check_torsion_support_transfer(replace(req, supports=())).engineering
        == "not_evaluated"
    )


def test_actual_longitudinal_paths_cannot_differ_from_checked_cage(workflow):
    req = request_for(workflow, "hooks", b.ClosedLinkDetailRequest)
    paths = replace(
        req.paths, paths=tuple(p for p in req.paths.paths if p.bar_id != "TL")
    )
    result = b.check_closed_link_detail(replace(req, paths=paths))
    assert result.engineering == "fail"
    assert "LINK.LONGITUDINAL_PATH_BINDING" in {d.code for d in result.diagnostics}


@pytest.mark.parametrize(
    "change",
    (
        "wrong_member",
        "wrong_nodes",
        "wrong_bars",
        "wrong_load_case",
        "missing_self_weight",
        "crossing_bar_collision",
        "missing_primary_path",
        "stale",
    ),
)
def test_receiver_and_source_are_bound_to_actual_scope(workflow, change):
    req = request_for(workflow, "support_transfer", b.TorsionSupportTransferRequest)
    support = req.supports[0]
    if change == "missing_primary_path":
        req = replace(
            req,
            primary_paths=replace(
                req.primary_paths,
                paths=tuple(p for p in req.primary_paths.paths if p.bar_id != "TL"),
            ),
        )
    elif change == "stale":
        req = replace(
            req,
            action_snapshot=replace(
                req.action_snapshot, freshness=b.FreshnessState.STALE
            ),
        )
    else:
        if change == "wrong_member":
            support = replace(
                support,
                receiver_analysis=replace(
                    support.receiver_analysis, model_id="other-member"
                ),
            )
        if change == "wrong_nodes":
            support = replace(
                support,
                receiver_analysis=replace(
                    support.receiver_analysis,
                    nodes=tuple(
                        replace(n, x_mm=n.x_mm + 1)
                        for n in support.receiver_analysis.nodes
                    ),
                ),
            )
        if change == "wrong_load_case":
            support = replace(
                support,
                receiver_analysis=replace(
                    support.receiver_analysis, load_case_id="other-case"
                ),
            )
        if change == "missing_self_weight":
            support = replace(
                support,
                receiver_analysis=replace(
                    support.receiver_analysis,
                    elements=tuple(
                        replace(e, uniform_load_n_per_mm=0)
                        for e in support.receiver_analysis.elements
                    ),
                ),
            )
        if change == "wrong_bars":
            support = replace(
                support,
                receiver_section=replace(
                    support.receiver_section,
                    bars=tuple(
                        replace(p, x_from_left_mm=1500)
                        for p in support.receiver_section.bars
                    ),
                ),
            )
        if change == "crossing_bar_collision":
            support = replace(
                support,
                receiver_section=replace(
                    support.receiver_section,
                    bars=tuple(
                        replace(p, y_from_top_mm=50 if p.face is b.Face.TOP else 350)
                        for p in support.receiver_section.bars
                    ),
                ),
            )
        req = replace(req, supports=(support, req.supports[1]))
    assert b.check_torsion_support_transfer(req).engineering != "pass"


def test_zero_torsion_retains_station_method_compatibility():
    w = EXAMPLE["run_workflow"](torsion_eccentricity_mm=0)
    assert w.d2_status == "PASS"
    for name, result in w.results.items():
        if name.startswith("torsion-"):
            assert result.provenance.method_revision_id == "is456-torsion-check-wp02-v4"


@pytest.mark.parametrize(("angle", "tail"), ((90, 64), (135, 48), (180, 32)))
def test_ordinary_link_source_limits_have_no_seismic_floor(angle, tail):
    assert ordinary_link_anchorage_limits(8, angle) == (tail, 4)


def test_mild_mix_requirements_are_actual_checks(workflow):
    req = request_for(workflow, "durability", b.MildDurabilityRequest)
    for change in (
        {"nominal_cover_mm": 19},
        {"cement_content_kg_per_m3": 299},
        {"cement_content_kg_per_m3": 451},
        {"water_cement_ratio": 0.56},
        {"concrete_grade_nmm2": 19},
    ):
        assert b.check_mild_durability(replace(req, **change)).engineering == "fail"
    assert (
        b.check_mild_durability(replace(req, exposure="severe")).applicability
        == "not_applicable"
    )
    pcc = replace(req, cement_type="portland_calcined_clay_limestone")
    failed = b.check_mild_durability(pcc)
    assert failed.engineering == "fail"
    assert (
        failed.outputs["maximum_water_cement_ratio"]
        == REFERENCE["expected"]["mild_pcc_limestone_water_cement_maximum_ratio"]
    )
    assert (
        b.check_mild_durability(replace(pcc, water_cement_ratio=0.50)).engineering
        == "pass"
    )
    assert (
        b.check_mild_durability(replace(req, cement_type="unknown")).applicability
        == "not_applicable"
    )


def test_opposite_torsion_sign_has_balanced_same_orientation_support_couples():
    workflow = EXAMPLE["run_workflow"](torsion_eccentricity_mm=-50)
    assert workflow.d2_status == "PASS"
    transfer = workflow.results["support_transfer"]
    assert transfer.outputs["global_equilibrium_pass"] is True
    assert [c["external_torque_knm"] for c in transfer.outputs["checks"]] == [1.5, 1.5]


def test_true_combined_peak_and_crossing_clearance_are_checked(workflow):
    target = REFERENCE["expected"]
    peak = max(
        result.outputs["primary_equivalent_moment_knm"]
        for name, result in workflow.results.items()
        if name.startswith("torsion-")
    )
    assert peak == pytest.approx(
        target["governing_equivalent_moment_knm"], abs=1e-8, rel=0
    )
    assert peak > 37.5
    for check in workflow.results["support_transfer"].outputs["checks"]:
        assert check["receiver_bar_crossing_pass"] is True
        assert check["minimum_receiver_primary_bar_clearance_mm"] == pytest.approx(
            target["minimum_receiver_primary_crossing_clearance_mm"], abs=1e-8, rel=0
        )
        assert check["primary_path_result_id"] == workflow.results["paths"].result_id


@pytest.mark.parametrize("index", [0, -1])
@pytest.mark.parametrize("change", ["reverse", "span", "minor", "stale"])
def test_signed_concurrent_end_actions_bind_the_same_support(workflow, index, change):
    request = request_for(workflow, "support_transfer", b.TorsionSupportTransferRequest)
    raw = TypeAdapter(b.RawActionSnapshot).validate_python(
        workflow.results["actions"].effective_inputs["snapshot"]["value"]
    )
    rows = list(raw.rows)
    changes = {
        "reverse": {"v2": -rows[index].v2},
        "span": {"physical_span_id": "other"},
        "minor": {"v3": 1000},
        "stale": {"t": rows[index].t + 1},
    }
    rows[index] = replace(rows[index], **changes[change])
    snapshot = b.normalize_action_snapshot(replace(raw, rows=tuple(rows)))
    assert snapshot.engineering == "pass"
    if change == "stale":
        snapshot = replace(snapshot, result_id=request.action_snapshot.result_id)
    out = b.check_torsion_support_transfer(replace(request, action_snapshot=snapshot))
    if change == "reverse":
        assert out.engineering == "fail"
        assert out.diagnostics[0].code == "SUPPORT.COUPLE_EQUILIBRIUM"
    else:
        assert out.engineering == "not_evaluated"
        assert out.diagnostics[0].code == (
            "SUPPORT.EVIDENCE_REQUIRED"
            if change == "stale"
            else "SUPPORT.ACTION_BINDING"
        )
