"""Independent D13B targets. No application imports or saved candidate responses.

Integrate horizontal/vertical strips, solve for strain gradients directly and take
loads from the far ends of the independently frozen D03/D13 frames. Run without
arguments to regenerate the targets, or supply a concurrent_beams JSON report.
"""

from hashlib import sha256
import json
from math import copysign, hypot, pi, sqrt
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
BASIS = "6f8c19ff00edce0886039c002c7bd9363b45e19837b5809ec8af3a64e16ce42a"
SPANS = ("L1-X-2-AB", "L1-X-2-BC")
# Synthetic controls in left-cut P,V2,V3,T,M2,M3 order. No envelope.
PROBES = {
    "sag": [0, 0, 0, 0, 0, -80],
    "hog": [0, 0, 0, 0, 0, 80],
    "tension": [-100, 55, -12, 3, 9, -80],
    "compression": [100, 55, -12, 3, 9, -80],
    "reverse": [-100, -55, 12, -3, -9, 80],
    "minor_mirror": [-100, 55, 12, -3, -9, -80],
    "flexure_fail": [-100, 55, -12, 3, 9, -240],
    "v2_fail": [-10, -510, 0, 0, 0, 70],
    "v3_fail": [-10, 0, -450, 0, 0, 70],
    "links_shared": [-10, 125, 45, 0, 0, 70],
    "torque_fail": [-10, 5, 2, -55, 1, 32],
    "service_fail": [-12, -55, 5, 0.5, -4, 135],
}


def bars(key):
    xs, dia = ([50, 150, 250], 20) if key == "B1" else ([48, 116, 184, 252], 16)
    return [
        (0.5 - y / 550, 0.5 - x / 300, pi * dia**2 / 4) for y in (50, 500) for x in xs
    ]


def steel(e):
    # Deformed steel Fig 23A, tabulated stresses in MPa and plastic microstrain.
    a = b = 0
    for f, offset in zip(
        [400, 425, 450, 475, 487.5, 500], [0, 100, 300, 700, 1000, 2000], strict=True
    ):
        f /= 1.15
        z = (5 * f + offset) * 1e-6
        if abs(e) <= z:
            return copysign(b + (f - b) * (abs(e) - a) / (z - a), e)
        a, b = z, f
    return copysign(500 / 1.15, e)


def concrete(e):
    return 25 * 0.67 / 1.5 * (1 - min(1, max(0, 1 - e / 0.002)) ** 2)


def gauss(cuts):
    edges = sorted({-0.5, 0.5, *(x for x in cuts if -0.5 < x < 0.5)})
    for a, b in zip(edges, edges[1:]):
        h = (b - a) / 2
        m = (a + b) / 2
        yield m, 8 * h / 9
        for sign in (-1, 1):
            yield m + sign * sqrt(0.6) * h, 5 * h / 9


def integrate(layout, a, v, u, service):
    # q,r are dimensionless centroidal lever arms towards top and left.
    # Split at every concrete transition before quadrature in either direction.
    cc = (lambda e: max(0, e) * 25000) if service else concrete
    boundaries = [0] if service else [0, 0.002]
    n = x = y = 0.0
    splits = [(t - a - v * q) / u for t in boundaries for q in (-0.5, 0.5)] if u else []
    for r, wr in gauss(splits):
        for q, wq in gauss([(t - a - u * r) / v for t in boundaries] if v else []):
            df = cc(a + v * q + u * r) * wr * wq * 165000
            n += df
            x += df * q
            y += df * r
    for q, r, area in layout:
        e = a + v * q + u * r
        df = area * ((200000 * e if service else steel(e)) - cc(e))
        n += df
        x += df * q
        y += df * r
    return n / 1000, x * 0.00055, y * 0.0003


def solve(f, values):
    # Damped finite difference Newton. No neutral-axis depth or angular scan.
    n = len(values)
    for _ in range(32):
        residual = f(*values)
        if hypot(*residual) < 1e-9:
            return values
        h = 1e-9
        columns = [
            f(*(x + h * (i == j) for i, x in enumerate(values))) for j in range(n)
        ]
        m = [[(c[i] - v) / h for c in columns] + [-v] for i, v in enumerate(residual)]
        for k in range(n):
            j = max(range(k, n), key=lambda i: abs(m[i][k]))
            m[k], m[j] = m[j], m[k]
            m[k] = [x / m[k][k] for x in m[k]]
            for i in range(n):
                if i != k:
                    m[i] = [x - m[i][k] * y for x, y in zip(m[i], m[k], strict=True)]
        for power in range(18):
            trial = [x + m[i][-1] / 2**power for i, x in enumerate(values)]
            if hypot(*f(*trial)) < hypot(*residual):
                values = trial
                break
        else:
            break
    raise ArithmeticError((values, residual))


