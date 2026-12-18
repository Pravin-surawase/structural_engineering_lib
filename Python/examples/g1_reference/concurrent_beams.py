"""D13B development example. Both reinforcement revisions are synthetic trials."""

from __future__ import annotations

import json
import runpy
from hashlib import sha256
from math import isclose
from pathlib import Path

from structural_lib.beam.flexure import (
    FlexuralCapacityRequest,
    SectionKind,
    flexural_capacity,
)
from structural_lib.beam.reinforcement import BarPosition, Face
from structural_lib.codes.is456.beam.concurrent import (
    ThroughCage,
    screen_concurrent_section,
)
from structural_lib.services.concurrent_beams import review_concurrent_beams_v1

HERE = Path(__file__).resolve().parent
FRAME = runpy.run_path(str(HERE / "building_loads.py"))
JOINT = runpy.run_path(str(HERE / "interior_joint.py"))
MEMBERS = ["L1-X-2-AB", "L1-X-2-BC"]
LAYOUTS = {"B1": "J1-C2", "B2": "J2-C2"}
TRIAL_PINS = {
    "R1-B1": "82c5f5a71b49d11cc614ec7b848b05472152994461a893f73a53fe674790bdda",
    "R1-B2": "7421b43d4b2d76882130458b4ced7faaf7a0c2cc9b3dde99850ebe6a8f873715",
    "R2-B1": "7467b30f8f7a32400a82d869938191c8008e8c02190c507e9be2e3f0a9f12af7",
    "R2-B2": "972c7b62b4c02244dc5db4e6db089d0d9b7dbaf9dd28e6c0d39bb5295b841ee0",
}


def trial(revision, key):
    source = JOINT["joint_input"]()
    if sha256(source).hexdigest() != JOINT["JOINT_SHA256"]:
        raise ValueError("Changed D10 schedule")
    joint = json.loads(source)
    data = joint["trials"][LAYOUTS[key]]
    first, second = (data["schedules"][m] for m in MEMBERS)
    if (
        (first["end"], second["end"]) != ("j", "i")
        or first["bars_mm"] != second["bars_mm"]
        or any(
            s["revision"] != key or s["continuation"] != "straight_trial"
            for s in (first, second)
        )
    ):
        raise ValueError("Incompatible through bars")
    bars = first["bars_mm"].values()
    width = joint["beam_width_mm"]
    depth = joint["beam_depth_mm"]
    xs = sorted({r["centre_mm"][0] + width / 2 for r in bars})
    ys = sorted({r["centre_mm"][1] for r in bars})
    (dia,) = {r["diameter_mm"] for r in bars}
    if (
        len(ys) != 2
        or sum(ys) != depth
        or len(bars) != 2 * len(xs)
        or len({tuple(r["centre_mm"]) for r in bars}) != len(bars)
    ):
        raise ValueError("Not a symmetric two-row layout")
    scope, capture = FRAME["PINS"][revision]
    return FRAME["encode"](
        {
            "scope_sha256": scope,
            "capture_sha256": capture,
            "schedule_sha256": JOINT["JOINT_SHA256"],
            "members": MEMBERS,
            "beam_revision": key,
            "profile": "rectangular_M25_Fe500_straight_through_closed_Fe415",
            "width_mm": width,
            "depth_mm": depth,
            "x_mm": xs,
            "top_mm": ys[0],
            "diameter_mm": dia,
            "link_mm": 10,
            "pitch_mm": 150,
            "end_cover_mm": 40,
            "service_steel_mpa": 300,
            "service_concrete_mpa": 11.25,
        }
    )


def inputs(revision, key):
    scope, capture = FRAME["packets"](revision)
    plan, observed = FRAME["PINS"][revision]
    return {
        "capture": capture,
        "scope": scope,
        "scope_sha256": plan,
        "expected_sha256": observed,
        "trial": trial(revision, key),
        "trial_sha256": TRIAL_PINS[f"{revision}-{key}"],
    }


