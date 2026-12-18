# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""
DXF Export Module — Beam Detail Drawing Generation

This module generates DXF drawings from beam detailing data using the ezdxf library.

Output Format:
- DXF R2010 (AC1024) for wide compatibility
- Layers: BEAM_OUTLINE, REBAR_MAIN, REBAR_STIRRUP, DIMENSIONS, TEXT
- Scale: 1:1 (mm units)
- Origin: Bottom-left of beam at first support

Dependencies:
- ezdxf (pip install ezdxf)

Usage:
    from structural_lib.dxf_export import generate_beam_dxf
    generate_beam_dxf(detailing_result, "output.dxf")
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from structural_lib.beam import semantics as _semantics

ezdxf: Any = None
_units: Any = None
_TextEntityAlignment: Any = None
EZDXF_AVAILABLE = False

try:
    import ezdxf as _ezdxf

    ezdxf = _ezdxf

    try:
        from ezdxf import units as _ezdxf_units

        _units = _ezdxf_units
    except Exception:
        _units = None

    try:
        from ezdxf.enums import TextEntityAlignment as _ezdxf_TextEntityAlignment

        _TextEntityAlignment = _ezdxf_TextEntityAlignment
    except Exception:
        _TextEntityAlignment = None

    EZDXF_AVAILABLE = True
except Exception:
    EZDXF_AVAILABLE = False

# Public aliases so tests/users can monkeypatch or introspect the optional ezdxf
# surface in a stable way.
units = _units
TextEntityAlignment = _TextEntityAlignment

from structural_lib.codes.is456.beam.detailing import (
    BarArrangement,
    BeamDetailingResult,
    BeamDetailingWithStirrupStations,
    StirrupArrangement,
    create_beam_detailing,
)

from . import bbs
from .api import get_library_version

# =============================================================================
# Constants
# =============================================================================

# Layer definitions (name, color index, linetype)
LAYERS = {
    "BEAM_OUTLINE": (7, "CONTINUOUS"),  # White
    "REBAR_MAIN": (1, "CONTINUOUS"),  # Red
    "REBAR_STIRRUP": (3, "CONTINUOUS"),  # Green
    "DIMENSIONS": (4, "CONTINUOUS"),  # Cyan
    "TEXT": (2, "CONTINUOUS"),  # Yellow
    "CENTERLINE": (6, "CENTER"),  # Magenta
    "HIDDEN": (8, "HIDDEN"),  # Gray
    "BORDER": (7, "CONTINUOUS"),  # White
}

# Drawing parameters
TEXT_HEIGHT = 50  # mm (scaled for drawing)
DIM_OFFSET = 100  # Dimension line offset from beam
_MAX_ANNOTATION_SCALE = 1.4
REBAR_OFFSET = 30  # Offset from beam edge for rebar line
DEFAULT_SHEET_MARGIN = 200.0  # mm
DEFAULT_TITLE_BLOCK_WIDTH = 900.0  # mm
DEFAULT_TITLE_BLOCK_HEIGHT = 250.0  # mm
LAYOUT_REVIEW_NOTICE = (
    "REINFORCEMENT LAYOUT - REVIEW ONLY",
    "PROJECT APPROVAL: NONE RECORDED",
)


# =============================================================================
# Helper Functions
# =============================================================================


def check_ezdxf() -> None:
    """Raise error if ezdxf is not available."""
    if not EZDXF_AVAILABLE:
        raise ImportError(
            "ezdxf library not installed. Install with: pip install ezdxf"
        )


def _text_align(name: str) -> Any:
    """Return a text alignment compatible with the installed ezdxf.

    ezdxf's Text.set_placement() accepts either a TextEntityAlignment enum member
    or a string (varies by ezdxf version).
    """
    if TextEntityAlignment is None:
        return name
    return getattr(TextEntityAlignment, name)


def setup_layers(doc: Any) -> None:
    """Create standard layers in the DXF document."""
    for layer_name, (color, _linetype) in LAYERS.items():
        try:
            doc.layers.add(layer_name, color=color)
        except ezdxf.DXFTableEntryError:
            pass  # Layer already exists


def draw_rectangle(
    msp: Any, x1: float, y1: float, x2: float, y2: float, layer: str
) -> None:
    """Draw a rectangle using 4 lines."""
    msp.add_line((x1, y1), (x2, y1), dxfattribs={"layer": layer})
    msp.add_line((x2, y1), (x2, y2), dxfattribs={"layer": layer})
    msp.add_line((x2, y2), (x1, y2), dxfattribs={"layer": layer})
    msp.add_line((x1, y2), (x1, y1), dxfattribs={"layer": layer})


def _annotation_scale(span: float, depth: float) -> float:
    """Scale text and offsets for readability across beam sizes."""
    if span <= 0 or depth <= 0:
        return 1.0
    base = (span / 4000.0 + depth / 500.0) / 2.0
    return max(0.75, min(_MAX_ANNOTATION_SCALE, base))


def _lower_annotation_offsets(text_height: float) -> tuple[float, float, float, float]:
    """Keep dimensions, bar/link callouts and notes clear of each other/steel."""
    span_text = DIM_OFFSET + TEXT_HEIGHT
    bottom_callout = span_text + 2 * TEXT_HEIGHT
    stirrup_callout = bottom_callout + text_height + TEXT_HEIGHT / 2
    development_note = stirrup_callout + 2 * (0.8 * text_height) + TEXT_HEIGHT / 2
    return span_text, bottom_callout, stirrup_callout, development_note


def _zone_label(zone: str) -> str:
    return {
        "start": "Start",
        "mid": "Mid",
        "end": "End",
        "full": "Full",
    }.get(zone, zone.capitalize())


def _bar_mark_map(detailing: BeamDetailingResult) -> dict:
    """Map (location, zone) -> bar_mark using BBS generation."""
    marks: dict = {}
    for item in bbs.generate_bbs_from_detailing(detailing):
        key = (item.location, item.zone)
        if key not in marks:
            marks[key] = item.bar_mark
    return marks


# =============================================================================
# Beam Grouping and Schedule Functions (Industry Standard)
# =============================================================================

# Standard unit weights for reinforcement (kg/m) - per IS 2502
REBAR_UNIT_WEIGHT = {
    6: 0.222,
    8: 0.395,
    10: 0.617,
    12: 0.888,
    16: 1.579,
    20: 2.467,
    25: 3.854,
    32: 6.313,
    40: 9.864,
}


def _get_beam_type_key(detailing: BeamDetailingResult) -> str:
    """
    Generate a type key for grouping similar beams.

    Beams with same size, span (±100mm), and reinforcement are grouped.
    """
    # Round span to nearest 100mm for grouping tolerance
    span_rounded = round(detailing.span / 100) * 100

    # Get bottom bar summary (primary identifier)
    if detailing.bottom_bars:
        mid_idx = len(detailing.bottom_bars) // 2
        bot = detailing.bottom_bars[mid_idx]
        bot_str = f"{bot.count}T{int(bot.diameter)}"
    else:
        bot_str = "0T0"

    # Get top bar summary
    if detailing.top_bars:
        mid_idx = len(detailing.top_bars) // 2
        top = detailing.top_bars[mid_idx]
        top_str = f"{top.count}T{int(top.diameter)}"
    else:
        top_str = "0T0"

    # Get stirrup summary
    if detailing.stirrups:
        stir = detailing.stirrups[0]
        stir_str = f"{int(stir.diameter)}@{int(stir.spacing)}"
    else:
        stir_str = "0@0"

    return f"{int(detailing.b)}x{int(detailing.D)}_{span_rounded}_{bot_str}_{top_str}_{stir_str}"


def group_similar_beams(
    detailings: list[BeamDetailingResult],
) -> dict[str, list[BeamDetailingResult]]:
    """
    Group beams by type (size + span + reinforcement).

    Industry standard: Similar beams are shown once with references to all
    beam IDs that use the same detail.

    Args:
        detailings: List of beam detailing results

    Returns:
        Dict mapping type_key to list of beams with that type
    """
    groups: dict[str, list[BeamDetailingResult]] = {}
    for detailing in detailings:
        type_key = _get_beam_type_key(detailing)
        if type_key not in groups:
            groups[type_key] = []
        groups[type_key].append(detailing)
    return groups


