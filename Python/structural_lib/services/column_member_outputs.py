"""Project COL07 report, elevation and BBS from the same checked member."""

from __future__ import annotations

import csv
from html import escape
from io import StringIO
from math import dist
from typing import Any

from structural_lib.core.result_contract import OverallStatus
from structural_lib.services.canonical_family import (
    _artifact_status_label,
    _require_bound_family_artifact,
)
from structural_lib.services.column_member_detailing import (
    MINIMUM_SHEAR_LINK_CHECK,
    WORKFLOW,
    DetailingRequest,
    Result,
)
from structural_lib.services.column_slender_member import _slender_basis_html
from structural_lib.services.column_tied_member import rectangular_section_markup
from structural_lib.services.contracts.column_member_detailing import (
    ColumnMemberDetailingInputV1,
    PositionedColumnMemberDetailingInputV1,
    SlenderColumnMemberDetailingInputV1,
)


def _metadata(result: Result) -> tuple[DetailingRequest, str]:
    request = result.request
    if result.workflow_id != WORKFLOW or not isinstance(
        request,
        (
            ColumnMemberDetailingInputV1,
            PositionedColumnMemberDetailingInputV1,
            SlenderColumnMemberDetailingInputV1,
        ),
    ):
        raise TypeError("A COL07 member detailing result is required")
    return request, _require_bound_family_artifact(result)


def render_column_member_bbs_csv(result: Result) -> str | None:
    """Return the issued schedule, carrying the calculation and revision identity."""
    request, input_hash = _metadata(result)
    bbs = result.calculation["bbs"]
    if bbs is None or result.envelope.overall_status is not OverallStatus.PASS:
        return None
    return _schedule_csv(
        bbs["rows"],
        {
            "member_id": request.identity.member_id,
            "analysis_revision": request.basis.analysis_revision,
            "detailing_revision": request.basis.detailing_revision,
            "input_hash": input_hash,
        },
    )


def _schedule_csv(rows: list[dict[str, Any]], metadata: dict[str, str | None]) -> str:
    out = StringIO()
    fields = (
        "bar_id",
        "role",
        "diameter_mm",
        "quantity",
        "cut_length_mm",
        "total_length_mm",
        "total_weight_kg",
        "source",
    )
    writer = csv.DictWriter(out, fieldnames=[*metadata, *fields], lineterminator="\n")
    writer.writeheader()
    for row in rows:
        values = {**metadata, **row}
        writer.writerow(
            {
                key: (
                    "'" + value
                    if isinstance(value, str)
                    and value.lstrip().startswith(("=", "+", "-", "@"))
                    else value
                )
                for key, value in values.items()
            }
        )
    return out.getvalue()