def wp01(layout):
    # Solve the rounded block separately. Do not equate it with integrated Fig 21.
    def block(x):
        c = 0.36 * 25 * 300 * x
        moment = c * (275 - 0.42 * x)
        for q, _, area in layout:
            e = 0.0035 * (1 - (275 - 550 * q) / x)
            force = area * (steel(e) - concrete(e))
            c += force
            moment += force * q * 550
        return c, moment / 1e6

    lo, hi = 10, 200
    for _ in range(55):
        x = (lo + hi) / 2
        if block(x)[0] < 0:
            lo = x
        else:
            hi = x
    return block(x)[1]


def strength(layout, p, x, y):
    def plane(v, u):
        return 0.0035 - (abs(v) + abs(u)) / 2

    def error(v, u):
        n, mx, my = integrate(layout, plane(v, u), v, u, False)
        return n - p, my - mx * y / x

    v, u = solve(error, [copysign(0.025, x), 0.0])
    a = plane(v, u)
    n, mx, my = integrate(layout, a, v, u, False)
    if mx * x + my * y <= 0:
        raise ArithmeticError("opposite ray")
    tension = -min(a + v * q + u * r for q, r, _ in layout)
    ratio = hypot(x, y) / hypot(mx, my)
    return dict(
        p_kn=n,
        mx_knm=mx,
        my_knm=my,
        xu_mm=0.0035 / hypot(v / 550, u / 300),
        tension_strain=tension,
        utilization=ratio,
        result="PASS" if ratio <= 1 and tension >= 0.002 + 500 / 230000 else "FAIL",
    )


def service_response(layout, p, x, y):
    def error(a, v, u):
        n, mx, my = integrate(layout, a, v, u, True)
        return n - p, mx - x, my - y

    a, v, u = solve(error, [-0.0003, copysign(0.001, x), 0])
    stresses = [200000 * (a + q * v + r * u) for q, r, _ in layout]
    peak = 25000 * max(0, a + 0.5 * (abs(u) + abs(v)))
    return dict(
        steel_mpa=stresses,
        concrete_mpa=peak,
        stress_screen=(
            "PASS" if max(map(abs, stresses)) <= 300 and peak <= 11.25 else "FAIL"
        ),
        crack_width="HOLD",
        deflection="HOLD",
        service_interaction="HOLD",
    )


def section(key, actions, service):
    layout = bars(key)
    p, v, w, t, y, m = actions
    b1, dx = (200, 250) if key == "B1" else (204, 252)
    # Split the torque equally into vertical and horizontal force couples.
    # Each pair also carries its signed direct shear, half at either wall.
    fv, fh = t * 500000 / b1, t * 500000 / 450
    flow = {
        "left": (v * 500 - fv) / 450,
        "right": (v * 500 + fv) / 450,
        "top": (w * 500 + fh) / b1,
        "bottom": (w * 500 - fh) / b1,
    }
    if service:
        return dict(flow_n_mm=flow, **service_response(layout, p, -m, y))
    v, w, t = abs(v), abs(w), abs(t)
    ve = v + 1.6 * t / 0.3
    mt = t * 5 / 3
    main = copysign(abs(m) + mt, -m)
    # No concrete contribution, one link budget. These are synthetic screens.
    direct = t * 1e6 / (b1 * 450) + 1000 * v / 1125
    floor = 1000 * ve / 500
    demand = max(floor, direct) + w * 1000 / dx
    provided = 0.87 * 415 * 50 * pi / 150
    stress = ve / 150 + w * 1000 / (550 * dx)
    return dict(
        actual=strength(layout, p, -m, y),
        equivalent=strength(layout, p, main, y),
        opposite=(
            strength(layout, p, copysign(mt - abs(m), m), y) if mt > abs(m) else None
        ),
        mt_knm=mt,
        ve_kn=ve,
        combined_stress_mpa=stress,
        link_utilization=demand / provided,
        flow_n_mm=flow,
        wall_trial="PASS" if max(map(abs, flow.values())) <= provided / 2 else "FAIL",
        web="PASS" if stress <= 3.1 else "FAIL",
        links="PASS" if demand <= provided else "FAIL",
        torsion_sides="FAIL" if t else "NOT_TRIGGERED",
        combined_code="HOLD",
    )