def generate_beam_schedule_table(
    detailings: list[BeamDetailingResult],
) -> list[dict[str, Any]]:
    """
    Generate a beam schedule in industry-standard format.

    Returns list of dicts with:
    - beam_ids: Comma-separated list of beam IDs
    - count: Number of beams with this type
    - size: "b x D" format
    - span: Span in mm
    - top_steel: e.g., "3-T16"
    - bottom_steel: e.g., "4-T20"
    - stirrups: e.g., "8φ@150 c/c"
    """
    for detailing in detailings:
        bbs._require_zone_output_geometry(detailing)
    groups = group_similar_beams(detailings)
    schedule = []

    for type_key, beams in groups.items():
        representative = beams[0]

        # Collect beam IDs
        beam_ids = [b.beam_id or f"B{i + 1}" for i, b in enumerate(beams)]

        # Format reinforcement
        if representative.bottom_bars:
            mid_idx = len(representative.bottom_bars) // 2
            bot = representative.bottom_bars[mid_idx]
            bottom_steel = f"{bot.count}-T{int(bot.diameter)}"
        else:
            bottom_steel = "-"

        if representative.top_bars:
            mid_idx = len(representative.top_bars) // 2
            top = representative.top_bars[mid_idx]
            top_steel = f"{top.count}-T{int(top.diameter)}"
        else:
            top_steel = "-"

        if representative.stirrups:
            stir = representative.stirrups[0]
            stirrups = f"{int(stir.diameter)}φ@{int(stir.spacing)} c/c"
        else:
            stirrups = "-"

        schedule.append(
            {
                "beam_ids": ", ".join(beam_ids),
                "count": len(beams),
                "size": f"{int(representative.b)} x {int(representative.D)}",
                "span": int(representative.span),
                "top_steel": top_steel,
                "bottom_steel": bottom_steel,
                "stirrups": stirrups,
                "type_key": type_key,
            }
        )

    return schedule


def draw_beam_schedule_table(
    msp: Any,
    detailings: list[BeamDetailingResult],
    origin: tuple[float, float] = (0, 0),
    scale: float = 1.0,
) -> float:
    """
    Draw a beam schedule table on the DXF drawing.

    Args:
        msp: DXF modelspace
        detailings: List of beam detailing results
        origin: Table origin (top-left)
        scale: Scale factor for text

    Returns:
        Table height in mm
    """
    schedule = generate_beam_schedule_table(detailings)
    if not schedule:
        return 0.0

    x0, y0 = origin
    row_height = 70.0 * scale  # Increased row height
    header_height = 90.0 * scale  # Increased header height
    text_height = 30.0 * scale  # Reduced text height for fit

    # Column widths - optimized to prevent text overlap
    col_widths = [
        500.0 * scale,  # Beam IDs - wider for multiple IDs
        70.0 * scale,  # Count - compact
        180.0 * scale,  # Size - e.g., "300 x 600"
        100.0 * scale,  # Span - mm value
        140.0 * scale,  # Top Steel - e.g., "4-T16"
        140.0 * scale,  # Bottom Steel - e.g., "4-T20"
        180.0 * scale,  # Stirrups - e.g., "8φ@150 c/c"
    ]
    total_width = sum(col_widths)

    # Headers
    headers = ["BEAM IDs", "QTY", "SIZE (mm)", "SPAN", "TOP", "BOTTOM", "STIRRUPS"]

    # Draw table border
    total_height = header_height + len(schedule) * row_height
    draw_rectangle(msp, x0, y0 - total_height, x0 + total_width, y0, "BORDER")

    # Draw header row
    draw_rectangle(msp, x0, y0 - header_height, x0 + total_width, y0, "BORDER")

    # Draw header text
    x_pos = x0
    for i, (header, width) in enumerate(zip(headers, col_widths, strict=False)):
        msp.add_text(
            header,
            dxfattribs={"layer": "TEXT", "height": text_height * 0.9},
        ).set_placement(
            (x_pos + width / 2, y0 - header_height / 2),
            align=_text_align("MIDDLE_CENTER"),
        )
        # Draw column separator
        if i < len(headers) - 1:
            msp.add_line(
                (x_pos + width, y0),
                (x_pos + width, y0 - total_height),
                dxfattribs={"layer": "BORDER"},
            )
        x_pos += width

    # Draw data rows
    y_pos = y0 - header_height
    for row in schedule:
        # Draw row separator
        msp.add_line(
            (x0, y_pos - row_height),
            (x0 + total_width, y_pos - row_height),
            dxfattribs={"layer": "BORDER"},
        )

        # Draw cell values
        values = [
            str(row["beam_ids"]),
            str(row["count"]),
            str(row["size"]),
            str(row["span"]),
            str(row["top_steel"]),
            str(row["bottom_steel"]),
            str(row["stirrups"]),
        ]

        x_pos = x0
        for _col_idx, (value, width) in enumerate(
            zip(values, col_widths, strict=False)
        ):
            # Smart truncation based on column width
            # Approx char width ~= text_height * 0.5
            char_width = text_height * 0.6 * 0.6  # 60% of text height for data
            max_chars = max(3, int(width / char_width) - 2)  # Leave margin
            display_value = (
                value if len(value) <= max_chars else value[: max_chars - 2] + ".."
            )
            msp.add_text(
                display_value,
                dxfattribs={
                    "layer": "TEXT",
                    "height": text_height * 0.6,
                },  # Smaller data text
            ).set_placement(
                (x_pos + width / 2, y_pos - row_height / 2),
                align=_text_align("MIDDLE_CENTER"),
            )
            x_pos += width

        y_pos -= row_height

    return total_height


def extract_bar_marks_from_dxf(path: str | Path) -> dict[str, set[str]]:
    """Extract bar marks from a DXF file, grouped by beam."""
    check_ezdxf()
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"DXF file not found: {p}")

    doc = ezdxf.readfile(str(p))
    msp = doc.modelspace()

    marks_by_beam: dict[str, set[str]] = {}
    for entity in msp.query("TEXT MTEXT"):
        if entity.dxftype() == "TEXT":
            text = entity.dxf.text
        else:
            if hasattr(entity, "plain_text"):
                text = entity.plain_text()
            else:
                text = entity.text

        for mark in bbs.extract_bar_marks_from_text(text):
            parsed = bbs.parse_bar_mark(mark)
            if not parsed:
                continue
            beam_id = parsed["beam_id"]
            marks_by_beam.setdefault(beam_id, set()).add(parsed["mark"])

    return marks_by_beam


def compare_bbs_dxf_marks(
    bbs_csv_path: str | Path,
    dxf_path: str | Path,
) -> dict[str, object]:
    """Compare bar marks in a BBS CSV against a DXF file."""
    bbs_marks = bbs.extract_bar_marks_from_bbs_csv(bbs_csv_path)
    dxf_marks = extract_bar_marks_from_dxf(dxf_path)

    missing_in_dxf: dict[str, list[str]] = {}
    extra_in_dxf: dict[str, list[str]] = {}

    all_beams = sorted(set(bbs_marks) | set(dxf_marks))
    for beam_id in all_beams:
        bbs_set = bbs_marks.get(beam_id, set())
        dxf_set = dxf_marks.get(beam_id, set())

        missing = sorted(bbs_set - dxf_set)
        extra = sorted(dxf_set - bbs_set)

        if missing:
            missing_in_dxf[beam_id] = missing
        if extra:
            extra_in_dxf[beam_id] = extra

    summary = {
        "beams_checked": len(all_beams),
        "bbs_marks": sum(len(marks) for marks in bbs_marks.values()),
        "dxf_marks": sum(len(marks) for marks in dxf_marks.values()),
        "missing_in_dxf": sum(len(marks) for marks in missing_in_dxf.values()),
        "extra_in_dxf": sum(len(marks) for marks in extra_in_dxf.values()),
    }

    return {
        "ok": not missing_in_dxf and not extra_in_dxf,
        "missing_in_dxf": missing_in_dxf,
        "extra_in_dxf": extra_in_dxf,
        "summary": summary,
    }


