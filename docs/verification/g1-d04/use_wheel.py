"""Session 4. Read tagged data and call only installed public APIs. Run with -I."""

import csv
import hashlib
import importlib.metadata
import json
import sys
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path

import structural_lib
from structural_lib import api
from structural_lib.codes.is456 import flexure, slab
from structural_lib.design.is456 import beam, column
from structural_lib.services.floor_review import review_floor_v1

ROOT = Path(__file__).resolve().parent
EX = ROOT / "inputs/Python/examples"
REF = ROOT / "inputs/docs/verification"
PACKET = EX / "floor_review/etabs-paired/packet.json"
D03 = REF / "g1-d03"
SHA = "6900345792e6bec56b974db948ddd4328e67395ff1d8cf0874defdff2b93c4c9"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def binding():
    path = ROOT / "evidence/bindings.json"
    require(digest(path) == SHA, "STALE manifest")
    manifest = read(path)
    for name, sha in manifest["inputs"].items():
        require(digest(ROOT / name) == sha, "STALE " + name)
    installed = Path(structural_lib.__file__).resolve()
    require(
        sys.flags.isolated
        and sys.prefix != sys.base_prefix
        and installed.is_relative_to(Path(sys.prefix).resolve()),
        "Run outside source using venv Python -I",
    )
    require(
        structural_lib.__version__
        == importlib.metadata.version("structural-lib-is456")
        == "0.33.0",
        "Package version",
    )
    package = installed.parent
    files = {
        p.relative_to(package.parent).as_posix(): digest(p)
        for p in package.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    fingerprint = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
    require(
        len(files) == manifest["file_count"]
        and fingerprint == manifest["installed_tree_sha256"],
        "Installed package differs from the reviewed wheel",
    )
    art = read(REF / "library-0330-release-artifacts.json")["artifacts"]
    require(
        next(x for x in art if x["filename"].endswith(".whl"))["sha256"]
        == manifest["wheel_sha256"],
        "Wheel identity",
    )
    return {k: manifest[k] for k in ("wheel_sha256", "tag", "commit")} | {
        "package_files": len(files),
        "input_manifest_sha256": SHA,
    }


def select_rows(floor, trial):
    packet = read(PACKET)
    require(
        floor["intake_status"] == "ACCEPTED" and not floor["issues"], "Intake blocked"
    )
    require(
        trial["status"] == "SYNTHETIC_TRIAL_ONLY"
        and trial["packet_sha256"] == digest(PACKET),
        "STALE trial",
    )
    require(
        floor["provenance"]["current_basis"] == packet["current_basis"]
        and trial["analysis_revision"] == packet["current_basis"]["analysis_revision"],
        "STALE analysis",
    )
    members = [
        m
        for m in floor["members"]
        if m["member_id"] == trial["member_id"] and m["member_kind"] == "column"
    ]
    require(len(members) == 1, "Missing or duplicate C1")
    m = members[0]
    expected = next(e for e in packet["members"] if e["member_kind"] == "column")
    axes = m["geometry"]["local_axes"]
    require(
        axes["axis_id"] == expected["axis_id"]
        and [[axes[e][i] for i in "xyz"] for e in ("e1", "e2", "e3")]
        == [[0, 0, 1], [1, 0, 0], [0, 1, 0]],
        "Unverified axes",
    )
    require(
        m["geometry"]["section"] is None
        and m["evaluation"]["reason"] == "COLUMN_INTAKE_ONLY",
        "Changed scope",
    )
    modes = {k["combination_id"]: k["design_use"] for k in packet["combinations"]}
    rows = m["signed_actions"]
    require(
        len(rows) == len(modes) and {r["load_case_id"] for r in rows} == set(modes),
        "Missing or duplicate C1 case",
    )
    table = packet["column_table"]
    colfile = PACKET.parent / table["file"]
    require(digest(colfile) == table["sha256"], "STALE force table")
    with colfile.open(newline="") as f:
        lines = list(csv.reader(f))
    for r in rows:
        key = r["load_case_id"]
        require(
            r["design_use"] == modes[key]
            and r["concurrency"] == "static_concurrent"
            and r["model_id"] == packet["current_basis"]["model_id"]
            and r["result_epoch_id"] == table["capture_id"]
            and r["analysis_epoch_id"] == trial["analysis_revision"]
            and r["member_id"] == m["member_id"]
            and r["axis_id"] == axes["axis_id"]
            and r["object_id"] == expected["object_id"]
            and r["analysis_element_id"] == expected["analysis_element_id"]
            and r["object_station_mm"] == r["element_station_mm"] == 500,
            "C1 identity or basis",
        )
        hits = [(i, x) for i, x in enumerate(lines[3:], 4) if x[3] == key]
        require(len(hits) == 1, "Missing or duplicate CSV row")
        i, x = hits[0]
        require(
            r["source_row_id"] == f"column:{table['sha256']}:{i}"
            and x[0:3] == ["L2", "C1", "201"]
            and x[12] == "2001"
            and x[5] == x[13] == "500",
            "CSV provenance",
        )
        raw = [float(v) for v in x[6:12]]
        require(
            [r[k] for k in ("p_n", "v2_n", "v3_n", "t_nmm", "m2_nmm", "m3_nmm")]
            == [v * 1000 for v in raw[:3]] + [v * 1e6 for v in raw[3:]],
            "Signed action mismatch",
        )
    return rows


def tied(data):
    return column.check_tied_rectangular_member(
        column.load_tied_rectangular_member(data)
    ).to_dict()


def check_c1(floor, trial):
    rows = select_rows(floor, trial)
    results = {}
    col02 = read(REF / "library-029-col02-rectangular-column.json")
    for r in rows:
        key = r["load_case_id"]
        identity = dict(
            family_id="column",
            member_id="L2/C1",
            story="L2",
            case_id=key,
            source_reference=trial["label"] + " | " + r["source_row_id"],
        )
        # For these declared axes only. Convert normalized N and N mm to kN and kN m.
        p, mx, my = -r["p_n"] / 1000, r["m2_nmm"] / 1e6, -r["m3_nmm"] / 1e6
        source = trial["uls"]
        if r["design_use"] == "ultimate":
            request = dict(
                **source,
                identity=identity,
                actions=dict(
                    pu_kn=p,
                    mx_knm=mx,
                    my_knm=my,
                    check_station_mm=r["object_station_mm"],
                ),
            )
            result = tied(request)
        else:
            require(r["design_use"] == "service", "Unknown design use")
            bars = [
                dict(
                    bar_id=k,
                    x_from_left_mm=x,
                    y_from_top_mm=y,
                    diameter_mm=source["reinforcement"]["longitudinal_bar_diameter_mm"],
                    row="outer",
                )
                for k, (x, y) in col02["layouts"]["eight_bar"][
                    "bars_from_left_top_mm"
                ].items()
            ]
            section = dict(
                identity=identity,
                geometry={
                    "shape": "rectangular",
                    **{k: source["geometry"][k] for k in ("b_mm", "D_mm")},
                },
                materials=source["materials"],
                bars=bars,
            )
            result = column.check_service_section(
                column.load_service_section(
                    dict(
                        **section,
                        actions=dict(p_kn=p, mx_knm=mx, my_knm=my),
                        **trial["service"],
                    )
                )
            ).to_dict()
        results[key] = dict(
            source=r,
            trial_id=trial["label"],
            result=result,
            unassessed=[
                "V2",
                "V3",
                "T",
                "other stations",
                "actual restraints and cage",
            ],
            actual_member="HOLD",
        )
    return results


def column_rows(actions):
    # End forces on the element, global axes. Convert the j action to the i cut convention.
    for selector, members in actions["rows"].items():
        for segment in ("C-B2-B0-L1", "C-B2-L1-RF"):
            vector = members[segment]
            for end, sign, start in (("i", 1, 0), ("j", -1, 6)):
                raw = vector[start : start + 6]
                yield selector, segment, end, raw, [sign * v for v in raw]


def stack(basis, actions):
    steel = basis["sections"]["B2"]
    bars = [
        dict(
            bar_id=f"C{n}",
            x_from_left_mm=225 + x,
            y_from_top_mm=250 - y,
            diameter_mm=steel["dia_mm"],
            row="outer",
        )
        for n, (x, y) in enumerate(steel["bar_centres_xy_mm"], 1)
    ]
    geometry = dict(shape="rectangular", b_mm=450, D_mm=500)
    materials = dict(
        fck_nmm2=basis["sections"]["fck_MPa"], fy_nmm2=basis["sections"]["fy_MPa"]
    )
    rows = {}
    for case, member, end, raw, cut in column_rows(actions):
        key = "/".join((case, member, end))
        identity = dict(
            family_id="column",
            case_id=key,
            member_id=member,
            source_reference=f"{actions['analysis_id']} step 1 {steel['revision']} {key}",
        )
        data = dict(
            identity=identity, geometry=geometry, bars=bars, materials=materials
        )
        p, mx, my = cut[2:5]
        if case.startswith("U"):
            req = column.load_interaction_slice(
                dict(**data, pu_kn=p, modular_ratio=8, point_count=8)
            )
            result = column.check_interaction_slice(req)
            scope = "Fixed-P strength axes only. Mx/My retained as demand, not evaluated by this slice."
        else:
            req = column.load_service_section(
                dict(
                    **data,
                    actions=dict(p_kn=p, mx_knm=mx, my_knm=my),
                    moduli=dict(ec_nmm2=25000, es_nmm2=200000),
                    concrete_linear_limit_nmm2=10,
                )
            )
            result = column.check_service_section(req)
            scope = "Trial service equilibrium, caller-selected moduli and limit. No independent service verdict."
        rows[key] = dict(
            input_vector=raw,
            cut_vector=cut,
            result=result.to_dict(),
            scope=scope,
            member="HOLD",
        )
    return rows


def cage_probe():
    # Explicit hypothetical restraints let us isolate the dependency on a hoop.
    # These requests never supply a member verdict for D03.
    base = dict(
        identity=dict(
            family_id="column",
            case_id="C1-PROBE",
            member_id="C-B2-L1-RF",
            source_reference="Hypothetical detailing probe, single controlling cut only",
        ),
        geometry=dict(
            b_mm=450,
            D_mm=500,
            unsupported_length_mm=3200,
            braced=True,
            end_condition="HINGED_HINGED",
        ),
        materials=dict(fck_nmm2=25, fy_nmm2=500),
        reinforcement=dict(
            layout="eight_bar",
            longitudinal_bar_diameter_mm=20,
            nominal_cover_mm=35,
            bar_center_offset_mm=55,
            aggregate_size_mm=20,
            project_required_cover_mm=35,
            project_required_bend_radius_mm=15,
            detailing_basis_reference="D04 conditional probe. Declared 10 mm tie, trial cover, bend and link paths.",
            tie=None,
            cross_ties=[],
        ),
    )
    raw = read(D03 / "actions.json")["rows"]["U+"]["C-B2-L1-RF"][6:]
    base["actions"] = dict(
        pu_kn=-raw[2], mx_knm=-raw[3], my_knm=-raw[4], check_station_mm=3200
    )
    missing = tied(base)
    complete = deepcopy(base)
    complete["reinforcement"].update(
        tie=dict(
            tie_id="HOOP",
            diameter_mm=10,
            spacing_mm=150,
            internal_bend_radius_mm=15,
            closed=True,
            hook_angle_deg=135,
            hook_tail_mm=80,
        ),
        cross_ties=[
            dict(
                tie_id="XT",
                restrained_bar_ids=["M_LEFT", "M_RIGHT"],
                station_offset_mm=25,
            ),
            dict(
                tie_id="YT",
                restrained_bar_ids=["M_TOP", "M_BOTTOM"],
                station_offset_mm=50,
            ),
        ],
    )
    complete["identity"]["case_id"] = "C1-TRIAL-TIES"
    return dict(no_hoop_evidence=missing, trial_hoop=tied(complete))


def strip_and_pad(basis, actions):
    panel = basis["sections"]["L1-P-A1"]
    cases = [
        panel,
        basis["controls"]["slab_inadequate"],
        basis["controls"]["slab_changed"],
    ]
    panel_results = {}
    for case, depth in zip(cases, (125, 126, 125), strict=True):
        dia, spacing = case["bottom_mm"]
        # Independent input schedule for the specified 1 m strip. No aspect-ratio edit.
        try:
            api.design_one_way_slab_is456(
                short_effective_span_mm=4000,
                long_effective_span_mm=5000,
                thickness_mm=150,
                d_mm=depth,
                factored_area_load_kn_per_m2=12,
                fck_n_per_mm2=25,
                fy_n_per_mm2=500,
                main_bar_diameter_mm=dia,
                main_bar_spacing_mm=spacing,
                distribution_bar_diameter_mm=8,
                distribution_bar_spacing_mm=200,
            )
        except slab.SlabContractError as e:
            rejection = str(e)
        else:
            raise ValueError("Check one-way panel scope again")
        # Required area for the independent supplied 24 kN m/m action only.
        required = flexure.calculate_ast_required(1000, depth, 24, 25, 500)
        provided = slab.ProvidedSlabBars(dia, spacing).area_mm2_per_m
        require(required > 0, "Unresolved strip")
        panel_results[case["revision"]] = dict(
            panel_rejection=rejection,
            panel="HOLD",
            d_mm=depth,
            demand_knm_m=24,
            required_mm2_m=required,
            provided_mm2_m=provided,
        )
    service = {s: actions["rows"][s]["F-B2"] for s in ("S0", "S+", "S-")}
    gravity = actions["rows"]["U0"]["F-B2"]
    require(
        gravity[2] > 0 and not any(gravity[:2] + gravity[3:]),
        "No concentric gravity action",
    )
    params = dict(Pu_kN=gravity[2], L_mm=2400, B_mm=2400, a_mm=450, b_mm=500, fck=25)
    pad = dict(
        input_reactions=service | {"U0": gravity},
        gravity={},
        approval="HOLD",
        unsupported=[
            "lateral contact",
            "soil acceptance",
            "development and anchorage",
            "full footing",
        ],
        depths_mm={"X": 432, "Y": 416, "punching": 424},
    )
    for axis, depth in (("X", 432), ("Y", 416)):
        # Each call assumes a common d. Use only the named direction. Shear returns the governing direction.
        bending = api.footing_flexure(
            **params, d_mm=depth, fy=500, overall_thickness_mm=500
        )
        shear = api.footing_one_way_shear(**params, d_mm=depth)
        pad["gravity"][axis] = dict(flexure=asdict(bending), shear=asdict(shear))
    pad["punching"] = asdict(api.footing_punching_shear(**params, d_mm=424))
    return panel_results, pad


def section(bars):
    rows = [
        dict(
            bar_id=f"{face}-{i}",
            face=face,
            diameter_mm=bars["dia_mm"],
            x_from_left_mm=x,
            y_from_top_mm=y,
            layer=1,
        )
        for face, y in zip(("top", "bottom"), bars["y_from_top_mm"], strict=True)
        for i, x in enumerate(bars["x_from_left_mm"])
    ]
    return dict(
        member_id="PURE-CONTROL",
        analysis_revision="CONTROL",
        current_analysis_revision="CONTROL",
        reinforcement_revision="TRIAL",
        source_reference="pure bending in isolation",
        width_mm=300,
        depth_mm=550,
        fck_nmm2=25,
        fy_nmm2=500,
        clear_cover_mm=30,
        aggregate_size_mm=20,
        link_diameter_mm=10,
        link_spacing_mm=150,
        link_fy_nmm2=415,
        bars=rows,
        stations=[dict(station_id="mid", x_mm=2500, side="CONTINUOUS")],
        combinations=[
            dict(combination_id=k, kind="ULS", required_station_ids=["mid"])
            for k in ("positive", "negative")
        ],
        actions=[
            dict(row_id=k, combination_id=k, station_id="mid", mu_knm=v, vu_kn=0)
            for k, v in [("positive", 175), ("negative", -175)]
        ],
    )


def beam_probes(basis, actions):
    case = {}
    for name, bars in [
        ("B1", basis["sections"]["L1-X-2"]),
        ("B2", basis["controls"]["joint_changed"]),
    ]:
        q = section(bars)
        q["reinforcement_revision"] = name
        case[name] = beam.check_section(beam.load_section(q)).to_dict()
    held = []
    for selector, members in actions["rows"].items():
        for span in ("L1-X-2-AB", "L1-X-2-BC"):
            raw = members[span]
            require(raw[0] != 0, "Inspect altered beam action scope")
            held.append(
                dict(
                    selector=selector,
                    span=span,
                    source_vector=raw,
                    axial_compression_kn=raw[0],
                    status="HOLD",
                    reason="Nonzero axial action. Signed beam check has no axial field.",
                )
            )
    schema = beam.BeamSectionCheckRequestV1.model_json_schema()["$defs"][
        "BeamContinuousActionV1"
    ]
    return dict(
        beam_actions=held,
        admitted_fields=list(schema["properties"]),
        extra_allowed=schema["additionalProperties"],
        pure_bending_trials=case,
    )


def joint_cut(members):
    ends = {
        "L1-X-2-AB": "j",
        "L1-X-2-BC": "i",
        "L1-Y-B-12": "j",
        "L1-Y-B-23": "i",
        "C-B2-B0-L1": "j",
        "C-B2-L1-RF": "i",
    }
    missing = [m for m in ends if m not in members or len(members[m]) != 12]
    if missing:
        return dict(status="HOLD", missing=missing, cut=None)
    return dict(
        status="HOLD",
        missing=[],
        cut={
            m: dict(
                end=e, element_end_vector=members[m][:6] if e == "i" else members[m][6:]
            )
            for m, e in ends.items()
        },
        reason="Six element sides only. No square-column joint or ductile load/cage evidence.",
    )


def controls(floor, trial, c1):
    import shutil
    import tempfile

    refusals = {}
    for name in ("mixed_capture", "missing_case", "duplicate_row", "stale_file"):
        with tempfile.TemporaryDirectory() as tmp:
            clone = Path(tmp) / "test"
            shutil.copytree(PACKET.parent, clone)
            path = clone / "packet.json"
            meta = read(path)
            col = clone / meta["column_table"]["file"]
            lines = col.read_text().splitlines()
            if name == "mixed_capture":
                meta["column_table"]["capture_id"] = "OTHER-CAPTURE"
            elif name == "stale_file":
                col.write_text(col.read_text().replace("-500,", "-510,"))
            else:
                if name == "missing_case":
                    del lines[4]
                else:
                    lines.append(lines[3])
                col.write_text("\n".join(lines) + "\n")
                meta["column_table"]["sha256"] = digest(col)
            path.write_text(json.dumps(meta))
            record = review_floor_v1(path, profile="etabs-paired", evaluate=True)
            expected = (
                "HOLD" if name in ("missing_case", "mixed_capture") else "BLOCKED"
            )
            require(
                record["intake_status"] == expected
                and all(
                    m["evaluation"]["engineering_status"] == "NOT_EVALUATED"
                    for m in record["members"]
                ),
                "Unexpected intake " + name,
            )
            refusals[name] = dict(
                status=record["intake_status"],
                issues=record["issues"],
                summary=record["summary"],
            )
    for name in ("wrong_revision", "rotated_axes", "missing_row", "flipped_moment"):
        event = deepcopy(floor)
        other = deepcopy(trial)
        c = next(m for m in event["members"] if m["member_id"] == "L2/C1")
        if name == "wrong_revision":
            other["analysis_revision"] = "previous"
        if name == "rotated_axes":
            c["geometry"]["local_axes"]["e2"]["x"] = -1
        if name == "missing_row":
            c["signed_actions"].pop()
        if name == "flipped_moment":
            c["signed_actions"][0]["m3_nmm"] *= -1
        try:
            select_rows(event, other)
        except ValueError as e:
            refusals[name] = dict(status="BLOCKED_BY_CONSUMER", reason=str(e))
        else:
            raise ValueError("Undetected " + name)
    request = deepcopy(c1["ULS-G1"]["result"]["request"])
    request["identity"].update(
        case_id="CONTROL", source_reference="Synthetic overload only, no ETABS row"
    )
    request["actions"].update(mx_knm=-150, my_knm=-100)
    overload = tied(request)
    wide = deepcopy(request)
    wide["reinforcement"]["tie"]["spacing_mm"] = 350
    overload_wide_tie = tied(wide)
    absent = deepcopy(request)
    absent["reinforcement"].update(tie=None, cross_ties=[])
    overload_no_tie = tied(absent)
    req = deepcopy(c1["ULS-G1"]["result"]["request"])
    req["identity"].update(
        case_id="NO-TIE", source_reference="D04 missing restraint control"
    )
    req["reinforcement"].update(tie=None, cross_ties=[])
    no_tie = tied(req)
    s = deepcopy(c1["SLS-G1"]["result"]["request"])
    s["identity"].update(
        case_id="SERVICE-LIMIT", source_reference="Synthetic lower reporting limit"
    )
    s["concrete_linear_limit_nmm2"] = 5
    limit = column.check_service_section(column.load_service_section(s)).to_dict()
    return dict(
        refusals=refusals,
        overload=overload,
        overload_wide_tie=overload_wide_tie,
        overload_no_tie=overload_no_tie,
        no_tie=no_tie,
        service_limit=limit,
    )


def run(output):
    source = binding()
    floor = review_floor_v1(PACKET, profile="etabs-paired", evaluate=True)
    trial = read(ROOT / "inputs/trial-c1.json")
    c1 = check_c1(floor, trial)
    outcome = dict(
        source=source,
        review_status=floor["review_status"],
        engineering_approval=floor["engineering_approval"],
        original_floor_summary=floor["summary"],
        trial_column=c1,
        controls=controls(floor, trial, c1),
    )
    basis = read(D03 / "basis.json")
    actions = read(D03 / "actions.json")
    panel, pad = strip_and_pad(basis, actions)
    missing = deepcopy(actions["rows"]["U0"])
    del missing["C-B2-L1-RF"]
    from structural_lib.design.is13920 import joint

    outcome["reference"] = dict(
        status="HOLD",
        analysis=actions["analysis_id"],
        panel=panel,
        pad=pad,
        columns=stack(basis, actions),
        cage_probe=cage_probe(),
        beam=beam_probes(basis, actions),
        joint={
            "rows": {k: joint_cut(v) for k, v in actions["rows"].items()},
            "incomplete_control": joint_cut(missing),
            "required_fields": joint.DuctileJointRequestV1.model_json_schema()[
                "required"
            ],
        },
        textbook=dict(
            Ast_mm2=flexure.calculate_ast_required(250, 450, 121.5, 20, 415),
            Mu_lim_kNm=flexure.calculate_mu_lim(250, 450, 20, 415),
        ),
    )
    output.mkdir(parents=True, exist_ok=True)
    for name, data in [("floor", floor), ("observations", outcome)]:
        (output / (name + ".json")).write_text(
            json.dumps(data, indent=2, allow_nan=False) + "\n"
        )
    print(
        "Installed wheel replayed. Compare to the independent data before interpreting results."
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results")