def expected():
    basis = (HERE / "g1-d03/basis.json").read_bytes()
    if sha256(basis).hexdigest() != BASIS:
        raise ValueError("D03 trial schedule changed")
    ref = runpy.run_path(str(HERE / "check_g1_d13_reference.py"))
    frames = ref["expected"]()["models"]
    runs = {}
    limits = {}
    for key, dia in (("B1", 20), ("B2", 16)):
        rounded = wp01(bars(key))
        limits[key] = {
            "top": rounded,
            "bottom": rounded,
            "integrated_top": strength(bars(key), 0, -80, 0)["mx_knm"],
            "integrated_bottom": strength(bars(key), 0, 80, 0)["mx_knm"],
        }
        for rev, model in frames.items():
            rows = {}
            for case, state in model["cases"].items():
                service = case[0] == "S"
                for i, member in enumerate(SPANS):
                    for station, cut in state["beams"][member].items():
                        x, *actions = cut
                        s = x + 5000 * i
                        length = min(185 + s, 10185 - s)
                        rows[f"{case}/{member}/{station}"] = dict(
                            member=member,
                            element_id=member,
                            case=case,
                            step=1,
                            factors=list(ref["CASES"][case]),
                            design_use="service" if service else "ultimate",
                            side=dict(
                                i_face="after", zero_shear="continuous", j_face="before"
                            )[station],
                            station_mm=x,
                            line_station_mm=s,
                            actions=actions,
                            available_mm=length,
                            straight="PASS" if length >= dia * 435 / 8.96 else "FAIL",
                            response=section(key, actions, service),
                        )
            runs[f"{rev}-{key}"] = dict(
                revision=int(rev[1]),
                beam_revision=key,
                local_axes=["+X", "+Z", "-Y"],
                joint_trial="FAIL" if dia == 20 else "CLEAR",
                development_mm=dia * 435 / 8.96,
                rows=rows,
                anchorage="HOLD",
                beam_status="HOLD",
                eligible=False,
            )
    probes = {
        label: section("B1", row, label == "service_fail")
        for label, row in PROBES.items()
    }
    return dict(runs=runs, wp01=limits, probes=probes, unsupported="HOLD")


def verify(report):
    errors = []

    def compare(actual, target, path):
        if isinstance(target, dict):
            if not isinstance(actual, dict) or actual.keys() != target.keys():
                raise ValueError(f"keys at {path}")
            for k, v in target.items():
                compare(actual[k], v, f"{path}/{k}")
        elif isinstance(target, list):
            if not isinstance(actual, list) or len(actual) != len(target):
                raise ValueError(path)
            for i, v in enumerate(target):
                compare(actual[i], v, f"{path}/{i}")
        elif type(target) in (int, float):
            atol = (
                1e-8
                if "/actions/" in path
                else 1e-10 if path.endswith("strain") else 1e-6
            )
            if type(actual) not in (float, int) or not abs(
                actual - target
            ) <= atol + 1e-9 * abs(target):
                raise ValueError((path, actual, target))
            errors.append(abs(actual - target))
        elif actual != target or type(actual) is not type(target):
            raise ValueError((path, actual, target))

    targets = expected()
    compare(report["results"], targets, "D13B")
    old = report["d08_row_ids"]
    if (
        old.keys() != targets["runs"]["R1-B1"]["rows"].keys()
        or len(set(old.values())) != 36
    ):
        raise ValueError("Missing original D08 rows")
    sources = runpy.run_path(str(HERE / "check_g1_d13_reference.py"))["SOURCES"]
    for name, run in targets["runs"].items():
        evidence = report["provenance"][name]
        trial = evidence["trial"]
        raw = json.dumps(trial, sort_keys=True, separators=(",", ":")).encode()
        if (
            sha256(raw).hexdigest() != evidence["trial_sha256"]
            or evidence["trace"] != "RECONCILED"
            or evidence["basis"]["source_sha256"] != sources[name[:2]][1]
            or evidence["basis"]["model_revision"] != run["revision"]
            or trial["beam_revision"] != run["beam_revision"]
            or trial["members"] != list(SPANS)
            or any(trial[k] != evidence[k] for k in ("scope_sha256", "capture_sha256"))
            or evidence["components"]
            != ["p_kn", "v2_kn", "v3_kn", "t_knm", "m2_knm", "m3_knm"]
        ):
            raise ValueError(f"Inconsistent evidence for {name}")
    return dict(
        numeric_comparisons=len(errors), max_absolute=max(errors), beam_status="HOLD"
    )


if __name__ == "__main__":
    result = (
        verify(json.loads(Path(sys.argv[1]).read_bytes()))
        if len(sys.argv) > 1
        else expected()
    )
    print(json.dumps(result, sort_keys=True, allow_nan=False))