def _annotation_extents(include_annotations: bool) -> tuple[float, float]:
    """Return (above_extent, below_extent) for annotations."""
    if include_annotations:
        above_extent = 150 + TEXT_HEIGHT * 1.5
        _, _, _, note_offset = _lower_annotation_offsets(
            TEXT_HEIGHT * _MAX_ANNOTATION_SCALE
        )
        below_extent = note_offset + TEXT_HEIGHT
    else:
        above_extent = 100
        below_extent = DIM_OFFSET + 50
    return above_extent, below_extent


def _estimate_cell_width(
    span_mm: float, b_mm: float, include_section_cuts: bool
) -> float:
    """Estimate cell width for a single beam (mm)."""
    width = span_mm
    if include_section_cuts:
        width += 500 + b_mm + 200 + b_mm
    # Space for right-side dimension + text
    width += DIM_OFFSET + TEXT_HEIGHT + 20
    return width


def _draw_review_notice(
    msp: Any,
    notice: tuple[str, str] | None,
    origin: tuple[float, float],
    *,
    text_height: float = 70.0,
) -> tuple[float, float]:
    """Draw the notice above the layout and return its reserved width and height."""
    if notice is None:
        return 0.0, 0.0
    x, y = origin
    line_step = text_height + 30.0
    for row, label in enumerate(reversed(notice), start=1):
        msp.add_text(
            label,
            dxfattribs={
                "layer": "TEXT",
                "height": text_height,
                "insert": (x, y + row * line_step),
            },
        )
    return max(map(len, notice)) * text_height, len(notice) * line_step + text_height


def _draw_title_block(
    msp: Any,
    origin: tuple[float, float],
    width: float,
    height: float,
    fields: list[str],
) -> None:
    """Draw a simple title block with a list of text lines."""
    x1, y1 = origin
    x2 = x1 + width
    y2 = y1 + height

    draw_rectangle(msp, x1, y1, x2, y2, "BORDER")

    lines = [line for line in fields if line]
    padding = 15
    if lines:
        max_line_height = (height - 2 * padding) / len(lines)
        line_height = min(TEXT_HEIGHT * 0.6, max_line_height)
    else:
        line_height = TEXT_HEIGHT * 0.6
    spacing = max(2.0, line_height * 0.2)

    x_text = x1 + 20
    y_text = y2 - line_height - padding
    for line in lines:
        msp.add_text(
            line,
            dxfattribs={"layer": "TEXT", "height": line_height},
        ).set_placement((x_text, y_text), align=_text_align("LEFT"))
        y_text -= line_height + spacing


def _format_size_line(b: float, D: float) -> str:
    return f"Size: {int(round(b))}x{int(round(D))} mm"


def _format_cover_line(cover: float) -> str:
    return f"Cover: {int(round(cover))} mm"


def _format_range_line(label: str, values: list[float]) -> str:
    if not values:
        return ""
    v_min = int(round(min(values)))
    v_max = int(round(max(values)))
    if v_min == v_max:
        return f"{label}: {v_min} mm"
    return f"{label}: {v_min}-{v_max} mm"


def _format_size_range_line(b_values: list[float], d_values: list[float]) -> str:
    if not b_values or not d_values:
        return ""
    b_min = int(round(min(b_values)))
    b_max = int(round(max(b_values)))
    d_min = int(round(min(d_values)))
    d_max = int(round(max(d_values)))
    b_part = f"{b_min}" if b_min == b_max else f"{b_min}-{b_max}"
    d_part = f"{d_min}" if d_min == d_max else f"{d_min}-{d_max}"
    return f"Sizes: {b_part} x {d_part} mm"


def draw_stirrup(
    msp: Any,
    x: float,
    y_bottom: float,
    width: float,
    height: float,
    cover: float,
    layer: str,
) -> None:
    """Draw a single stirrup (U-shape with hooks)."""
    # Outer points
    x1 = x - width / 2 + cover
    x2 = x + width / 2 - cover
    y1 = y_bottom + cover
    y2 = y_bottom + height - cover

    # Draw U-shape
    msp.add_line((x1, y1), (x1, y2), dxfattribs={"layer": layer})
    msp.add_line((x1, y2), (x2, y2), dxfattribs={"layer": layer})
    msp.add_line((x2, y2), (x2, y1), dxfattribs={"layer": layer})

    # 135° hooks (simplified as small lines)
    hook_len = 30
    msp.add_line(
        (x1, y1),
        (x1 + hook_len * 0.7, y1 - hook_len * 0.7),
        dxfattribs={"layer": layer},
    )
    msp.add_line(
        (x2, y1),
        (x2 - hook_len * 0.7, y1 - hook_len * 0.7),
        dxfattribs={"layer": layer},
    )


# =============================================================================
# Main Drawing Functions
# =============================================================================


