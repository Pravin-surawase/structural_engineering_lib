"""Compare saved outputs against separately frozen evidence. Run with -I -S."""

import hashlib
import json
import math
import sys
from copy import deepcopy
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REF = ROOT / "inputs/docs/verification/g1-d03"
differences = []


def read(x):
    return json.loads(x.read_text())


def check(condition, where):
    if not condition:
        raise ValueError(where)


def same(actual, expected, where, atol=None):
    tol = atol if atol is not None else 1e-7 + 1e-9 * abs(expected)
    diff = abs(actual - expected)
    check(
        math.isfinite(actual) and math.isfinite(expected) and diff <= tol,
        f"{where} {actual} versus {expected}, tolerance {tol}",
    )
    differences.append(
        dict(
            check=where,
            actual=actual,
            expected=expected,
            absolute_error=diff,
            limit=tol,
        )
    )


def state(result, expected):
    envelope = result["envelope"]
    check(
        envelope["engineering_status"] == expected
        and envelope["qualified_review_required"],
        str(result["identity"]),
    )


def actions(r):
    a = r["request"]["actions"]
    return [a.get("pu_kn", a.get("p_kn")), a["mx_knm"], a["my_knm"]]


def floor_checks(obs, floor, ind):
    check(obs["original_floor_summary"] == floor["summary"], "floor replay")
    check(
        (obs["review_status"], obs["engineering_approval"])
        == ("QUALIFIED_REVIEW_REQUIRED", "UNREVIEWED"),
        "release boundary",
    )
    check(
        {
            m["member_id"]: m["evaluation"]["engineering_status"]
            for m in floor["members"]
        }
        == {"L2/B1": "PASS", "L2/B2": "FAIL", "L2/C1": "NOT_EVALUATED"},
        "original statuses",
    )
    members = {m["member_id"]: m for m in floor["members"]}
    b2 = members["L2/B2"]["evaluation"]["governing"]["hogging"]
    check(
        [b2["combination"], b2["station_mm"], b2["m3_nmm"], b2["v2_n"]]
        == ["ULS-G1", 200, -238000000, 128000],
        "B2 failure",
    )
    tol = ind["tolerance"]
    c = obs["controls"]
    check(
        len(c["refusals"]) == 8
        and all(
            v["status"] in {"HOLD", "BLOCKED", "BLOCKED_BY_CONSUMER"}
            for v in c["refusals"].values()
        ),
        "refusals",
    )
    for key, code in {
        "mixed_capture": "IMPORT.STALE_OR_UNMATCHED_CAPTURE",
        "missing_case": "IMPORT.REQUIRED_ROW_MISSING",
        "duplicate_row": "IMPORT.INVALID_TABLE_OR_BINDING",
        "stale_file": "FLOOR.ARTIFACT_HASH_MISMATCH",
    }.items():
        check(code in [k["code"] for k in c["refusals"][key]["issues"]], key)
    state(c["service_limit"], "HOLD")
    state(c["no_tie"], "HOLD")
    check(c["no_tie"]["calculation"]["strength"] is None, "missing tie")
    for name, status, code in [
        ("overload_no_tie", "HOLD", "COLUMN.TIE_REQUIRED"),
        ("overload_wide_tie", "FAIL", "COLUMN.TIE_SPACING"),
    ]:
        variant = c[name]
        state(variant, status)
        check(
            actions(variant) == actions(c["overload"])
            and variant["calculation"]["strength"] is None,
            name,
        )
        check([i["code"] for i in variant["envelope"]["issues"]] == [code], name)
    check(
        c["overload"]["calculation"]["cage"]["bars"]
        == c["overload_wide_tie"]["calculation"]["cage"]["bars"],
        "pitch only",
    )
    original = deepcopy(c["overload"]["request"])
    check(original["reinforcement"]["tie"]["spacing_mm"] == 150, "control pitch")
    original["reinforcement"]["tie"]["spacing_mm"] = 350
    check(
        original == c["overload_wide_tie"]["request"],
        "pitch must be the only changed variable",
    )
    original["reinforcement"].update(tie=None, cross_ties=[])
    check(
        original == c["overload_no_tie"]["request"],
        "only the tie evidence may be removed",
    )
    rows = obs["trial_column"]
    check(
        len(rows) == 3 and all(x["actual_member"] == "HOLD" for x in rows.values()),
        "actual member",
    )
    ratios = {}
    for key, e in ind["c1"].items():
        if key == "CONTROL":
            r = c["overload"]
        else:
            src = rows[key]["source"]
            check(
                src["source_row_id"].endswith(":" + str(e["line"]))
                and src["load_case_id"] == key
                and src["design_use"] == "ultimate",
                key,
            )
            r = rows[key]["result"]
            check(
                src["source_row_id"] in r["identity"]["source_reference"]
                and r["identity"]["case_id"] == key,
                key,
            )
            check(
                r["request"]["actions"]["check_station_mm"]
                == src["object_station_mm"]
                == 500,
                key,
            )
        check(actions(r) == e["inputs"], key + " signed actions")
        state(r, e["strength"])
        s = r["calculation"]["strength"]
        for field, target in [
            ("interaction_ratio", "interaction"),
            ("governing_ratio", "governing"),
        ]:
            same(s[field], e[target], f"{key} {field}", tol["interaction_ratio"])
        same(s["alpha_n"], e["alpha"], key + " exponent")
        for axis in "xy":
            for field in ("capacity_knm", "xu_mm", "axial_residual_kn"):
                same(
                    s["axes"][axis][field],
                    e["axes"][axis][field],
                    f"{key} {axis} {field}",
                    tol[field],
                )
        if key != "CONTROL":
            ratios[key] = s["governing_ratio"]
            check(
                [s["axes"][a]["compression_face"] for a in "xy"] == ["bottom", "right"],
                "signed compression faces",
            )
    service = rows["SLS-G1"]["result"]
    state(service, "PASS")
    check(
        actions(service) == ind["service_inputs"]
        and rows["SLS-G1"]["source"]["design_use"] == "service",
        "service source",
    )
    check(
        service["calculation"]["member_acceptance"] == "NOT_EVALUATED", "service scope"
    )
    for k, v in service["calculation"]["section_state"]["residual_actions"].items():
        same(v, 0, "C1 service closure " + k)
    check(max(ratios, key=ratios.get) == "ULS-G2", "governing load")
    return dict(
        native_summary=floor["summary"],
        B2_failure=b2,
        trial_ratios=ratios,
        trial_governing=max(ratios, key=ratios.get),
        service_peak_nmm2=service["calculation"]["section_state"][
            "max_concrete_compression_nmm2"
        ],
        synthetic_overload=c["overload"]["calculation"]["strength"]["governing_ratio"],
        overload_controls={
            key: dict(
                status=c[key]["envelope"]["engineering_status"],
                issues=[i["code"] for i in c[key]["envelope"]["issues"]],
                strength_reported=c[key]["calculation"]["strength"] is not None,
            )
            for key in ("overload", "overload_wide_tie", "overload_no_tie")
        },
        actual_C1="HOLD",
        actual_floor="HOLD",
        retained_failures=["L2/B2"],
    )


