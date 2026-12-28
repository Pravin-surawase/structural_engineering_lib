"""Compose the admitted six- and eight-bar tied rectangular member checks."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, replace
from html import escape
from typing import Any, Literal

from structural_lib.codes.is456.column._strain_compatibility import (
    COLUMN_SECTION_METHOD,
)
from structural_lib.codes.is456.column.four_corner import (
    FourCornerCage,
    RectangularBarLayout,
    evaluate_rectangular_restraint,
    minimum_hoop_room_check,
    perimeter_cover_check,
    resolve_rectangular_bars,
)
from structural_lib.codes.is456.column.midpoint_ties import (
    MidpointCrossTie,
    check_midpoint_ties,
)
from structural_lib.codes.is456.column.positioned import positioned_member_strength
from structural_lib.core.result_contract import EngineeringStatus, StructuralIssueV1
from structural_lib.services.canonical_family import (
    CanonicalFamilyResultV1,
    _require_bound_family_artifact,
    canonical_family_result,
    require_request_type,
)
from structural_lib.services.column_member import _short_rectangular_profile
from structural_lib.services.column_member import (
    combined_column_status as combined_column_status,
)
from structural_lib.services.contracts.column_member import (
    FourCornerColumnGeometryV1,
    RectangularColumnActionsV1,
    RectangularColumnCageV1,
    TiedRectangularColumnInputV1,
)
from structural_lib.services.contracts.common import _validate_copied_input

_WORKFLOW = "is456.column.tied-rectangular-member-check/v1"
_STRENGTH_SOURCE = "IS 456:2000 Cl. 25.4, 38.1, 39.1, 39.5 and 39.6"
_MIDPOINT_AXES: dict[str, tuple[Literal["x", "y"], ...]] = {
    "eight_bar": ("x", "y"),
    "six_bar_omit_x_face_midpoints": ("y",),
    "six_bar_omit_y_face_midpoints": ("x",),
}


def resolve_tied_rectangular_layout(
    *, b_mm: float, D_mm: float, steel: RectangularColumnCageV1
) -> RectangularBarLayout:
    """Resolve the same longitudinal bars for strength and service checks."""
    return resolve_rectangular_bars(
        b_mm=b_mm,
        D_mm=D_mm,
        bar_diameter_mm=steel.longitudinal_bar_diameter_mm,
        bar_center_offset_mm=steel.bar_center_offset_mm,
        midpoint_axes=_MIDPOINT_AXES[steel.layout],
        aggregate_size_mm=steel.aggregate_size_mm,
    )


def evaluate_tied_rectangular_cage(
    *,
    b_mm: float,
    D_mm: float,
    steel: RectangularColumnCageV1,
    record: Callable[..., None],
) -> tuple[RectangularBarLayout, FourCornerCage | None, tuple[dict[str, Any], ...]]:
    """Evaluate the actual tied cage independently of its axial action."""
    layout = resolve_tied_rectangular_layout(b_mm=b_mm, D_mm=D_mm, steel=steel)
    cage = None
    paths: tuple[dict[str, Any], ...] = ()
    tie = steel.tie
    if tie is None:
        record(
            "COLUMN.TIE_REQUIRED",
            EngineeringStatus.HOLD,
            "reinforcement.tie",
            "The perimeter tie and its shared open cross-tie schedule are required.",
        )
    else:
        cage = evaluate_rectangular_restraint(
            b_mm=b_mm,
            D_mm=D_mm,
            layout=layout,
            nominal_cover_mm=steel.nominal_cover_mm,
            project_required_cover_mm=steel.project_required_cover_mm,
            project_required_bend_radius_mm=steel.project_required_bend_radius_mm,
            tie_diameter_mm=tie.diameter_mm,
            tie_spacing_mm=tie.spacing_mm,
            tie_internal_bend_radius_mm=tie.internal_bend_radius_mm,
            tie_closed=tie.closed,
            tie_hook_angle_deg=tie.hook_angle_deg,
            tie_hook_tail_mm=tie.hook_tail_mm,
        )

    section_checks = (
        cage.checks
        if cage is not None
        else (
            *layout.checks,
            minimum_hoop_room_check(
                steel.bar_center_offset_mm - steel.longitudinal_bar_diameter_mm / 2,
                steel.nominal_cover_mm,
                steel.longitudinal_bar_diameter_mm,
            ),
            perimeter_cover_check(
                steel.nominal_cover_mm,
                steel.project_required_cover_mm,
                steel.longitudinal_bar_diameter_mm,
            ),
        )
    )
    for check in section_checks:
        record(
            check.code,
            EngineeringStatus.PASS if check.passed else EngineeringStatus.FAIL,
            (
                "reinforcement.bar_center_offset_mm"
                if check.code == "COLUMN.PERIMETER_RESTRAINT_INSET"
                else "reinforcement"
            ),
            check.code.removeprefix("COLUMN.").replace("_", " ").lower(),
            actual=check.actual,
            limit=check.limit,
            source_reference=check.source_reference,
        )
    if (
        tie is not None
        and cage is not None
        and all(check.passed for check in cage.checks)
    ):
        restraint = check_midpoint_ties(
            cage=cage,
            b_mm=b_mm,
            D_mm=D_mm,
            nominal_cover_mm=steel.nominal_cover_mm,
            tie_id=tie.tie_id,
            diameter_mm=tie.diameter_mm,
            pitch_mm=tie.spacing_mm,
            bend_radius_mm=tie.internal_bend_radius_mm,
            hook_angle_deg=tie.hook_angle_deg,
            hook_tail_mm=tie.hook_tail_mm,
            cross_ties=tuple(
                MidpointCrossTie(
                    item.tie_id, item.restrained_bar_ids, item.station_offset_mm
                )
                for item in steel.cross_ties
            ),
        )
        paths = tuple(asdict(path) for path in restraint.paths)
        for check in restraint.checks:
            record(
                check.code,
                EngineeringStatus.PASS if check.passed else EngineeringStatus.FAIL,
                "reinforcement.cross_ties",
                check.code.removeprefix("COLUMN.").replace("_", " ").lower(),
                actual=check.actual,
                limit=check.limit,
                source_reference=check.source_reference,
            )
        if restraint.missing_pairs:
            record(
                "COLUMN.MIDPOINT_TIE_REQUIRED",
                EngineeringStatus.HOLD,
                "reinforcement.cross_ties",
                "Each retained face-midpoint pair requires its own open cross-tie.",
                missing_pairs=restraint.missing_pairs,
            )
    return layout, cage, paths


def check_tied_rectangular_member(
    request: TiedRectangularColumnInputV1,
) -> CanonicalFamilyResultV1[dict[str, Any]]:
    """Check the supplied signed load pair and fully identified cage."""
    require_request_type(request, TiedRectangularColumnInputV1)
    request = _validate_copied_input(TiedRectangularColumnInputV1, request)
    geometry, actions = request.geometry, request.actions
    steel, materials = request.reinforcement, request.materials
    checks: list[dict[str, Any]] = []
    issues: list[StructuralIssueV1] = []

    def record(
        code: str, status: EngineeringStatus, path: str, message: str, **values: Any
    ) -> None:
        checks.append(
            {"code": code, "status": status, "path": path, "message": message, **values}
        )
        if status is not EngineeringStatus.PASS:
            issues.append(StructuralIssueV1(code, path, message))

    le, column_profile = _short_rectangular_profile(
        geometry, materials.fck_nmm2, record
    )
    profile_status = combined_column_status(*(item["status"] for item in checks))
    calculation: dict[str, Any] = {
        "scope": "Short braced tied rectangle at one supplied station",
        "layout": steel.layout,
        "check_station_mm": actions.check_station_mm,
        "effective_length_mm": le,
        "cage": None,
        "cross_ties": (),
        "strength": None,
        "checks": checks,
    }
    first_detail = len(checks)
    layout, cage, paths = evaluate_tied_rectangular_cage(
        b_mm=geometry.b_mm, D_mm=geometry.D_mm, steel=steel, record=record
    )
    calculation["cage"] = asdict(cage) if cage is not None else None
    if cage is not None and steel.tie is not None:
        calculation["cage"]["tie_centreline_bend_radius_mm"] = (
            steel.tie.internal_bend_radius_mm + steel.tie.diameter_mm / 2
        )
    calculation["cross_ties"] = paths
    calculation["longitudinal_bars"] = tuple(asdict(bar) for bar in layout.bars)
    restraint_status = combined_column_status(
        *(item["status"] for item in checks[first_detail:])
    )
    strength_status = EngineeringStatus.HOLD
    if column_profile and materials.fck_nmm2 <= 60 and layout.strength_supported:
        strength = positioned_member_strength(
            b_mm=geometry.b_mm,
            D_mm=geometry.D_mm,
            unsupported_length_mm=geometry.unsupported_length_mm,
            pu_kn=actions.pu_kn,
            mx_knm=actions.mx_knm,
            my_knm=actions.my_knm,
            fck_nmm2=materials.fck_nmm2,
            fy_nmm2=materials.fy_nmm2,
            cage=layout,
        )
        calculation["strength"] = asdict(strength)
        if actions.pu_kn >= strength.puz_kn:
            strength_status = EngineeringStatus.FAIL
            record(
                "COLUMN.AXIAL_LIMIT",
                strength_status,
                "actions.pu_kn",
                "The compression reaches or exceeds the Cl. 39.6 axial limit.",
                actual=actions.pu_kn,
                limit=strength.puz_kn,
                source_reference=_STRENGTH_SOURCE,
            )
        elif strength.governing_ratio is None:
            record(
                "COLUMN.PM_BASIS",
                EngineeringStatus.HOLD,
                "actions",
                "The supplied compression did not give a converged partial-compression capacity on both axes.",
                source_reference=_STRENGTH_SOURCE,
            )
        else:
            strength_status = (
                EngineeringStatus.PASS
                if strength.governing_ratio <= 1
                else EngineeringStatus.FAIL
            )
            record(
                "COLUMN.PM_STRENGTH",
                strength_status,
                "actions",
                "The supplied pair and separate minimum-eccentricity checks must pass.",
                actual=strength.governing_ratio,
                limit=1,
                governing_basis=strength.governing_basis,
                source_reference=_STRENGTH_SOURCE,
            )

    strength_status = combined_column_status(profile_status, strength_status)
    calculation["strength_status"] = strength_status
    calculation["restraint_status"] = restraint_status
    status = combined_column_status(
        strength_status, *(item["status"] for item in checks)
    )
    result = canonical_family_result(
        request,
        calculation,
        workflow_id=_WORKFLOW,
        bind_artifact=True,
        engineering_status=status,
        assumptions=(
            "Positive Mx compresses the top face and positive My compresses the left face.",
            "Open midpoint links repeat with the perimeter tie pitch and share its diameter, bend and hook schedule.",
            "The supplied project cover and bend reference apply to this station.",
        ),
        limitations=(
            "This station checks compression and signed moments. Use the member detailing check for shear and tie zones.",
            "Section strength uses the declared longitudinal bars. Member acceptance also requires valid restraint.",
            "Covers the three symmetric equal-bar layouts and partial-compression strength at one station.",
            "The section schematic identifies restraint paths. Joint and splice detailing, fabrication lengths and member-wide scheduling require separate evidence.",
            "Slender and seismic members, general P–M–M and automatic design require separate checks.",
        ),
        provenance=(
            COLUMN_SECTION_METHOD,
            _STRENGTH_SOURCE,
            "IS 456:2000 Cl. 26.2.2.4(b), 26.3.2, 26.4 and 26.5.3.2(b)(2) Fig. 9",
        ),
    )
    return replace(result, envelope=replace(result.envelope, issues=tuple(issues)))


def render_tied_rectangular_member_html(
    result: CanonicalFamilyResultV1[dict[str, Any]],
) -> str:
    """Render a result-bound section schematic and the actual check statuses."""
    if result.workflow_id != _WORKFLOW or not isinstance(
        result.request, TiedRectangularColumnInputV1
    ):
        raise TypeError("A tied rectangular column member result is required")

    return _render_rectangular_section(
        result, result.request.geometry, result.request.actions
    )


def rectangular_section_markup(
    cage: dict[str, Any] | None,
    cross_ties: tuple[dict[str, Any], ...] | list[dict[str, Any]],
    width: float,
    depth: float,
    *,
    longitudinal_bars: tuple[dict[str, Any], ...] | list[dict[str, Any]] = (),
) -> tuple[list[str], list[str]]:
    """Project the checked bars and paths to SVG and labelled bar rows."""
    section = []
    bars = []
    if cage is not None:
        tie_width = cage["tie_centreline_width_mm"]
        tie_depth = cage["tie_centreline_depth_mm"]
        if min(tie_width, tie_depth) > 0:
            bend = cage.get("tie_centreline_bend_radius_mm")
            radius = f' rx="{bend}"' if bend is not None else ""
            section.append(
                f'<rect x="{(width - tie_width) / 2}" y="{(depth - tie_depth) / 2}" '
                f'width="{tie_width}" height="{tie_depth}"{radius} fill="none" stroke="#17616b"/>'
            )
        for path in cross_ties:
            x1, y1 = path["start_mm"]
            x2, y2 = path["end_mm"]
            section.append(
                f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#17616b">'
                f"<title>{escape(path['tie_id'])}</title></line>"
            )
            for hook in path.get("hooks", ()):
                cx, cy = hook["centre_mm"]
                sx, sy = hook["tangent_mm"]
                ex, ey = hook["bend_end_mm"]
                tx, ty = hook["tail_end_mm"]
                radius = hook["radius_mm"]
                sweep = int((sx - cx) * (ey - cy) > (sy - cy) * (ex - cx))
                section.append(
                    f'<path d="M {sx} {sy} A {radius} {radius} 0 0 {sweep} '
                    f'{ex} {ey} L {tx} {ty}" fill="none" stroke="#17616b"/>'
                )
        longitudinal_bars = cage["bars"]
    for bar in longitudinal_bars:
        x, y = bar["x_from_left_mm"], bar["y_from_top_mm"]
        bar_id = escape(bar["bar_id"])
        section.append(
            f'<circle cx="{x}" cy="{y}" r="{bar["diameter_mm"] / 2}" fill="#172b4d">'
            f"<title>{bar_id}</title></circle>"
        )
        bars.append(
            f"<li>{bar_id} · Ø{bar['diameter_mm']:g} mm · x {x:g} mm · y {y:g} mm</li>"
        )
    return section, bars


def _render_rectangular_section(
    result: CanonicalFamilyResultV1[dict[str, Any]],
    geometry: FourCornerColumnGeometryV1,
    actions: RectangularColumnActionsV1,
    *,
    capacity_keys: tuple[str, str] = ("x", "y"),
) -> str:
    """Render either checked local section without recalculating the result."""
    input_hash = _require_bound_family_artifact(result)
    payload = result.to_dict()
    calculation = payload["calculation"]
    width, depth = geometry.b_mm, geometry.D_mm
    status = result.envelope.overall_status.value
    heading = (
        "Engineering status"
        if status == result.engineering_status.value
        else "Overall status"
    )
    cage = calculation["cage"]
    section, bars = rectangular_section_markup(
        cage,
        calculation["cross_ties"],
        width,
        depth,
        longitudinal_bars=calculation.get("longitudinal_bars", ()),
    )

    rows = "".join(
        f"<tr><td>{escape(check['code'])}</td><td>{escape(check['status'])}</td>"
        f"<td>{escape(str(check.get('actual','')))}</td><td>{escape(str(check.get('limit','')))}</td>"
        f"<td>{escape(check['message'])}</td></tr>"
        for check in calculation["checks"]
    )
    tie_rows = "".join(
        f"<li>{escape(tie['tie_id'])} · {escape(', '.join(tie['restrained_bar_ids']))}"
        f" · axial offset {tie['station_offset_mm']:g} mm</li>"
        for tie in calculation["cross_ties"]
    )
    limits = "".join(f"<li>{escape(limit)}</li>" for limit in result.limitations)
    sources = "".join(f"<li>{escape(source)}</li>" for source in result.provenance)
    strength = calculation["strength"]
    strength_html = "<p>Strength check unavailable.</p>"
    if strength is not None and strength["governing_ratio"] is not None:
        strength_html = (
            f"<p>Mx capacity {strength['axes'][capacity_keys[0]]['capacity_knm']:.3f} kNm · "
            f"My capacity {strength['axes'][capacity_keys[1]]['capacity_knm']:.3f} kNm · "
            f"Governing ratio {strength['governing_ratio']:.5f}</p>"
        )
        if "direct_ratio" in strength:
            minima = strength["minimum_eccentricity_ratios"]
            strength_html += (
                f"<p>Signed equilibrium ratio {strength['direct_ratio']:.6f} · "
                f"Contour {strength['contour_ratio']:.6f} · Separate minima X/Y "
                f"{minima['x']:.6f} / {minima['y']:.6f}</p>"
            )
        else:
            strength_html += (
                f"<p>Contour {strength['interaction_ratio']:.6f} · Separate minima X/Y "
                f"{strength['minimum_eccentricity_ratio_x']:.6f} / {strength['minimum_eccentricity_ratio_y']:.6f}</p>"
            )
    hoop = payload["request"]["reinforcement"]["tie"]
    hoop_text = (
        f"{escape(hoop['tie_id'])} · Ø{hoop['diameter_mm']:g} mm at {hoop['spacing_mm']:g} mm"
        if hoop
        else "Missing"
    )
    title = "Tied rectangular column member check"
    page_title = "Tied rectangular column check"
    if result.workflow_id != _WORKFLOW:
        title = page_title = "Positioned rectangular column member check"
    check_status = (
        f"<p>Section strength {calculation['strength_status']} · "
        f"Local restraint {calculation['restraint_status']}</p>\n"
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{page_title}</title>
<style>body{{font:16px system-ui,sans-serif;margin:2rem;color:#162238}}
table{{border-collapse:collapse}}td,th{{border:1px solid #c4ceda;padding:.45rem}}
svg{{max-width:100%;height:auto}}code{{overflow-wrap:anywhere}}</style></head>
<body><h1>{title}</h1>
<p>Case {escape(result.identity.case_id)} · Station {actions.check_station_mm:g} mm</p>
<p>Member {escape(result.identity.member_id or "unspecified")} · {width:g} × {depth:g} mm · {escape(geometry.end_condition)}</p>
<p>Unsupported length {geometry.unsupported_length_mm:g} mm · Effective length {calculation["effective_length_mm"]:g} mm · Hoop {hoop_text}</p>
<p><strong>{heading} {status}</strong> · {result.envelope.review_status.value}</p>
{check_status}<p>Input SHA-256 <code>{input_hash}</code></p>
<p>Pu {actions.pu_kn:g} kN · Mx {actions.mx_knm:g} kNm · My {actions.my_knm:g} kNm</p>
<p>Positive Mx compresses the top and positive My compresses the left.</p>
<h2>Section and restraint schematic</h2>
<svg viewBox="0 0 {width} {depth}" width="300" role="img" aria-label="Column section and restraint paths">
<rect x="0" y="0" width="{width}" height="{depth}" fill="#f4f7fa" stroke="#172b4d"/>
{''.join(section)}</svg>
<ul>{''.join(bars)}{tie_rows}</ul>
<h2>Checks</h2><table><tr><th>Check</th><th>Status</th><th>Actual</th><th>Limit</th><th>Meaning</th></tr>{rows}</table>
<h2>Strength</h2>{strength_html}
<h2>Sources and scope</h2><ul>{sources}{limits}</ul></body></html>
"""
