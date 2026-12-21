# SPDX-License-Identifier: MIT
"""IS 13920 beam detailing for a clear span with continuous single rows.

The submitted IS 456 actions do not establish seismic load combinations,
plastic hinge shears, anchorage in adjoining columns or joint resistance.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from structural_lib.codes.is456.beam.detailing import (
    BarArrangement,
    BeamDetailingResult,
    BeamDetailingWithStirrupStations,
)
from structural_lib.codes.is456.beam.shear import shear_reinforcement_component_kn
from structural_lib.codes.is456.traceability import clause

from .beam import (
    BeamFaceSteel,
    calculate_confinement_spacing,
    check_face_steel,
    check_geometry,
    link_tail_mm,
)


@dataclass(frozen=True)
class DetailingIssue:
    code: str
    path: str
    message: str
    missing: bool = False


@dataclass(frozen=True)
class SeismicChecks:
    top: tuple[BeamFaceSteel, ...]
    bottom: tuple[BeamFaceSteel, ...]
    smallest_bar_mm: float
    end_length_mm: float | None
    end_pitch_limit_mm: float | None
    middle_pitch_limit_mm: float | None
    link_tail_mm: float
    link_resistance_kn: tuple[float, ...]
    issues: tuple[DetailingIssue, ...]
    standard: str = "IS 13920:2016 with Amendments 1 and 2, 6.1–6.3"
    scope: str = (
        "Detailing estimate between joint faces. Seismic capacity design, "
        "joint anchorage and construction approval remain unverified."
    )


@dataclass(kw_only=True)
class SeismicBeamDetailing(BeamDetailingWithStirrupStations):
    """The seismic basis, checks and actual stations travel with the layout."""

    seismic: SeismicChecks


def _stations(start: float, end: float, pitch: float) -> tuple[float, ...]:
    # Both boundaries are occupied. The neighbouring zone owns a shared link.
    steps = math.ceil((end - start) / pitch)
    return tuple(start + (end - start) * i / steps for i in range(steps)) + (end,)


@clause(
    "6.2.1",
    "6.2.2",
    "6.2.3",
    "6.2.4",
    "6.3.1",
    "6.3.2",
    "6.3.4",
    "6.3.5",
    standard="IS 13920",
)
def apply_seismic_detailing(
    layout: BeamDetailingResult, *, fck: float, fy: float
) -> SeismicBeamDetailing:
    """Check actual selected diameters and counts, never the sizing areas."""
    issues: list[DetailingIssue] = []
    links = layout.stirrups
    bars = layout.top_bars + layout.bottom_bars
    if not check_geometry(layout.b, layout.D)[0] or layout.D > layout.span / 4:
        issues.append(
            DetailingIssue(
                "SEISMIC_BEAM_GEOMETRY",
                "section",
                "Beam geometry outside the supported IS 13920 clear-span limits.",
            )
        )

    def faces(name: str, rows: list[BarArrangement]) -> tuple[BeamFaceSteel, ...]:
        checks = []
        for i, row in enumerate(rows):
            path = f"{name}_bars[{i}]"
            face = check_face_steel(
                b_mm=layout.b,
                D_mm=layout.D,
                fck=fck,
                fy=fy,
                provided_mm2=row.count * math.pi * row.diameter**2 / 4,
            )
            checks.append(face)
            if row.count < 2 or row.diameter < 12:
                issues.append(
                    DetailingIssue(
                        "SEISMIC_FACE_BARS",
                        path,
                        "Provide at least two bars of diameter 12 mm or larger on each face.",
                    )
                )
            if not (face.minimum_ok and face.maximum_ok):
                issues.append(
                    DetailingIssue(
                        "SEISMIC_FACE_AREA",
                        path,
                        f"Provided {face.provided_mm2:g} mm² outside {face.minimum_mm2:g}–{face.maximum_mm2:g} mm² on gross b × D.",
                    )
                )
        return tuple(checks)

    top = faces("top", layout.top_bars)
    bottom = faces("bottom", layout.bottom_bars)
    for i in (0, 2):
        if 2 * bottom[i].provided_mm2 < top[i].provided_mm2:
            issues.append(
                DetailingIssue(
                    "SEISMIC_SUPPORT_STEEL",
                    f"bottom_bars[{i}]",
                    "Support bottom area below half the top area.",
                )
            )
    largest_support = max(top[0].provided_mm2, top[2].provided_mm2)
    for name, checked in (("top", top), ("bottom", bottom)):
        for i, face in enumerate(checked):
            if 4 * face.provided_mm2 < largest_support:
                issues.append(
                    DetailingIssue(
                        "SEISMIC_CONTINUITY",
                        f"{name}_bars[{i}]",
                        "Area below one quarter of the larger support top area.",
                    )
                )
    for rows in (layout.top_bars, layout.bottom_bars):
        if any(row != rows[0] for row in rows[1:]):
            issues.append(
                DetailingIssue(
                    "SEISMIC_BAR_PATH_REQUIRED",
                    "bars",
                    "Changing rows need explicit continuous bar paths.",
                    True,
                )
            )
            break

    diameter = links[0].diameter
    smallest = min(row.diameter for row in bars)
    if layout.torsion and layout.torsion.side_face_bars:
        smallest = min(smallest, layout.torsion.side_face_bars.diameter)
    if diameter < 8:
        issues.append(
            DetailingIssue(
                "SEISMIC_LINK_DIAMETER", "stirrups", "Link diameter below 8 mm."
            )
        )
    if links[0].legs != 2:
        issues.append(
            DetailingIssue(
                "SEISMIC_LINK_PATH_REQUIRED",
                "stirrups",
                "Multiple hoops require explicit link paths.",
                True,
            )
        )

    stations: tuple[tuple[float, ...], ...] = ((), (), ())
    length = end_limit = mid_limit = None
    resistances: tuple[float, ...] = ()
    depths = [layout.D - layout.cover - diameter - row.diameter / 2 for row in bars]
    if any(row.layers != 1 for row in bars) or min(depths) <= 0:
        issues.append(
            DetailingIssue(
                "SEISMIC_DEPTH_REQUIRED",
                "bars",
                "Both faces need known single-row centroids.",
                True,
            )
        )
    else:
        # Either face can be in tension. Cover the longer 2d extent and
        # meet the smaller pitch ceiling in both directions of bending.
        length = 2 * max(depths)
        end_limit = calculate_confinement_spacing(min(depths), smallest)
        mid_limit = min(depths) / 2
        resistances = tuple(
            shear_reinforcement_component_kn(
                link.legs * math.pi * diameter**2 / 4, fy, min(depths), 90, link.spacing
            )
            for link in links
        )
        for i, (link, limit) in enumerate(
            zip(links, (end_limit, mid_limit, end_limit), strict=True)
        ):
            if link.spacing > limit:
                issues.append(
                    DetailingIssue(
                        "SEISMIC_LINK_PITCH",
                        f"stirrups[{i}].spacing",
                        f"Link pitch {link.spacing:g} mm exceeds {limit:g} mm.",
                    )
                )
        middle = layout.span - 2 * length
        if not issues and layout.is_valid:
            # 6.3.5.1, first link 50 mm from each joint face. A zone
            # boundary belongs to the close run, never count it twice.
            segments = (
                (50.0, length),
                (length, layout.span - length),
                (layout.span - length, layout.span - 50.0),
            )
            if any(
                b <= a
                or pitch.spacing <= diameter
                or (b - a) / math.ceil((b - a) / pitch.spacing) <= diameter
                for (a, b), pitch in zip(segments, links, strict=True)
            ):
                issues.append(
                    DetailingIssue(
                        "SEISMIC_LINK_FIT",
                        "stirrups",
                        "The link runs cannot be placed without overlap.",
                    )
                )
            else:
                start, mid, end = (
                    _stations(a, b, link.spacing)
                    for (a, b), link in zip(segments, links, strict=True)
                )
                stations = (start, mid[1:-1], end)
                links = [
                    replace(link, zone_length=size)
                    for link, size in zip(links, (length, middle, length), strict=True)
                ]

    check = SeismicChecks(
        top,
        bottom,
        smallest,
        length,
        end_limit,
        mid_limit,
        link_tail_mm(diameter),
        resistances,
        tuple(issues),
    )
    remarks = " ".join(
        [
            layout.remarks,
            check.standard,
            check.scope,
            *(f"{issue.code} {issue.path} {issue.message}" for issue in issues),
        ]
    )
    return SeismicBeamDetailing(
        **vars(
            replace(
                layout,
                stirrups=links,
                is_valid=layout.is_valid and not issues,
                remarks=remarks,
            )
        ),
        stirrup_stations_by_zone_mm=stations,
        seismic=check,
    )