def _splice_sections(
    splice: dict[str, Any], cage: dict[str, Any], width: float, depth: float
) -> str:
    """Draw the three checked transverse layouts with their real bend paths."""

    def link_markup(mark: str, link: dict[str, Any]) -> str:
        """Project either a positioned open tie or a contact return link.

        Ordinary positioned ties retain their 135-degree hooks outside a
        contact lap.  The replacement lap mark instead carries its explicit
        quarter-arc segments.  Keeping the two encodings separate here keeps
        the issued drawing faithful to the checked construction geometry.
        """
        paths: list[str] = []
        if "segments" in link:
            for segment in link["segments"]:
                x, y = segment["start_mm"]
                ex, ey = segment["end_mm"]
                centre = segment["centre_mm"]
                if centre is None:
                    command = f"L {ex:g} {ey:g}"
                else:
                    cx, cy = centre
                    radius = dist((x, y), centre)
                    sweep = int((x - cx) * (ey - cy) > (y - cy) * (ex - cx))
                    command = f"A {radius:g} {radius:g} 0 0 {sweep} {ex:g} {ey:g}"
                paths.append(f'<path d="M {x:g} {y:g} {command}"/>')
            description = f"{mark} return link"
        else:
            x, y = link["start_mm"]
            ex, ey = link["end_mm"]
            paths.append(f'<path d="M {x:g} {y:g} L {ex:g} {ey:g}"/>')
            hooks = link.get("hooks", ())
            for hook in hooks:
                cx, cy = hook["centre_mm"]
                sx, sy = hook["tangent_mm"]
                bx, by = hook["bend_end_mm"]
                tx, ty = hook["tail_end_mm"]
                radius = hook["radius_mm"]
                sweep = int((sx - cx) * (by - cy) > (sy - cy) * (bx - cx))
                paths.append(
                    f'<path d="M {sx:g} {sy:g} A {radius:g} {radius:g} 0 0 {sweep} '
                    f'{bx:g} {by:g} L {tx:g} {ty:g}"/>'
                )
            angle = hooks[0].get("sweep_deg") if hooks else None
            bend = f" {angle:g}°" if angle is not None else ""
            description = (
                f"{mark} retained ordinary{bend} cross-tie — checked hooks and tails"
            )
        return (
            f'<g data-link-mark="{escape(mark, quote=True)}" fill="none" stroke="#17706d" stroke-width="2.3">'
            f"<title>{escape(description)}</title>{''.join(paths)}</g>"
        )

    scale = 152 / max(width, depth)
    sections = []
    for label, caption, left in (
        ("lower", "Below lap", 300),
        ("overlap", "Within lap", 475),
        ("upper", "Above lap", 650),
    ):
        section = splice["sections"][label]
        hoop_width = cage["tie_centreline_width_mm"]
        hoop_depth = cage["tie_centreline_depth_mm"]
        geometry = [
            f'<rect width="{width}" height="{depth}" fill="#f3f6f8" stroke="#172b4d"/>',
            f'<rect x="{(width - hoop_width) / 2}" y="{(depth - hoop_depth) / 2}" width="{hoop_width}" height="{hoop_depth}"'
            f' rx="{splice["hoop_centreline_radius_mm"]}" fill="none" stroke="#17706d"/>',
        ]
        for mark, link in section["links"].items():
            geometry.append(link_markup(mark, link))
        for bar in section["bars"]:
            mark = escape(bar["bar_id"], quote=True)
            color = "#bd6421" if bar["bar_id"].endswith("-U") else "#172b4d"
            contact_pair = (
                ' data-contact-pair="true"'
                f' data-x-mm="{bar["x_from_left_mm"]:g}"'
                f' data-y-mm="{bar["y_from_top_mm"]:g}"'
                if label == "overlap" and bar["bar_id"].endswith(("-L", "-U"))
                else ""
            )
            geometry.append(
                f'<circle cx="{bar["x_from_left_mm"]:g}" cy="{bar["y_from_top_mm"]:g}" r="{bar["diameter_mm"] / 2:g}"'
                f' fill="{color}" data-piece-mark="{mark}"{contact_pair}><title>{mark}</title></circle>'
            )
        sections.append(
            f'<text x="{left}" y="85" font-size="11">{caption}</text>'
            f'<g data-section="{label}" transform="translate({left} 100) scale({scale})">{"".join(geometry)}</g>'
        )
    return "".join(sections)