def column_checks(r, e, rows):
    axial_errors = []
    moment_errors = []
    xu_errors = []
    stack = r["columns"]
    check(len(stack) == 24, "Incomplete column stack")
    for sel, vectors in rows.items():
        for member in ("C-B2-B0-L1", "C-B2-L1-RF"):
            for end, offset, sgn in (("i", 0, 1), ("j", 6, -1)):
                k = "/".join((sel, member, end))
                entry = stack[k]
                out = entry["result"]
                state(out, "PASS")
                calc = out["calculation"]
                six = vectors[member][offset : offset + 6]
                cut = [sgn * f for f in six]
                check(
                    entry["input_vector"] == six
                    and entry["cut_vector"] == cut
                    and out["identity"]["case_id"] == k,
                    k,
                )
                check(
                    entry["member"] == "HOLD"
                    and calc["member_acceptance"] == "NOT_EVALUATED",
                    k + " scope",
                )
                if sel.startswith("S"):
                    check(actions(out) == cut[2:5], k + " SLS tuple")
                    for field, val in calc["section_state"]["residual_actions"].items():
                        same(val, 0, k + " closure " + field)
                    continue
                ref = e["column_stack"][sel][member]
                check(cut[3:5] == ref[end]["Mx_My_kNm"], k + " signed pair")
                same(cut[2], ref["Pu_kN"], k + " compression kN")
                rays = {ray["angle_deg"]: ray for ray in calc["rays"]}
                for angle, axis in ((0, 0), (90, 1), (180, 0), (270, 1)):
                    ray = rays[angle]
                    m = ref["Mx1_My1_kNm"][axis]
                    xu = ref["xu_x_y_mm"][axis]
                    label = f"{k} {angle} deg"
                    same(ray["capacity_knm"], m, label + " kNm")
                    same(ray["xu_mm"], xu, label + " mm")
                    same(ray["p_kn"], ref["Pu_kN"], label + " kN")
                    same(
                        ray["my_knm" if axis else "mx_knm"],
                        m if angle < 180 else -m,
                        label + " signed kNm",
                    )
                    same(
                        ray["mx_knm" if axis else "my_knm"],
                        0,
                        label + " orthogonal kNm",
                    )
                    moment_errors.append(abs(ray["capacity_knm"] - m))
                    xu_errors.append(abs(ray["xu_mm"] - xu))
                    axial_errors.append(abs(ray["p_kn"] - ref["Pu_kN"]))
    probe = r["cage_probe"]
    state(probe["no_hoop_evidence"], "HOLD")
    state(probe["trial_hoop"], "FAIL")
    check(
        all(v["calculation"]["strength"] is None for v in probe.values()),
        "trial cage leaked a verdict",
    )
    issues = probe["trial_hoop"]["envelope"]["issues"]
    check(
        {v["code"] for v in issues} == {"COLUMN.COVER", "COLUMN.TIE_ENCLOSURE"},
        "hoop diagnostic",
    )
    return dict(
        uls_ends=12,
        sls_ends=12,
        principal_ray_comparisons=len(axial_errors),
        max_abs_M_kNm=max(moment_errors),
        max_abs_xu_mm=max(xu_errors),
        max_abs_P_kN=max(axial_errors),
        member="HOLD",
        section_ratio="NOT_EVALUATED",
        trial_hoop=[v["code"] for v in issues],
    )