def draw_beam_elevation(
    msp: Any,
    span: float,
    D: float,
    b: float,
    cover: float,
    top_bars: list[BarArrangement],
    bottom_bars: list[BarArrangement],
    stirrups: list[StirrupArrangement],
    origin: tuple[float, float] = (0, 0),
    *,
    stirrup_stations_mm: tuple[float, ...] | None = None,
) -> None:
    """
    Draw beam elevation view (longitudinal section).

    Args:
        msp: Modelspace
        span: Beam span length (mm)
        D: Beam depth (mm)
        b: Beam width (mm)
        cover: Clear cover (mm)
        top_bars: Bar arrangements [start, mid, end]
        bottom_bars: Bar arrangements [start, mid, end]
        stirrups: Stirrup arrangements [start, mid, end]
        origin: Drawing origin (x, y)
    """
    x0, y0 = origin

    # 1. Draw beam outline
    draw_rectangle(msp, x0, y0, x0 + span, y0 + D, "BEAM_OUTLINE")

    # 2. Draw centerline
    msp.add_line(
        (x0 - 200, y0 + D / 2),
        (x0 + span + 200, y0 + D / 2),
        dxfattribs={"layer": "CENTERLINE", "linetype": "CENTER"},
    )

    # 3. Draw reinforcement lines (simplified as horizontal lines)
    # Bottom bars (continuous line with circles at ends)
    mid_idx = len(bottom_bars) // 2 if bottom_bars else 0
    bot_bar = (
        bottom_bars[mid_idx]
        if bottom_bars
        else BarArrangement(
            count=2, diameter=16, area_provided=402, spacing=100, layers=1
        )
    )
    if any(bar.layers > 1 for bar in (*top_bars, *bottom_bars)):
        raise ValueError(
            "Multilayer drawing requires resolved physical bar paths; use generate_physical_beam_dxf"
        )
    link_dia = stirrups[len(stirrups) // 2].diameter if stirrups else 0.0
    y_bot = y0 + cover + link_dia + bot_bar.diameter / 2
    msp.add_line((x0, y_bot), (x0 + span, y_bot), dxfattribs={"layer": "REBAR_MAIN"})

    # Top bars
    top_mid_idx = len(top_bars) // 2 if top_bars else 0
    top_bar = (
        top_bars[top_mid_idx]
        if top_bars
        else BarArrangement(
            count=2, diameter=12, area_provided=226, spacing=100, layers=1
        )
    )
    y_top = y0 + D - cover - link_dia - top_bar.diameter / 2
    msp.add_line((x0, y_top), (x0 + span, y_top), dxfattribs={"layer": "REBAR_MAIN"})

    # 4. Draw stirrups at intervals
    # Handle varying number of stirrup zones
    if not stirrups:
        return

    if stirrup_stations_mm is not None:
        for station in stirrup_stations_mm:
            x = x0 + station
            msp.add_line(
                (x, y0 + cover),
                (x, y0 + D - cover),
                dxfattribs={"layer": "REBAR_STIRRUP"},
            )
        return

    n_zones = len(stirrups)
    if n_zones == 1:
        # Single zone - uniform spacing
        x = x0 + stirrups[0].spacing / 2
        while x < x0 + span:
            draw_stirrup(msp, x, y0, b, D, cover, "REBAR_STIRRUP")
            x += stirrups[0].spacing
    elif n_zones == 2:
        # Two zones - split at midspan
        zone_1_end = span * 0.5

        x = x0 + stirrups[0].spacing / 2
        while x < x0 + zone_1_end:
            draw_stirrup(msp, x, y0, b, D, cover, "REBAR_STIRRUP")
            x += stirrups[0].spacing

        while x < x0 + span:
            draw_stirrup(msp, x, y0, b, D, cover, "REBAR_STIRRUP")
            x += stirrups[1].spacing
    else:
        # Three or more zones - standard start/mid/end
        zone_1_end = span * 0.25  # First zone
        zone_2_end = span * 0.75  # Second zone ends

        # Start zone stirrups
        x = x0 + stirrups[0].spacing / 2
        while x < x0 + zone_1_end:
            draw_stirrup(msp, x, y0, b, D, cover, "REBAR_STIRRUP")
            x += stirrups[0].spacing

        # Mid zone stirrups
        while x < x0 + zone_2_end:
            draw_stirrup(msp, x, y0, b, D, cover, "REBAR_STIRRUP")
            x += stirrups[1].spacing

        # End zone stirrups
        end_spacing = stirrups[2].spacing if n_zones > 2 else stirrups[0].spacing
        while x < x0 + span:
            draw_stirrup(msp, x, y0, b, D, cover, "REBAR_STIRRUP")
            x += end_spacing


def draw_dimensions(
    msp: Any, span: float, D: float, origin: tuple[float, float] = (0, 0)
) -> None:
    """
    Add dimension annotations.

    Args:
        msp: Modelspace
        span: Beam span (mm)
        D: Beam depth (mm)
        origin: Drawing origin
    """
    x0, y0 = origin

    # Span dimension (below beam)
    y_dim = y0 - DIM_OFFSET
    msp.add_line((x0, y0), (x0, y_dim - 20), dxfattribs={"layer": "DIMENSIONS"})
    msp.add_line(
        (x0 + span, y0), (x0 + span, y_dim - 20), dxfattribs={"layer": "DIMENSIONS"}
    )
    msp.add_line((x0, y_dim), (x0 + span, y_dim), dxfattribs={"layer": "DIMENSIONS"})

    # Span text
    span_text_offset, _, _, _ = _lower_annotation_offsets(TEXT_HEIGHT)
    msp.add_text(
        f"{int(span)} mm",
        dxfattribs={
            "layer": "TEXT",
            "height": TEXT_HEIGHT,
        },
    ).set_placement(
        (x0 + span / 2, y0 - span_text_offset), align=_text_align("TOP_CENTER")
    )

    # Depth dimension (right side)
    x_dim = x0 + span + DIM_OFFSET
    msp.add_line((x0 + span, y0), (x_dim + 20, y0), dxfattribs={"layer": "DIMENSIONS"})
    msp.add_line(
        (x0 + span, y0 + D), (x_dim + 20, y0 + D), dxfattribs={"layer": "DIMENSIONS"}
    )
    msp.add_line((x_dim, y0), (x_dim, y0 + D), dxfattribs={"layer": "DIMENSIONS"})

    # Depth text (rotated)
    msp.add_text(
        f"{int(D)} mm",
        dxfattribs={
            "layer": "TEXT",
            "height": TEXT_HEIGHT,
            "rotation": 90,
        },
    ).set_placement(
        (x_dim + TEXT_HEIGHT, y0 + D / 2), align=_text_align("MIDDLE_CENTER")
    )


def draw_annotations(
    msp: Any,
    span: float,
    D: float,
    beam_id: str,
    story: str,
    b: float,
    top_bars: list[BarArrangement],
    bottom_bars: list[BarArrangement],
    stirrups: list[StirrupArrangement],
    ld: float,
    lap: float,
    detailing: BeamDetailingResult | None = None,
    origin: tuple[float, float] = (0, 0),
) -> None:
    """
    Add text annotations for reinforcement callouts.
    """
    x0, y0 = origin

    scale = _annotation_scale(span, D)
    text_height = TEXT_HEIGHT * scale
    _, bottom_offset, stirrup_offset, note_offset = _lower_annotation_offsets(
        text_height
    )

    mark_map = _bar_mark_map(detailing) if detailing else {}

    # Title
    title_y = y0 + D + 150 * scale
    msp.add_text(
        f"BEAM {beam_id} (Story: {story}) — {int(b)}x{int(D)}",
        dxfattribs={
            "layer": "TEXT",
            "height": text_height * 1.5,
        },
    ).set_placement((x0, title_y), align=_text_align("LEFT"))

    # Bottom bar callouts (zone-specific)
    if bottom_bars:
        zone_x = [x0 + span * 0.125, x0 + span * 0.5, x0 + span * 0.875]
        for bar_arr, zone, x in zip(
            bottom_bars, ["start", "mid", "end"], zone_x, strict=False
        ):
            if bar_arr.count <= 0:
                continue
            mark = mark_map.get(("bottom", zone), "")
            mark_text = f"{mark} " if mark else ""
            bot_callout = f"Bottom {_zone_label(zone)}: {mark_text}{bar_arr.callout()}"
            msp.add_text(
                bot_callout,
                dxfattribs={
                    "layer": "TEXT",
                    "height": text_height,
                },
            ).set_placement(
                (x, y0 - bottom_offset),
                align=_text_align("TOP_CENTER"),
            )

    # Top bar callouts (zone-specific)
    if top_bars:
        zone_x = [x0 + span * 0.125, x0 + span * 0.5, x0 + span * 0.875]
        for bar_arr, zone, x in zip(
            top_bars, ["start", "mid", "end"], zone_x, strict=False
        ):
            if bar_arr.count <= 0:
                continue
            mark = mark_map.get(("top", zone), "")
            mark_text = f"{mark} " if mark else ""
            top_callout = f"Top {_zone_label(zone)}: {mark_text}{bar_arr.callout()}"
            msp.add_text(
                top_callout,
                dxfattribs={
                    "layer": "TEXT",
                    "height": text_height,
                },
            ).set_placement(
                (x, y0 + D + 50 * scale),
                align=_text_align("BOTTOM_CENTER"),
            )

    # Stirrup callouts for each zone (handle varying zone counts)
    if stirrups:
        n_stir = len(stirrups)
        if n_stir == 1:
            zone_names = ["start"]
            zone_x = [x0 + span * 0.5]
        elif n_stir == 2:
            zone_names = ["start", "mid"]
            zone_x = [x0 + span * 0.25, x0 + span * 0.75]
        else:
            zone_names = ["start", "mid", "end"]
            zone_x = [x0 + span * 0.125, x0 + span * 0.5, x0 + span * 0.875]

        for stir, zone, x in zip(stirrups, zone_names, zone_x, strict=False):
            mark = mark_map.get(("stirrup", zone), "")
            mark_text = f"{mark} " if mark else ""
            msp.add_text(
                f"Stirrup {_zone_label(zone)}: {mark_text}{stir.callout()}",
                dxfattribs={
                    "layer": "TEXT",
                    "height": text_height * 0.8,
                },
            ).set_placement((x, y0 - stirrup_offset), align=_text_align("TOP_CENTER"))

    # Development length note
    note_y = y0 - note_offset
    msp.add_text(
        f"Ld = {int(ld)} mm, Lap = {int(lap)} mm",
        dxfattribs={
            "layer": "TEXT",
            "height": text_height * 0.8,
        },
    ).set_placement((x0, note_y), align=_text_align("LEFT"))


# =============================================================================
# Section Cut Drawing
# =============================================================================


def draw_section_cut(
    msp: Any,
    b: float,
    D: float,
    cover: float,
    top_bars: BarArrangement,
    bottom_bars: BarArrangement,
    stirrup: StirrupArrangement,
    origin: tuple[float, float] = (0, 0),
    scale: float = 1.0,
    title: str = "SECTION A-A",
) -> None:
    """
    Draw a cross-section view of the beam.

    Args:
        msp: Modelspace to draw on
        b: Beam width (mm)
        D: Beam total depth (mm)
        cover: Clear cover (mm)
        top_bars: Top bar arrangement at this section
        bottom_bars: Bottom bar arrangement at this section
        stirrup: Stirrup arrangement at this section
        origin: Bottom-left corner of section
        scale: Drawing scale (1.0 = 1:1)
        title: Section title text
    """
    x0, y0 = origin
    b_scaled = b * scale
    D_scaled = D * scale
    cover_scaled = cover * scale

    # Beam outline
    draw_rectangle(msp, x0, y0, x0 + b_scaled, y0 + D_scaled, "BEAM_OUTLINE")

    # Stirrup (inner rectangle with rounded corners represented as rectangle)
    stirrup_dia = stirrup.diameter * scale
    inner_x1 = x0 + cover_scaled
    inner_y1 = y0 + cover_scaled
    inner_x2 = x0 + b_scaled - cover_scaled
    inner_y2 = y0 + D_scaled - cover_scaled

    msp.add_lwpolyline(
        [
            (inner_x1, inner_y1),
            (inner_x2, inner_y1),
            (inner_x2, inner_y2),
            (inner_x1, inner_y2),
            (inner_x1, inner_y1),
        ],
        dxfattribs={"layer": "REBAR_STIRRUP"},
    )

    # Bottom bars (circles)
    n_bottom = bottom_bars.count
    dia_bottom = bottom_bars.diameter * scale
    if n_bottom > 0:
        # Calculate spacing (clamp to avoid negative values for tight sections)
        available_width = b_scaled - 2 * cover_scaled - 2 * stirrup_dia - dia_bottom
        available_width = max(available_width, 0)  # Clamp to prevent negative
        if n_bottom > 1 and available_width > 0:
            spacing = available_width / (n_bottom - 1)
        else:
            spacing = 0  # Stack bars at center if no room

        bar_y = y0 + cover_scaled + stirrup_dia + dia_bottom / 2
        # Center the bar group if spacing is zero
        if spacing == 0 and n_bottom > 1:
            start_x = x0 + b_scaled / 2  # Center single stack
        else:
            start_x = x0 + cover_scaled + stirrup_dia + dia_bottom / 2

        for i in range(n_bottom):
            cx = start_x + i * spacing
            msp.add_circle(
                (cx, bar_y),
                dia_bottom / 2,
                dxfattribs={"layer": "REBAR_MAIN"},
            )

    # Top bars (circles)
    n_top = top_bars.count
    dia_top = top_bars.diameter * scale
    if n_top > 0:
        available_width = b_scaled - 2 * cover_scaled - 2 * stirrup_dia - dia_top
        available_width = max(available_width, 0)  # Clamp to prevent negative
        if n_top > 1 and available_width > 0:
            spacing = available_width / (n_top - 1)
        else:
            spacing = 0  # Stack bars at center if no room

        bar_y = y0 + D_scaled - cover_scaled - stirrup_dia - dia_top / 2
        # Center the bar group if spacing is zero
        if spacing == 0 and n_top > 1:
            start_x = x0 + b_scaled / 2  # Center single stack
        else:
            start_x = x0 + cover_scaled + stirrup_dia + dia_top / 2

        for i in range(n_top):
            cx = start_x + i * spacing
            msp.add_circle(
                (cx, bar_y),
                dia_top / 2,
                dxfattribs={"layer": "REBAR_MAIN"},
            )

    # Section title
    msp.add_text(
        title,
        dxfattribs={
            "layer": "TEXT",
            "height": TEXT_HEIGHT * 0.8 * scale,
        },
    ).set_placement(
        (x0 + b_scaled / 2, y0 - 50 * scale), align=_text_align("TOP_CENTER")
    )

    # Dimension: width
    msp.add_text(
        f"{int(b)}",
        dxfattribs={
            "layer": "DIMENSIONS",
            "height": TEXT_HEIGHT * 0.6 * scale,
        },
    ).set_placement(
        (x0 + b_scaled / 2, y0 - 20 * scale), align=_text_align("TOP_CENTER")
    )

    # Dimension: depth
    msp.add_text(
        f"{int(D)}",
        dxfattribs={
            "layer": "DIMENSIONS",
            "height": TEXT_HEIGHT * 0.6 * scale,
            "rotation": 90,
        },
    ).set_placement(
        (x0 + b_scaled + 20 * scale, y0 + D_scaled / 2),
        align=_text_align("MIDDLE_CENTER"),
    )

    # Bar callouts
    bot_text = f"{n_bottom}-T{int(bottom_bars.diameter)}"
    top_text = f"{n_top}-T{int(top_bars.diameter)}"

    msp.add_text(
        bot_text,
        dxfattribs={
            "layer": "TEXT",
            "height": TEXT_HEIGHT * 0.5 * scale,
        },
    ).set_placement(
        (x0 + b_scaled / 2, y0 + cover_scaled + stirrup_dia + dia_bottom + 10 * scale),
        align=_text_align("BOTTOM_CENTER"),
    )

    msp.add_text(
        top_text,
        dxfattribs={
            "layer": "TEXT",
            "height": TEXT_HEIGHT * 0.5 * scale,
        },
    ).set_placement(
        (
            x0 + b_scaled / 2,
            y0 + D_scaled - cover_scaled - stirrup_dia - dia_top - 10 * scale,
        ),
        align=_text_align("TOP_CENTER"),
    )


# =============================================================================
# Main Export Function
# =============================================================================


def generate_physical_beam_dxf(
    path_result: _semantics.OperationResult,
    package_result: _semantics.OperationResult,
    output_path: str | Path,
    *,
    section_station_mm: float | None = None,
    max_arc_sagitta_mm: float = 0.02,
) -> str:
    """Render a physical beam drawing from bound calculation/package results.

    Parameters
    ----------
    path_result : OperationResult
        Completed, current WP06 reinforcement paths; their effective inputs
        provide the actual member extents and section dimensions in mm.
    package_result : OperationResult
        Current calculation package binding exactly those paths and their BBS.
        Its issue state and approval remain authoritative, including draft.
    output_path : str or Path
        Destination DXF R2010 file; the optional ``dxf`` extra is required.
    section_station_mm : float, optional
        True straight-longitudinal section station, defaulting to the centre
        of the resolved member extent. Curved cut intersections reject.
    max_arc_sagitta_mm : float
        Maximum 3D chord deviation for projected resolved arcs, in mm.

    Returns
    -------
    str
        Saved file containing identified 3D paths, elevation, longitudinal
        section and separately labelled link path projections; all in mm.

    Raises
    ------
    ValueError
        Physical/input/BBS/package binding, state or cut geometry disagrees.
    ImportError
        The optional DXF dependency is unavailable.

    Examples
    --------
    ``generate_physical_beam_dxf(paths_result, package_result, "physical.dxf")``

    Limitations
    -----------
    A source-bound digital review drawing does not provide fabrication,
    native-CAD or professional approval. It does not invent missing geometry.

    Provenance
    ----------
    Existing WP06 path and WP07 calculation-package result/payload identities
    are retained in file metadata and every identified path entity.
    """
    check_ezdxf()
    from ._physical_dxf import write_physical_dxf

    return write_physical_dxf(
        path_result,
        package_result,
        output_path,
        section_station_mm=section_station_mm,
        max_arc_sagitta_mm=max_arc_sagitta_mm,
    )


def generate_beam_dxf(
    detailing: BeamDetailingResult,
    output_path: str,
    include_dimensions: bool = True,
    include_annotations: bool = True,
    include_section_cuts: bool = True,
    include_title_block: bool = False,
    title_block: dict | None = None,
    sheet_margin_mm: float = DEFAULT_SHEET_MARGIN,
    title_block_width_mm: float = DEFAULT_TITLE_BLOCK_WIDTH,
    title_block_height_mm: float = DEFAULT_TITLE_BLOCK_HEIGHT,
    *,
    review_notice: tuple[str, str] | None = None,
) -> str:
    """
    Generate a DXF file from beam detailing result.

    Args:
        detailing: BeamDetailingResult from detailing module
        output_path: Path to save DXF file
        include_dimensions: Add dimension lines
        include_annotations: Add text annotations
        include_section_cuts: Add cross-section views (A-A at support, B-B at midspan)
        include_title_block: Draw a deliverable border + title block
        title_block: Optional dict to override title block fields (title, beam_id,
            story, span_line, units, scale, project, date, drawn_by, version)
        sheet_margin_mm: Sheet margin for deliverable layout (mm)
        title_block_width_mm: Title block width (mm)
        title_block_height_mm: Title block height (mm)
        review_notice: Purpose and approval labels supplied by the export caller.

    Returns:
        Path to generated DXF file

    Raises:
        ValueError: A multilayer arrangement lacks resolved physical paths.
            Use generate_physical_beam_dxf with a bound path/package result.
    """
    bbs._require_zone_output_geometry(detailing)
    check_ezdxf()

    # Create new DXF document (R2010 for compatibility)
    doc = ezdxf.new("R2010")
    if units is not None:
        doc.units = units.MM

    # Setup layers
    setup_layers(doc)

    # Get modelspace
    msp = doc.modelspace()

    origin_x = 0.0
    origin_y = 0.0
    above_extent, below_extent = _annotation_extents(include_annotations)
    if include_title_block:
        origin_x = sheet_margin_mm
        origin_y = sheet_margin_mm + title_block_height_mm + below_extent

    # Draw beam elevation
    draw_beam_elevation(
        msp,
        span=detailing.span,
        D=detailing.D,
        b=detailing.b,
        cover=detailing.cover,
        top_bars=detailing.top_bars,
        bottom_bars=detailing.bottom_bars,
        stirrups=detailing.stirrups,
        origin=(origin_x, origin_y),
        stirrup_stations_mm=(
            tuple(
                station
                for zone in detailing.stirrup_stations_by_zone_mm
                for station in zone
            )
            if isinstance(detailing, BeamDetailingWithStirrupStations)
            else None
        ),
    )

    # Add dimensions
    if include_dimensions:
        draw_dimensions(msp, detailing.span, detailing.D, origin=(origin_x, origin_y))

    # Add annotations
    if include_annotations:
        draw_annotations(
            msp,
            span=detailing.span,
            D=detailing.D,
            beam_id=detailing.beam_id,
            story=detailing.story,
            b=detailing.b,
            top_bars=detailing.top_bars,
            bottom_bars=detailing.bottom_bars,
            stirrups=detailing.stirrups,
            ld=detailing.ld_tension,
            lap=detailing.lap_length,
            detailing=detailing,
            origin=(origin_x, origin_y),
        )

    # Add section cuts (positioned to the right of elevation)
    if include_section_cuts:
        # Section A-A at support (uses first zone bars)
        section_x_offset = origin_x + detailing.span + 500  # 500mm gap from elevation

        # Get bar arrangements for support (first zone)
        top_bar_support = (
            detailing.top_bars[0]
            if detailing.top_bars
            else BarArrangement(
                count=2, diameter=12, area_provided=226, spacing=100, layers=1
            )
        )
        bottom_bar_support = (
            detailing.bottom_bars[0]
            if detailing.bottom_bars
            else BarArrangement(
                count=2, diameter=12, area_provided=226, spacing=100, layers=1
            )
        )

        draw_section_cut(
            msp,
            b=detailing.b,
            D=detailing.D,
            cover=detailing.cover,
            top_bars=top_bar_support,
            bottom_bars=bottom_bar_support,
            stirrup=(
                detailing.stirrups[0]
                if detailing.stirrups
                else StirrupArrangement(
                    diameter=8, legs=2, spacing=150, zone_length=1000
                )
            ),
            origin=(section_x_offset, origin_y),
            scale=1.0,
            title="SECTION A-A (SUPPORT)",
        )

        # Section B-B at midspan (uses middle zone bars)
        section_b_offset = section_x_offset + detailing.b + 200

        # Get bar arrangements for midspan (middle zone)
        mid_idx = len(detailing.top_bars) // 2 if detailing.top_bars else 0
        top_bar_mid = (
            detailing.top_bars[mid_idx]
            if detailing.top_bars
            else BarArrangement(
                count=2, diameter=12, area_provided=226, spacing=100, layers=1
            )
        )
        bottom_bar_mid = (
            detailing.bottom_bars[mid_idx]
            if detailing.bottom_bars
            else BarArrangement(
                count=2, diameter=12, area_provided=226, spacing=100, layers=1
            )
        )
        stirrup_mid_idx = len(detailing.stirrups) // 2 if detailing.stirrups else 0

        draw_section_cut(
            msp,
            b=detailing.b,
            D=detailing.D,
            cover=detailing.cover,
            top_bars=top_bar_mid,
            bottom_bars=bottom_bar_mid,
            stirrup=(
                detailing.stirrups[stirrup_mid_idx]
                if detailing.stirrups
                else StirrupArrangement(
                    diameter=8, legs=2, spacing=200, zone_length=2000
                )
            ),
            origin=(section_b_offset, origin_y),
            scale=1.0,
            title="SECTION B-B (MIDSPAN)",
        )

    notice_width, notice_height = _draw_review_notice(
        msp, review_notice, (origin_x, origin_y + detailing.D + above_extent)
    )

    if include_title_block:
        content_width = _estimate_cell_width(
            detailing.span, detailing.b, include_section_cuts
        )
        content_height = detailing.D + above_extent + below_extent
        sheet_width = max(content_width, notice_width) + sheet_margin_mm * 2
        sheet_height = (
            content_height + notice_height + sheet_margin_mm * 2 + title_block_height_mm
        )

        draw_rectangle(msp, 0, 0, sheet_width, sheet_height, "BORDER")

        block_width = min(
            title_block_width_mm, max(100.0, sheet_width - 2 * sheet_margin_mm)
        )
        block_height = min(
            title_block_height_mm, max(80.0, sheet_height - 2 * sheet_margin_mm)
        )
        block_x = sheet_width - sheet_margin_mm - block_width
        block_y = sheet_margin_mm

        title = "RC BEAM DETAIL"
        beam_id = detailing.beam_id
        story = detailing.story
        size_line = _format_size_line(detailing.b, detailing.D)
        cover_line = _format_cover_line(detailing.cover)
        span_line = f"Span: {detailing.span:.0f} mm"
        units_note = "Units: mm, N/mm2, kN, kN-m"
        scale_note = "Scale: 1:1"
        project = ""
        date_line = ""
        drawn_by = ""
        version_line = f"Version: {get_library_version()}"
        if title_block:
            title = title_block.get("title", title)
            beam_id = title_block.get("beam_id", beam_id)
            story = title_block.get("story", story)
            size_line = title_block.get("size_line", size_line)
            cover_line = title_block.get("cover_line", cover_line)
            span_line = title_block.get("span_line", span_line)
            units_note = title_block.get("units", units_note)
            scale_note = title_block.get("scale", scale_note)
            project = title_block.get("project", project)
            date_line = title_block.get("date", date_line)
            drawn_by = title_block.get("drawn_by", drawn_by)
            version_line = title_block.get("version", version_line)

        fields = [
            title,
            project,
            f"Beam: {beam_id}",
            f"Story: {story}",
            size_line,
            cover_line,
            span_line,
            date_line,
            drawn_by,
            version_line,
            scale_note,
            units_note,
        ]
        _draw_title_block(msp, (block_x, block_y), block_width, block_height, fields)

    # Save file
    doc.saveas(output_path)

    return output_path


# =============================================================================
# Multi-Beam Layout Function
# =============================================================================


def generate_multi_beam_dxf(
    detailings: list[BeamDetailingResult],
    output_path: str,
    columns: int = 2,
    row_spacing: float = 200.0,
    col_spacing: float = 500.0,
    include_dimensions: bool = True,
    include_annotations: bool = True,
    include_section_cuts: bool = True,
    include_title_block: bool = False,
    include_beam_schedule: bool = False,
    group_similar_beams_opt: bool = False,
    title_block: dict | None = None,
    sheet_margin_mm: float = DEFAULT_SHEET_MARGIN,
    title_block_width_mm: float = DEFAULT_TITLE_BLOCK_WIDTH,
    title_block_height_mm: float = DEFAULT_TITLE_BLOCK_HEIGHT,
) -> str:
    """
    Generate a single DXF file containing multiple beam details in a grid layout.

    Industry-standard features:
    - Groups similar beams together (same size/reinforcement)
    - Includes beam schedule table
    - Shows representative detail for each beam type

    Args:
        detailings: List of BeamDetailingResult objects to draw
        output_path: Path to save DXF file
        columns: Number of columns in the grid layout (must be >= 1)
        row_spacing: Vertical spacing between beam rows (mm)
        col_spacing: Horizontal spacing between beam columns (mm)
        include_dimensions: Add dimension lines
        include_annotations: Add text annotations
        include_section_cuts: Add cross-section views
        include_title_block: Draw a deliverable border + title block
        include_beam_schedule: Add beam schedule table at bottom (industry standard)
        group_similar_beams_opt: Group similar beams (show one detail per type)
        title_block: Optional dict to override title block fields
        sheet_margin_mm: Sheet margin for deliverable layout (mm)
        title_block_width_mm: Title block width (mm)
        title_block_height_mm: Title block height (mm)

    Returns:
        Path to generated DXF file

    Raises:
        ValueError: If detailings is empty or columns < 1
    """
    check_ezdxf()

    if not detailings:
        raise ValueError("At least one beam detailing result is required")

    if columns < 1:
        raise ValueError("columns must be >= 1")

    for detailing in detailings:
        bbs._require_zone_output_geometry(detailing)
    detailings = bbs.qualify_combined_detailing_ids(detailings)

    # Group similar beams if requested (industry standard)
    if group_similar_beams_opt:
        groups = group_similar_beams(detailings)
        # Use representative beam from each group
        draw_list = [beams[0] for beams in groups.values()]
        # Update beam_id to show all beams in group
        for _type_key, beams in groups.items():
            representative = beams[0]
            if len(beams) > 1:
                beam_ids = [b.beam_id or f"B{i + 1}" for i, b in enumerate(beams)]
                # Create a new beam_id showing all grouped beams
                representative.beam_id = ", ".join(beam_ids[:3])
                if len(beam_ids) > 3:
                    representative.beam_id += f" (+{len(beam_ids) - 3} more)"
    else:
        draw_list = detailings

    # Create new DXF document (R2010 for compatibility)
    doc = ezdxf.new("R2010")
    if units is not None:
        doc.units = units.MM

    # Setup layers
    setup_layers(doc)

    # Get modelspace
    msp = doc.modelspace()

    # --- Pre-compute per-column widths and per-row heights ---
    # This ensures beams in the same column/row don't overlap
    n_beams = len(draw_list)
    n_rows = (n_beams + columns - 1) // columns  # Ceiling division

    # Calculate cell width for each column (max of all beams in that column)
    col_widths = [0.0] * columns
    row_heights = [0.0] * n_rows

    for idx, detailing in enumerate(draw_list):
        col = idx % columns
        row = idx // columns

        # Calculate beam cell width (including section cuts if enabled)
        cell_width = _estimate_cell_width(
            detailing.span, detailing.b, include_section_cuts
        )

        # Update column max width
        col_widths[col] = max(col_widths[col], cell_width)

        # Calculate row height based on annotation extents
        above_extent, below_extent = _annotation_extents(include_annotations)
        cell_height = detailing.D + above_extent + below_extent
        row_heights[row] = max(row_heights[row], cell_height)

    # Compute cumulative X offsets for each column
    col_x_offsets = [0.0] * columns
    for c in range(1, columns):
        col_x_offsets[c] = col_x_offsets[c - 1] + col_widths[c - 1] + col_spacing

    # Compute cumulative Y offsets for each row
    # Account for below_extent so annotations don't overlap
    # (reuse same calculation from loop above)
    _, base_below_extent = _annotation_extents(include_annotations)
    row_y_offsets: list[float] = [
        base_below_extent
    ] * n_rows  # Start with offset for first row's bottom annotations
    for r in range(1, n_rows):
        row_y_offsets[r] = row_y_offsets[r - 1] + row_heights[r - 1] + row_spacing

    base_x = sheet_margin_mm if include_title_block else 0.0
    base_y = sheet_margin_mm + title_block_height_mm if include_title_block else 0.0

    # --- Draw each beam at its computed position ---
    for idx, detailing in enumerate(draw_list):
        # Calculate row and column
        row = idx // columns
        col = idx % columns

        # Use precomputed cell positions (guarantees no overlap)
        x_origin = base_x + col_x_offsets[col]
        y_origin = base_y + row_y_offsets[row]

        # Draw beam elevation
        draw_beam_elevation(
            msp,
            span=detailing.span,
            D=detailing.D,
            b=detailing.b,
            cover=detailing.cover,
            top_bars=detailing.top_bars,
            bottom_bars=detailing.bottom_bars,
            stirrups=detailing.stirrups,
            origin=(x_origin, y_origin),
        )

        # Add dimensions
        if include_dimensions:
            draw_dimensions(
                msp, detailing.span, detailing.D, origin=(x_origin, y_origin)
            )

        # Add annotations
        if include_annotations:
            draw_annotations(
                msp,
                span=detailing.span,
                D=detailing.D,
                beam_id=detailing.beam_id,
                story=detailing.story,
                b=detailing.b,
                top_bars=detailing.top_bars,
                bottom_bars=detailing.bottom_bars,
                stirrups=detailing.stirrups,
                ld=detailing.ld_tension,
                lap=detailing.lap_length,
                detailing=detailing,
                origin=(x_origin, y_origin),
            )

        # Add section cuts
        if include_section_cuts:
            section_x_offset = x_origin + detailing.span + 500

            # Get bar arrangements for support (first zone)
            top_bar_support = (
                detailing.top_bars[0]
                if detailing.top_bars
                else BarArrangement(
                    count=2, diameter=12, area_provided=226, spacing=100, layers=1
                )
            )
            bottom_bar_support = (
                detailing.bottom_bars[0]
                if detailing.bottom_bars
                else BarArrangement(
                    count=2, diameter=12, area_provided=226, spacing=100, layers=1
                )
            )

            draw_section_cut(
                msp,
                b=detailing.b,
                D=detailing.D,
                cover=detailing.cover,
                top_bars=top_bar_support,
                bottom_bars=bottom_bar_support,
                stirrup=(
                    detailing.stirrups[0]
                    if detailing.stirrups
                    else StirrupArrangement(
                        diameter=8, legs=2, spacing=150, zone_length=1000
                    )
                ),
                origin=(section_x_offset, y_origin),
                scale=1.0,
                title="SECTION A-A",
            )

            # Section B-B at midspan
            section_b_offset = section_x_offset + detailing.b + 200
            mid_idx = len(detailing.top_bars) // 2 if detailing.top_bars else 0
            top_bar_mid = (
                detailing.top_bars[mid_idx]
                if detailing.top_bars
                else BarArrangement(
                    count=2, diameter=12, area_provided=226, spacing=100, layers=1
                )
            )
            bottom_bar_mid = (
                detailing.bottom_bars[mid_idx]
                if detailing.bottom_bars
                else BarArrangement(
                    count=2, diameter=12, area_provided=226, spacing=100, layers=1
                )
            )
            stirrup_mid_idx = len(detailing.stirrups) // 2 if detailing.stirrups else 0

            draw_section_cut(
                msp,
                b=detailing.b,
                D=detailing.D,
                cover=detailing.cover,
                top_bars=top_bar_mid,
                bottom_bars=bottom_bar_mid,
                stirrup=(
                    detailing.stirrups[stirrup_mid_idx]
                    if detailing.stirrups
                    else StirrupArrangement(
                        diameter=8, legs=2, spacing=200, zone_length=2000
                    )
                ),
                origin=(section_b_offset, y_origin),
                scale=1.0,
                title="SECTION B-B",
            )

    # Add beam schedule table (industry standard)
    schedule_height = 0.0
    if include_beam_schedule and len(detailings) > 1:
        # Position schedule below all beam details
        schedule_y = -400.0  # Below origin with spacing
        if include_title_block:
            schedule_y = sheet_margin_mm - 100.0  # Above title block area
        schedule_height = draw_beam_schedule_table(
            msp,
            detailings,  # Use original list for full beam count
            origin=(sheet_margin_mm if include_title_block else 0.0, schedule_y),
            scale=0.8,
        )

    total_height = row_y_offsets[-1] + row_heights[-1]
    notice_gap = 150.0
    notice_width, notice_height = _draw_review_notice(
        msp,
        LAYOUT_REVIEW_NOTICE,
        (base_x, base_y + total_height - base_below_extent + notice_gap),
        text_height=100.0,
    )

    if include_title_block:
        total_width = col_x_offsets[-1] + col_widths[-1]
        sheet_width = max(total_width, notice_width) + sheet_margin_mm * 2
        sheet_height = (
            total_height
            + sheet_margin_mm * 2
            + title_block_height_mm
            + schedule_height
            + notice_gap
            + notice_height
        )

        draw_rectangle(msp, 0, 0, sheet_width, sheet_height, "BORDER")

        block_width = min(
            title_block_width_mm, max(100.0, sheet_width - 2 * sheet_margin_mm)
        )
        block_height = min(
            title_block_height_mm, max(80.0, sheet_height - 2 * sheet_margin_mm)
        )
        block_x = sheet_width - sheet_margin_mm - block_width
        block_y = sheet_margin_mm

        # Count unique beam types vs total beams
        n_types = len(draw_list)
        n_total = len(detailings)
        title = "RC BEAM DETAIL SHEET"
        if group_similar_beams_opt and n_types < n_total:
            count_line = f"Beams: {n_total} ({n_types} types)"
        else:
            count_line = f"Beams: {n_total}"
        size_range_line = _format_size_range_line(
            [d.b for d in detailings],
            [d.D for d in detailings],
        )
        span_line = _format_range_line("Span", [d.span for d in detailings])
        cover_line = _format_range_line("Cover", [d.cover for d in detailings])
        units_note = "Units: mm, N/mm2, kN, kN-m"
        scale_note = "Scale: 1:1"
        project = ""
        date_line = ""
        drawn_by = ""
        version_line = f"Version: {get_library_version()}"
        if title_block:
            title = title_block.get("title", title)
            count_line = title_block.get("count_line", count_line)
            size_range_line = title_block.get("size_range_line", size_range_line)
            span_line = title_block.get("span_line", span_line)
            cover_line = title_block.get("cover_line", cover_line)
            units_note = title_block.get("units", units_note)
            scale_note = title_block.get("scale", scale_note)
            project = title_block.get("project", project)
            date_line = title_block.get("date", date_line)
            drawn_by = title_block.get("drawn_by", drawn_by)
            version_line = title_block.get("version", version_line)

        fields = [
            title,
            project,
            count_line,
            size_range_line,
            span_line,
            cover_line,
            date_line,
            drawn_by,
            version_line,
            scale_note,
            units_note,
        ]
        _draw_title_block(msp, (block_x, block_y), block_width, block_height, fields)

    doc.saveas(output_path)

    return output_path


# =============================================================================
# Convenience Functions
# =============================================================================


def quick_dxf(
    detailing: BeamDetailingResult,
    output_path: str | None = None,
    include_title_block: bool = True,
    project_name: str = "",
    *,
    review_notice: tuple[str, str] | None = None,
) -> str:
    """
    One-liner DXF generation with sensible defaults.

    This is a convenience wrapper around generate_beam_dxf() that provides
    a simple interface for quick DXF generation with all annotations,
    dimensions, and section cuts enabled by default.

    Args:
        detailing: BeamDetailingResult from detailing module
        output_path: Path to save DXF file. If None, uses
                    "{beam_id}_{story}_detail.dxf" in current directory.
        include_title_block: Include professional title block (default: True)
        project_name: Project name for title block (optional)
        review_notice: Purpose and approval labels for a detached download.

    Returns:
        Path to generated DXF file

    Example:
        >>> from structural_lib import api, dxf_export
        >>> result = api.design_and_detail_beam_is456(
        ...     units="IS456", beam_id="B1", story="GF", span_mm=5000,
        ...     mu_knm=150, vu_kn=80, b_mm=300, D_mm=500
        ... )
        >>> path = dxf_export.quick_dxf(result.detailing)
        >>> print(f"DXF saved to: {path}")
        'DXF saved to: B1_GF_detail.dxf'

        >>> # With custom output path
        >>> path = dxf_export.quick_dxf(result.detailing, "drawings/beam_B1.dxf")

    See Also:
        generate_beam_dxf(): Full control over all DXF options
        generate_multi_beam_dxf(): Multiple beams on one sheet
    """
    check_ezdxf()

    # Generate default output path if not provided
    if output_path is None:
        output_path = f"{detailing.beam_id}_{detailing.story}_detail.dxf"

    # Build title block info
    title_block_info = None
    if include_title_block:
        title_block_info = {
            "title": f"Beam {detailing.beam_id} - Detail Drawing",
            "beam_id": detailing.beam_id,
            "story": detailing.story,
            "span_line": f"Span: {detailing.span:.0f} mm",
            "project": project_name,
        }

    return generate_beam_dxf(
        detailing=detailing,
        output_path=output_path,
        include_dimensions=True,
        include_annotations=True,
        include_section_cuts=True,
        include_title_block=include_title_block,
        title_block=title_block_info,
        review_notice=review_notice,
    )


def quick_dxf_bytes(
    detailing: BeamDetailingResult,
    include_title_block: bool = True,
    project_name: str = "",
    *,
    review_notice: tuple[str, str] | None = None,
) -> bytes:
    """
    Generate DXF as bytes for in-memory use (e.g., Streamlit download).

    This function generates a DXF drawing and returns the raw bytes,
    useful for web applications where you need to provide a download
    without writing to disk.

    Args:
        detailing: BeamDetailingResult from detailing module
        include_title_block: Include professional title block (default: True)
        project_name: Project name for title block (optional)
        review_notice: Purpose and approval labels for a detached download.

    Returns:
        DXF file contents as bytes

    Example:
        >>> from structural_lib import dxf_export
        >>> dxf_bytes = dxf_export.quick_dxf_bytes(result.detailing)
        >>> # Save to file or send via API
        >>> with open("beam_detail.dxf", "wb") as f:
        ...     f.write(dxf_bytes)
    """
    import tempfile

    # Generate to temp file, read bytes, clean up
    with tempfile.NamedTemporaryFile(suffix=".dxf", delete=False) as tmp:
        tmp_path = tmp.name

    try:
        quick_dxf(
            detailing=detailing,
            output_path=tmp_path,
            include_title_block=include_title_block,
            project_name=project_name,
            review_notice=review_notice,
        )
        with open(tmp_path, "rb") as f:
            return f.read()
    finally:
        import os

        if os.path.exists(tmp_path):
            os.remove(tmp_path)


# =============================================================================
# CLI Interface
# =============================================================================


def _validate_cli_path(path: Path, label: str = "path") -> Path:
    """Resolve path and block relative path traversal outside cwd."""
    from pathlib import Path as _Path

    resolved = _Path(path).resolve()
    if not _Path(path).is_absolute():
        cwd = _Path.cwd().resolve()
        if not str(resolved).startswith(str(cwd)):
            raise ValueError(f"{label} must be within working directory: {path}")
    return resolved


def main() -> None:
    """Command-line interface for DXF generation."""
    import argparse
    import json
    from pathlib import Path

    parser = argparse.ArgumentParser(description="Generate beam detail DXF")
    parser.add_argument("input", help="JSON file with beam detailing data")
    parser.add_argument(
        "-o", "--output", default="beam_detail.dxf", help="Output DXF path"
    )

    args = parser.parse_args()

    input_path = _validate_cli_path(Path(args.input), "input")
    output_path = _validate_cli_path(Path(args.output), "output")

    # Load detailing data from JSON
    with open(str(input_path)) as f:
        data = json.load(f)

    # Convert JSON to BeamDetailingResult via create_beam_detailing
    detailing = create_beam_detailing(
        beam_id=data.get("beam_id", "B1"),
        story=data.get("story", "S1"),
        b=data.get("b", 230),
        D=data.get("D", 450),
        span=data.get("span", 4000),
        cover=data.get("cover", 25),
        fck=data.get("fck", 25),
        fy=data.get("fy", 500),
        ast_start=data.get("ast_start", 800),
        ast_mid=data.get("ast_mid", 1200),
        ast_end=data.get("ast_end", 800),
    )

    result_path = generate_beam_dxf(detailing, str(output_path))
    print(f"DXF generated: {result_path}")


if __name__ == "__main__":
    main()