def d08_ids(rows):
    original = FRAME["OLD"]["review"]()["rows"]
    ids = {}
    for row in original:
        label = row["station"].replace("sagging", "zero_shear")
        name = f"{row['case_id']}/{row['member_id']}/{label}"
        current = rows[name]
        cut = row["cut"]
        if (
            name in ids
            or (row["step"], row["element_id"], row["station_side"], row["design_use"])
            != (
                current["step"],
                current["element_id"],
                current["side"],
                current["design_use"],
            )
            or not all(
                isclose(a, b, abs_tol=1e-8, rel_tol=0)
                for a, b in zip(
                    [row["station_mm"], row["line_station_mm"]]
                    + [
                        cut[k]
                        for k in ("p_kn", "v2_kn", "v3_kn", "t_knm", "m2_knm", "m3_knm")
                    ],
                    [
                        current["station_mm"],
                        current["line_station_mm"],
                        *current["actions"],
                    ],
                    strict=True,
                )
            )
        ):
            raise ValueError(f"D08 cut changed: {name}")
        ids[name] = row["row_id"]
    if ids.keys() != rows.keys() or len(set(ids.values())) != 36:
        raise ValueError("Incomplete D08 correspondence")
    return ids


def probe(cage, p, v2, v3, t, m2, m3, service=False):
    return screen_concurrent_section(
        cage,
        design_use="service" if service else "ultimate",
        p_kn=p,
        v2_kn=v2,
        v3_kn=v3,
        t_knm=t,
        m2_knm=m2,
        m3_knm=m3,
        service_steel_mpa=300,
        service_concrete_mpa=11.25,
    )


def limit(cage):
    bars = tuple(
        BarPosition(
            r.bar_id, r.diameter_mm, r.x_from_left_mm, r.y_from_top_mm, Face(r.row)
        )
        for r in cage.bars()
    )
    result = {}
    for face in (Face.TOP, Face.BOTTOM):
        calc = flexural_capacity(
            FlexuralCapacityRequest(
                "D13B",
                SectionKind.RECTANGULAR,
                cage.width_mm,
                cage.depth_mm,
                25,
                500,
                bars,
                face,
            )
        )
        result[face.value] = calc.outputs["capacity_knm"]
        limit = probe(cage, 0, 0, 0, 0, 0, 80 if face is Face.TOP else -80)
        result["integrated_" + face.value] = limit["actual"]["mx_knm"]
    return result


def review():
    joint = JOINT["review"]()["trials"]
    runs = {}
    evidence = {}
    cages = {}
    for revision in FRAME["PINS"]:
        for key, layout in LAYOUTS.items():
            item = review_concurrent_beams_v1(**inputs(revision, key))
            if item["trace"] != "RECONCILED":
                raise ValueError(item["issue"])
            name = f"{revision}-{key}"
            evidence[name] = {
                k: item.pop(k)
                for k in (
                    "scope_sha256",
                    "capture_sha256",
                    "trial_sha256",
                    "trace",
                    "basis",
                    "trial",
                    "components",
                    "selectors",
                    "station_convention",
                )
            }
            # D10 interference only. Never import a connection decision into R2.
            item["joint_trial"] = joint[layout]["straight_trial"]
            runs[name] = item
            s = evidence[name]["trial"]
            cages[key] = ThroughCage(
                s["width_mm"],
                s["depth_mm"],
                tuple(s["x_mm"]),
                s["top_mm"],
                s["diameter_mm"],
                s["link_mm"],
                s["pitch_mm"],
            )
    cage = cages["B1"]
    probes = {
        "sag": probe(cage, 0, 0, 0, 0, 0, -80),
        "hog": probe(cage, 0, 0, 0, 0, 0, 80),
        "tension": probe(cage, -100, 55, -12, 3, 9, -80),
        "compression": probe(cage, 100, 55, -12, 3, 9, -80),
        "reverse": probe(cage, -100, -55, 12, -3, -9, 80),
        "minor_mirror": probe(cage, -100, 55, 12, -3, -9, -80),
        "flexure_fail": probe(cage, -100, 55, -12, 3, 9, -240),
        "v2_fail": probe(cage, -10, -510, 0, 0, 0, 70),
        "v3_fail": probe(cage, -10, 0, -450, 0, 0, 70),
        "links_shared": probe(cage, -10, 125, 45, 0, 0, 70),
        "torque_fail": probe(cage, -10, 5, 2, -55, 1, 32),
        "service_fail": probe(cage, -12, -55, 5, 0.5, -4, 135, True),
    }
    unsupported = probe(cage, -30, 50, -20, 2, 0, 0)
    results = {
        "runs": runs,
        "wp01": {k: limit(c) for k, c in cages.items()},
        "probes": probes,
        "unsupported": unsupported["actual"]["result"],
    }
    return {
        "results": results,
        "provenance": evidence,
        "d08_row_ids": d08_ids(runs["R1-B1"]["rows"]),
        "unsupported_probe": unsupported,
    }


if __name__ == "__main__":
    print(json.dumps(review(), sort_keys=True, allow_nan=False))