def load_path_checks(r, e, rows):
    strip = {}
    for key, expected in e["slab_L1-P-A1"]["revisions"].items():
        x = r["panel"][key]
        check(
            x["panel"] == "HOLD" and "Ly/Lx" in x["panel_rejection"], "preserve panel"
        )
        for f, field in [
            ("provided_mm2_m", "As_mm2_m"),
            ("demand_knm_m", "demand_kNm_m"),
            ("d_mm", "d_mm"),
        ]:
            same(x[f], expected[field], key + " " + field)
        verdict = "PASS" if x["provided_mm2_m"] >= x["required_mm2_m"] else "FAIL"
        check(verdict == expected["flexure_only"], key + " strip decision")
        strip[key] = verdict
    held = r["beam"]["beam_actions"]
    check(
        len(held) == 12
        and "pu_kn" not in r["beam"]["admitted_fields"]
        and not r["beam"]["extra_allowed"],
        "axial boundary",
    )
    for item in held:
        sel, member = item["selector"], item["span"]
        check(
            item["source_vector"] == rows[sel][member] and item["status"] == "HOLD",
            "beam identity",
        )
        same(
            item["axial_compression_kn"],
            e["beam_line"]["cuts"][sel][member]["i_face"][1],
            sel + "/" + member + " axial kN",
        )
    moments = {}
    for name, q in r["beam"]["pure_bending_trials"].items():
        benchmark = e["beam_line"]["pure_bending_only"][name]["rounded_block"]
        for face in ("top", "bottom"):
            s = q["flexural_sections"][face]["outputs"]
            same(
                s["capacity_knm"],
                benchmark["resistance_kNm"],
                name + " " + face + " kNm",
            )
            same(
                s["equilibrium_neutral_axis_depth_mm"],
                benchmark["xu_mm"],
                name + " " + face + " mm",
            )
        check(
            q["ultimate_status"] == ("PASS" if name == "B1" else "FAIL"),
            "175 kNm control",
        )
        moments[name] = dict(capacity_knm=s["capacity_knm"], trial=q["ultimate_status"])
    cut = r["joint"]
    check(
        cut["incomplete_control"]
        == {"status": "HOLD", "missing": ["C-B2-L1-RF"], "cut": None},
        "missing end",
    )
    for selector, record in cut["rows"].items():
        check(record["status"] == "HOLD" and len(record["cut"]) == 6, "joint")
        for member, end in e["joint_L1-B2"]["member_ends"].items():
            elem = record["cut"][member]
            check(
                elem["end"] == end
                and elem["element_end_vector"]
                == (
                    rows[selector][member][:6]
                    if end == "i"
                    else rows[selector][member][6:]
                ),
                "wrong joint side",
            )
    pad = r["pad"]
    for selector, raw in pad["input_reactions"].items():
        check(raw == rows[selector]["F-B2"], selector + " signed reaction")
        if selector in ("S+", "S-"):
            check(
                any(raw[3:5])
                and e["PAD-B2"]["contact"][selector]["concentric_method"]
                == "UNSUPPORTED",
                "eccentric load",
            )
    # Compare full-width demand (kN m or kN) with independent per-metre evidence.
    ref = e["PAD-B2"]["gravity_U0"]
    for axis, direction in [("X", "L"), ("Y", "B")]:
        val = pad["gravity"][axis]["flexure"]
        same(val["d_mm"], ref[axis]["d_mm"], axis + " pad depth mm")
        same(
            val["Mu_" + direction + "_kNm"] / 2.4,
            ref[axis]["demand_kNm_m"],
            axis + " kNm/m",
        )
    shear = pad["gravity"]["X"]["shear"]
    check(
        shear["governing_direction"] == "L"
        and pad["gravity"]["Y"]["shear"]["governing_direction"] == "L",
        "Check governing direction",
    )
    same(shear["Vu_kN"] / 2.4, ref["X"]["one_way_shear_kN_m"], "X kN/m")
    same(pad["punching"]["tau_v_nmm2"], ref["punching_MPa"], "punching MPa")
    return dict(
        strip_area_comparison=strip,
        slab_panel="HOLD",
        beam_pure_bending=moments,
        beam_line="HOLD",
        beam_unadmitted_concurrent_sets=len(held),
        joint="HOLD",
        joint_ends_per_case=6,
        pad="HOLD",
        pad_gravity_matched=[
            "X and Y moment demand",
            "X one-way shear demand",
            "punching stress",
        ],
        pad_unverified=[
            "Y one-way shear",
            "eccentric contact",
            "detailing",
            "approval",
        ],
    )