def render_column_member_detailing_svg(result: Result) -> str | None:
    """Draw the checked section and supplied full-length reinforcement schedule.

    A held or failed two-plane screen and a minimum shear steel failure
    withhold the checked drawing.
    """
    request, input_hash = _metadata(result)
    data = result.calculation
    geometry, ends = request.geometry, request.end_detail
    length, width, depth = geometry.unsupported_length_mm, geometry.b_mm, geometry.D_mm
    status = _artifact_status_label(result)
    slender_lap_requested = bool(data.get("slender_lap_requested"))
    if status != "PASS" and (
        data.get("two_plane_shear_requested")
        or slender_lap_requested
        or any(issue.code == MINIMUM_SHEAR_LINK_CHECK for issue in result.issues)
    ):
        return None
    revisions = f"analysis {request.basis.analysis_revision} · detailing {request.basis.detailing_revision}"
    title = f"{status} · {request.identity.member_id or request.identity.case_id}"
    longitudinal = data["cage"]["bars"] if data["cage"] else data["longitudinal_bars"]
    section, _ = rectangular_section_markup(
        data["cage"], data["cross_ties"], width, depth, longitudinal_bars=longitudinal
    )
    top, bottom, left, right = 65, 480, 45, 135
    total = length + ends.start_straight_mm + ends.end_straight_mm

    def y(station: float) -> float:
        return bottom - (bottom - top) * (station + ends.start_straight_mm) / total

    body_top, body_bottom = y(length), y(0)
    projection = [
        f'<rect x="{left}" y="{body_top}" width="{right - left}" height="{body_bottom - body_top}" fill="#f3f6f8" stroke="#172b4d"/>'
    ]
    cage = data["cage"]
    splice = data.get("contact_splice")
    two_plane_rows = [
        row
        for row in data["actions"]
        if row["shear"] is not None and row["shear"]["direction"] == "xy"
    ]
    two_plane = (
        max(two_plane_rows, key=lambda row: row["shear"]["interaction_utilization"])
        if two_plane_rows
        else None
    )
    interaction_note = ""
    if two_plane is not None:
        shear = two_plane["shear"]
        interaction_note = (
            '<text x="310" y="393" font-size="11">Shared-hoop interaction</text>'
            f'<text x="310" y="410" font-size="9">{escape(shear["governing_check"])}</text>'
            f'<text x="310" y="427" font-size="11">{escape(two_plane["combination_id"])} at '
            f"{two_plane['station_mm']:g} mm · u={shear['interaction_utilization']:.4f} "
            f"/ {shear['interaction_limit']:.4f}</text>"
        )
    if splice is not None:
        corner_splice = splice.get("y_plane_setback_mm") is not None
        pieces = splice["pieces"]
        if corner_splice:
            # Paint the bars on the back face first in the front projection.
            pieces = sorted(pieces, key=lambda piece: piece["y_mm"], reverse=True)
        for piece in pieces:
            mark = escape(piece["bar_id"], quote=True)
            fraction = piece["x_mm"] / width if corner_splice else piece["y_mm"] / depth
            x = left + (right - left) * fraction
            lo, hi = piece["start_mm"], piece["end_mm"]
            color = "#bd6421" if piece["bar_id"].endswith("-U") else "#2a3d5c"
            projection.append(
                f'<line x1="{x}" x2="{x}" y1="{y(lo)}" y2="{y(hi)}" stroke="{color}" '
                f'data-piece-id="{mark}" data-start-mm="{lo:g}" data-end-mm="{hi:g}">'
                f"<title>{mark} · {lo:g} to {hi:g} mm</title></line>"
            )
    else:
        dashed = ' stroke-dasharray="3 2"' if data["laps"] else ""
        for bar in longitudinal:
            x = left + (right - left) * bar["x_from_left_mm"] / width
            projection.append(
                f'<line x1="{x}" x2="{x}" y1="{top}" y2="{bottom}" stroke="#2a3d5c"{dashed}>'
                f"<title>{escape(bar['bar_id'])} longitudinal axis</title></line>"
            )
    for series in data["transverse"]:
        for station in series["stations_mm"]:
            position = y(station)
            projection.append(
                f'<line x1="{left + 10}" x2="{right - 10}" y1="{position}" y2="{position}" stroke="#17706d" '
                f'data-bar-id="{escape(series["bar_id"], quote=True)}" data-station-mm="{station:g}">'
                f"<title>{escape(series['bar_id'])} at {station:g} mm</title></line>"
            )
    for zone in data["tie_zones"]:
        start, end = zone["start_mm"], zone["end_mm"]
        pos = (y(start) + y(end)) / 2
        projection.append(
            f'<path d="M {right + 5} {y(start)} h 5 V {y(end)} h -5" stroke="#64748b" fill="none"/>'
            f'<text x="{right + 14}" y="{pos}" font-size="10">{escape(zone["zone_id"])} @ {zone["pitch_mm"]:g} mm</text>'
        )
    for lap in data["laps"]:
        start, end = lap["start_mm"], lap["end_mm"]
        projection.append(
            f'<rect x="{left - 11}" y="{y(end)}" width="6" height="{y(start) - y(end)}" fill="#be640d">'
            f"<title>{'Contact lap' if splice else 'Proposed lap'} {escape(lap['lap_id'])} · {start:g} to {end:g} mm</title></rect>"
        )
    if slender_lap_requested:
        boundaries = sorted(
            {
                0.0,
                length,
                *(
                    point
                    for lap in data["laps"]
                    for point in (lap["start_mm"], lap["end_mm"])
                ),
            }
        )
        for station in boundaries:
            position = y(station)
            projection.append(
                f'<path d="M {left - 16:g} {position:g} h 9" stroke="#bd6421" '
                f'data-marker="lap-boundary" data-station-mm="{station:g}">'
                f"<title>Member/lap boundary at {station:g} mm</title></path>"
            )
    scale = 170 / max(width, depth)
    if splice is not None:
        section_markup = _splice_sections(splice, cage, width, depth)
        splice_note = (
            f'<text x="310" y="353" font-size="11">{splice["end_mm"] - splice["start_mm"]:g} mm contact lap'
            f" · {len(splice['lap_stations_mm'])} overlap links</text>"
            '<text x="310" y="372" font-size="11" fill="#bd6421">Orange bars are upper splice pieces</text>'
        )
        if corner_splice:
            splice_note += (
                '<text x="40" y="500" font-size="10">Front elevation · x across width</text>'
                '<text x="310" y="391" font-size="11">The section cuts show the partner offset along the side faces.</text>'
            )
        elif "transverse_level_clear_mm" in splice:
            splice_note += '<text x="40" y="500" font-size="10">Side elevation · y across depth</text>'
        view_width = 840
    else:
        section_markup = (
            f'<text x="310" y="85" font-size="11">{width:g} × {depth:g} mm section</text>'
            f'<g transform="translate(310 100) scale({scale})">'
            f'<rect width="{width}" height="{depth}" fill="#f3f6f8" stroke="#172b4d"/>{"".join(section)}</g>'
        )
        splice_note = (
            '<text x="310" y="353" font-size="11">Dashed axes show proposed splice scope</text>'
            if data["laps"]
            else ""
        )
        view_width = 560
    governing_note = ""
    governing_section = data.get("governing_section")
    if (
        isinstance(request, SlenderColumnMemberDetailingInputV1)
        and governing_section is not None
    ):
        section_governor = governing_section.get("section") or {}
        layout = section_governor.get("governing_layout", "declared")
        phase = section_governor.get("physical_phase") or section_governor.get(
            "governing_check"
        )
        station_id = governing_section.get("station_id")
        station = governing_section.get("station_mm")
        location = station_id or (
            f"{station:g} mm" if station is not None else "supplied station"
        )
        phase_text = f" · {escape(str(phase))}" if phase else ""
        ratio = section_governor.get(
            "utilization", section_governor.get("governing_ratio")
        )
        ratio_text = f" · u={ratio:.4f}" if ratio is not None else ""
        governing_note = (
            f'<text x="310" y="446" font-size="10">Governing section · '
            f"{escape(str(location))}{phase_text} · {escape(str(layout))}{ratio_text}</text>"
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {view_width} 520" role="img" aria-labelledby="member-title">'
        f'<title id="member-title">{escape(title)}</title>'
        f"<desc>Input {input_hash}. {escape(revisions)}. Projections of the supplied schedule.</desc>"
        f'<text x="25" y="25" font-size="16" font-family="sans-serif">{escape(title)}</text>'
        f'<text x="25" y="44" font-size="11" font-family="sans-serif">{escape(revisions)}</text>'
        f'<g font-family="sans-serif">{section_markup}</g>'
        f'<g font-family="sans-serif">{"".join(projection)}</g>'
        f'<text x="310" y="296" font-size="11">Clear member length {length:g} mm</text>'
        f'<text x="310" y="315" font-size="11">Straight projections {ends.start_straight_mm:g} / {ends.end_straight_mm:g} mm</text>'
        f'<text x="310" y="334" font-size="11">{len(data["hoop_stations_mm"])} hoop levels</text>'
        f"{splice_note}{interaction_note}{governing_note}</svg>"
    )