def working(actual, e, printed):
    # Supplementary method diagnosis only. D03 print targets stay immutable.
    # Match the explicit rectangular stress block by independently bisecting
    # neutral-axis depth instead of using the software inverse quadratic.
    lo, hi = 0.0, 0.48 * 450

    def resistance(x):
        return 0.36 * 20 * 250 * x * (450 - 0.42 * x) / 1e6

    for _ in range(70):
        mid = (lo + hi) / 2
        if resistance(mid) < 121.5:
            lo = mid
        else:
            hi = mid
    alt = dict(
        Mu_lim_kNm=resistance(0.48 * 450),
        Ast_mm2=0.36 * 20 * 250 * (lo + hi) / 2 / (0.87 * 415),
    )
    observed = {}
    for name, target in e["published_working"].items():
        decimal = Decimal(printed[name])
        half = Decimal("0.5").scaleb(decimal.as_tuple().exponent)
        check(abs(Decimal(str(target)) - decimal) <= half, name + " print comparison")
        if name == "Mu_kNm":
            continue
        same(actual[name], alt[name], name + " matched rectangular block")
        observed[name] = dict(
            printed=printed[name],
            half_unit=float(half),
            exact_printed_method=target,
            installed=actual[name],
            independent_same_block=alt[name],
            delta_vs_printed_method=actual[name] - target,
        )
    return observed


def compare(folder):
    import runpy

    independent = runpy.run_path(str(ROOT / "independent.py"))["references"]()
    check(
        independent == read(ROOT / "evidence/independent.json"),
        "changed independent targets",
    )
    o = read(folder / "observations.json")
    inputs = read(ROOT / "evidence/bindings.json")
    check(
        o["source"]["wheel_sha256"] == inputs["wheel_sha256"]
        and o["source"]["commit"] == inputs["commit"]
        and o["source"]["input_manifest_sha256"]
        == hashlib.sha256((ROOT / "evidence/bindings.json").read_bytes()).hexdigest(),
        "wrong version",
    )
    f = floor_checks(o, read(folder / "floor.json"), independent)
    r = o["reference"]
    t = read(REF / "targets.json")
    expected = t["expected"]
    rows = read(REF / "actions.json")["rows"]
    check(t["status"] == r["status"] == "HOLD", "acceptance")
    result = dict(
        source=o["source"],
        software_replay="MATCHED_FOR_COMPARED_QUANTITIES",
        engineering_approval="UNREVIEWED",
        building="HOLD",
        floor=f,
        stack=column_checks(r, expected, rows),
        trace=load_path_checks(r, expected, rows),
        printed_comparison=working(
            r["textbook"],
            expected,
            read(REF / "basis.json")["published_example"]["printed"],
        ),
    )
    for name, data in [("summary", result), ("differences", differences)]:
        (folder / (name + ".json")).write_text(
            json.dumps(data, indent=2, allow_nan=False) + "\n"
        )
    print(result["software_replay"], "G+1", result["building"])


if __name__ == "__main__":
    compare(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results")