def render_column_member_detailing_html(result: Result) -> str:
    """Report the signed demands, independent checks and checked schedule."""
    request, input_hash = _metadata(result)
    data = result.calculation
    status = _artifact_status_label(result)
    splice = data.get("contact_splice")
    mixed_splice = splice is not None and "transverse_level_clear_mm" in splice
    show_layouts = splice is not None or bool(data.get("slender_lap_requested"))
    two_plane_requested = bool(data.get("two_plane_shear_requested"))
    slender_lap_requested = bool(data.get("slender_lap_requested"))
    two_plane_gate_reasons = [
        f"{check['code']}: {check['message']}"
        for check in data["checks"]
        if check["status"] in {"HOLD", "FAIL"}
        and (
            check["code"].startswith("COLUMN.TWO_PLANE")
            or check["code"]
            in {"COLUMN.COMBINED_SHEAR", "COLUMN.MEMBER_BASIS_REQUIRED"}
        )
    ]

    def two_plane_shear_text(shear: dict[str, Any]) -> str:
        """Render the bounded shared-hoop screen without recalculating it."""
        rows = []
        for plane in shear["planes"]:
            direction = escape(plane["direction"])
            rows.append(
                f"component {direction} · V={plane['demand_kn']:g} kN / capacity {plane['capacity_kn']:.2f} kN · "
                f"Vc/Vus {plane['vc_kn']:.2f}/{plane['vus_kn']:.2f} kN · u={plane['utilization']:.4f} · "
                f"d={plane['d_mm']:g} mm · pitch {plane['pitch_mm']:g}/{plane['pitch_limit_mm']:g} mm · "
                f"A<sub>sv</sub> {plane['effective_hoop_area_mm2']:g} mm² · "
                f"crushing stress {plane['concrete_crushing_stress_nmm2']:g} N/mm²"
            )
        interaction = shear["interaction_utilization"]
        interaction_text = (
            f"u={interaction:.4f} / {shear['interaction_limit']:.4f}."
            if interaction is not None
            else "Interaction withheld because a link pitch check failed."
        )
        return (
            f"<td>{escape(shear['status'])} · xy<br><small>Shared hoop interaction · "
            f"{escape(shear['governing_check'])} · basis {escape(shear['interaction_basis'])} · "
            f"{interaction_text}</small></td>"
            f"<td colspan='4'><small>{'<br>'.join(rows)}</small></td>"
        )

    def phase_summary(section: dict[str, Any] | None) -> str:
        """Name every applicable physical section layout and its checked axes."""
        if section is None:
            return "—"
        layouts = section.get("splice_layouts", {})
        if not layouts:
            return "—"
        parts = []
        for label, layout in layouts.items():
            axes = layout.get("axes", {})
            axes_text = (
                ", ".join(name.replace("_", " ") for name in axes) or "axes unavailable"
            )
            ratio = layout.get("governing_ratio")
            ratio_text = f" · {ratio:.4f}" if ratio is not None else ""
            direct = layout.get("direct_ratio")
            contour = layout.get("contour_ratio")
            comparison = (
                f" · direct/contour {direct:.4f}/{contour:.4f}"
                if direct is not None and contour is not None
                else ""
            )
            layout_phase = layout.get("physical_phase") or layout.get("phase")
            phase_text = f" · {escape(str(layout_phase))}" if layout_phase else ""
            layout_status = (
                "HOLD" if ratio is None else "PASS" if ratio <= 1 else "FAIL"
            )
            parts.append(
                f"{escape(label)}{phase_text} · {layout_status}{ratio_text}{comparison}"
                f" <small>({escape(axes_text)})</small>"
            )
        governing = section.get("governing_layout")
        suffix = f"<br>Governing layout · {escape(governing)}" if governing else ""
        return "<br>".join(parts) + suffix

    action_rows = []
    for row in data["actions"]:
        a = row["action"]
        section = row["section"]
        section_status = section["status"] if section else "—"
        if section and "strength_status" in section:
            ratio = section["utilization"]
            ratio_text = "" if ratio is None else f" · {ratio:.5f}"
            section_status += (
                f"<br>Strength {section['strength_status']}{ratio_text}"
                f"<br>Restraint {section['restraint_status']}"
            )
            if section.get("governing_check"):
                section_status += f"<br>{escape(section['governing_check'])}"
        section_hash = section["input_hash"] if section else ""
        shear = row["shear"]
        if shear is None:
            if two_plane_requested and a["vx_kn"] and a["vy_kn"]:
                reasons = "; ".join(escape(reason) for reason in two_plane_gate_reasons)
                shear_text = (
                    "<td colspan='5'>Unavailable — requested two-plane shared-hoop screen. "
                    f"Gate reasons: {reasons or 'screen was not admitted.'}</td>"
                )
            else:
                shear_text = "<td colspan='5'>Unavailable</td>"
        elif shear.get("direction") == "xy":
            shear_text = two_plane_shear_text(shear)
        else:
            shear_text = (
                f"<td>{shear['status']} · {shear['direction']}</td><td>{shear['pitch_mm']:g}</td>"
                f"<td>{shear['d_mm']:.6g}</td><td>{shear['vc_kn']:.2f} / {shear['vus_kn']:.2f}</td><td>{shear['utilization']:.4f}</td>"
            )
        phase = f"<td>{phase_summary(section)}</td>" if show_layouts else ""
        station_id = row.get("station_id")
        station_text = (
            f"{row['station_mm']:g} <small>({escape(str(station_id))})</small>"
            if station_id
            else f"{row['station_mm']:g}"
        )
        action_rows.append(
            f"<tr><td>{escape(row['combination_id'])}</td><td>{station_text}</td>"
            f"<td>{a['pu_kn']:g} / {a['mx_knm']:g} / {a['my_knm']:g}</td>"
            f"<td>{a['vx_kn']:g} / {a['vy_kn']:g}</td>"
            f'<td title="{section_hash}">{section_status}</td><td>{escape(row.get("zone_id", "—"))}</td>'
            f"{phase}{shear_text}</tr>"
        )
    checks = "".join(
        f"<tr><td>{escape(c['code'])}</td><td>{escape(c['path'])}</td><td>{c['status']}</td>"
        f"<td>{escape(c['message'])}<br><small>{escape(c['source_reference'])}</small></td></tr>"
        for c in data["checks"]
    )
    bbs = data["bbs"]
    if bbs is None or result.envelope.overall_status is not OverallStatus.PASS:
        schedule = "<p>BBS withheld while a mandatory check is held or failed.</p>"
    else:
        rows = "".join(
            f"<tr><td>{escape(row['bar_id'])}</td><td>{row['diameter_mm']:g}</td>"
            f"<td>{row['quantity']}</td><td>{row['cut_length_mm']:g}</td><td>{row['total_weight_kg']:.3f}</td></tr>"
            for row in bbs["rows"]
        )
        schedule = (
            f"<p>{bbs['quantity']} pieces · {bbs['total_length_mm'] / 1000:.3f} m · {bbs['total_weight_kg']:.3f} kg.</p>"
            "<table><thead><tr><th>Mark</th><th>Ø (mm)</th><th>Quantity</th><th>Cut (mm)</th><th>Mass (kg)</th>"
            f"</tr></thead><tbody>{rows}</tbody></table>"
        )
    lap_table = ""
    if data["laps"]:
        lap_rows = []
        for lap in data["laps"]:
            required = lap["required_mm"]
            required_text = f"{required:.2f}" if required is not None else "HOLD"
            lap_rows.append(
                f"<tr><td>{escape(lap['lap_id'])}</td><td>{escape(', '.join(lap['bar_ids']))}</td>"
                f"<td>{lap['start_mm']:g}–{lap['end_mm']:g}</td><td>{lap['provided_mm']:g}</td>"
                f"<td>{required_text}</td></tr>"
            )
        lap_table = (
            "<h2>Compression laps</h2><table><thead><tr><th>Lap</th><th>Bars</th>"
            "<th>Stations (mm)</th><th>Overlap (mm)</th><th>Required (mm)</th>"
            f"</tr></thead><tbody>{''.join(lap_rows)}</tbody></table>"
        )
    splice_details = ""
    if splice is not None:
        distances = ", ".join(
            f"{value:g}" for value in splice["end_support_distances_mm"]
        )
        splice_details = (
            f"<p>Unrelated longitudinal clearance {splice['minimum_unrelated_bar_clear_mm']:.2f} mm. "
            f"Minimum link-to-bar clearance {splice['minimum_link_clear_mm']:.2f} mm. "
            f"End support distances {distances or 'unresolved'} mm.</p>"
        )
        if splice.get("corner_level_clear_mm") is not None:
            splice_details += (
                f"<p>Supplemental corner link level clearance {splice['corner_level_clear_mm']:.2f} mm. "
                f"End face cover after adding corner links {splice['corner_end_cover_mm']:.2f} mm.</p>"
            )
        if splice.get("transverse_level_clear_mm") is not None:
            splice_details += (
                f"<p>Minimum transverse-level clearance {splice['transverse_level_clear_mm']:.2f} mm. "
                f"End-face link cover {splice['transverse_end_cover_mm']:.2f} mm.</p>"
            )
    governing = data["governing_shear"]
    governing_text = (
        f"<p>Governing supplied shear: {escape(governing['combination_id'])} at "
        f"{governing['station_mm']:g} mm, utilization {governing['shear']['utilization']:.4f}.</p>"
        if governing
        else ""
    )
    if governing and governing["shear"].get("governing_check"):
        governing_text += f"<p>{escape(governing['shear']['governing_check'])}.</p>"
    governing_section = data.get("governing_section")
    governing_section_detail = (
        governing_section.get("section", {}) if governing_section else {}
    )
    governing_section_ratio = governing_section_detail.get(
        "utilization", governing_section_detail.get("governing_ratio")
    )
    if governing_section_ratio is None:
        layout = governing_section_detail.get("governing_layout")
        governing_section_ratio = (
            governing_section_detail.get("splice_layouts", {})
            .get(layout, {})
            .get("governing_ratio")
            if layout
            else None
        )
    governing_section_text = (
        f"<p>Governing supplied section: {escape(governing_section['combination_id'])} at "
        f"{governing_section['station_mm']:g} mm"
        f"{' (' + escape(str(governing_section['station_id'])) + ')' if governing_section.get('station_id') else ''}, "
        f"{escape(governing_section_detail.get('governing_layout', 'declared'))} "
        f"layout, utilization {governing_section_ratio:.4f}.</p>"
        if governing_section and governing_section_ratio is not None
        else ""
    )
    slender_basis = ""
    if isinstance(request, SlenderColumnMemberDetailingInputV1):
        provenance = request.basis.action_source_reference or "not declared"
        slender_basis = f"<p>Action source {escape(provenance)} · Current revision {escape(request.basis.current_analysis_revision)}</p>"
        if data["slender_member"]:
            slender_basis += _slender_basis_html(data["slender_member"]["calculation"])
        if slender_lap_requested:
            continuity = request.basis.lap_action_continuity_reference or "not declared"
            slender_basis += f"<p>Compression evidence over the whole overlap · {escape(continuity)}</p>"
        if governing_section_detail.get("governing_check"):
            governing_section_text += f"<p>Controlling check {escape(governing_section_detail['governing_check'])}</p>"
    end_governor = ""
    if mixed_splice:
        lengths = next(
            check["required_by_diameter_mm"]
            for check in data["checks"]
            if check["code"] == "COLUMN.END_DEVELOPMENT"
        )
        diameter = max(lengths, key=lengths.__getitem__)
        end_governor = f"The Ø{diameter:g} bars govern end development. "
    phase_header = "<th>Section layouts and axes</th>" if show_layouts else ""
    limits = "".join(f"<li>{escape(item)}</li>" for item in result.limitations)
    end_length = data["end_required_mm"]
    lap_length = data["lap_required_mm"]
    end_text = f"{end_length:.2f} mm" if end_length is not None else "unavailable"
    lap_text = f"{lap_length:.2f} mm" if lap_length is not None else "unavailable"
    geometry = request.geometry
    length_label = (
        "Member length"
        if isinstance(request, SlenderColumnMemberDetailingInputV1)
        else "Unsupported length"
    )
    dimensions = f"{geometry.b_mm:g} × {geometry.D_mm:g} mm · {length_label} {geometry.unsupported_length_mm:g} mm · {escape(geometry.end_condition)}"
    assumptions = "".join(f"<li>{escape(item)}</li>" for item in result.assumptions)
    bars = data["cage"]["bars"] if data["cage"] else data["longitudinal_bars"]
    bar_info = "".join(
        f"<li>{escape(bar['bar_id'])} · Ø{bar['diameter_mm']:g} mm · x {bar['x_from_left_mm']:g} mm · y {bar['y_from_top_mm']:g} mm</li>"
        for bar in bars
    )
    drawing = render_column_member_detailing_svg(result)
    drawing_text = (
        drawing
        or "<p>Checked drawing withheld while mandatory member checks are held or failed.</p>"
    )
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>Column member detailing</title>'
        "<style>body{font:16px system-ui;margin:2rem;max-width:80rem}table{border-collapse:collapse}"
        "td,th{padding:.35rem;border:1px solid #d0d8df;text-align:left}svg{width:min(100%,40rem);display:block}</style>"
        f"<h1>Column member detailing · {status}</h1><p>Member {escape(request.identity.member_id or request.identity.case_id)}. Qualified review required.</p>"
        f"<p>Analysis revision {escape(request.basis.analysis_revision)} · detailing revision {escape(request.basis.detailing_revision)}.</p>"
        f"<p>Input <code>{input_hash}</code>.</p>"
        f"{drawing_text}<h2>Declared section centres from left and top</h2><ul>{bar_info}</ul>"
        f"<p>{dimensions}</p><p>Straight end development required {end_text}. "
        f"Provided {request.end_detail.start_straight_mm:g} mm at the start and "
        f"{request.end_detail.end_straight_mm:g} mm at the end. "
        f"{end_governor}Base compression lap requirement {lap_text}.</p>"
        f"{slender_basis}{governing_text}{governing_section_text}<h2>Supplied concurrent actions</h2><table><thead><tr>"
        "<th>Combination</th><th>Station (mm)</th><th>Pu / Mx / My (kN / kNm / kNm)</th><th>Vx / Vy (kN)</th>"
        f"<th>Section</th><th>Zone</th>{phase_header}<th>Shear</th><th>Pitch (mm)</th><th>d (mm)</th><th>Vc / Vus (kN)</th><th>Utilization</th>"
        f"</tr></thead><tbody>{''.join(action_rows)}</tbody></table>"
        f"{lap_table}{splice_details}<h2>Bar bending schedule</h2>{schedule}<h2>Checks</h2>"
        f"<table><thead><tr><th>Code</th><th>Input</th><th>Status</th><th>Basis</th></tr></thead><tbody>{checks}</tbody></table>"
        f"<h2>Scope</h2><ul>{assumptions}{limits}</ul></html>"
    )
