# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""
3D Geometry Module — Coordinate Computation for Visualization

This module provides dataclasses and functions for computing 3D coordinates
of reinforcement elements. It bridges the structural design output (from
detailing.py) to visual representation (for Three.js/WebGL).

Core Concept:
    Structural design gives us WHAT: "4-16φ bars at 100mm spacing"
    This module adds WHERE: [(x1,y1,z1), (x2,y2,z2), ...]

Coordinate System (Right-hand rule):
    - X: Along beam span (0 = left support, +X = right)
    - Y: Beam width (0 = center, +Y = front face)
    - Z: Beam height (0 = soffit, +Z = up)

Units:
    - All coordinates in millimeters (mm)
    - Angles in radians
    - Consistent with IS 456 detailing conventions

JSON Schema:
    The to_dict() methods produce JSON compatible with:
    - Three.js BufferGeometry
    - react-three-fiber components
    - WebGL visualization pipelines

Example:
    >>> from structural_lib.visualization.geometry_3d import (
    ...     Point3D, compute_rebar_positions
    ... )
    >>> positions = compute_rebar_positions(
    ...     beam_width=300, beam_depth=450, cover=40,
    ...     bar_count=4, bar_dia=16, stirrup_dia=8, is_top=False
    ... )
    >>> print(positions[0])  # First bar position
    Point3D(x=0.0, y=-94.0, z=56.0)

References:
    - IS 456:2000, Cl 26.3 (Bar spacing requirements)
    - SP 34:1987, Section 3 (Detailing conventions)
    - Three.js BufferGeometry documentation
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field
from numbers import Real
from typing import TYPE_CHECKING

from structural_lib.beam.reinforcement import _has_single_hoop_geometry
from structural_lib.codes.is456.beam.detailing import BeamDetailingWithStirrupStations
from structural_lib.codes.is13920.beam_detailing import SeismicBeamDetailing

if TYPE_CHECKING:
    from structural_lib.codes.is456.beam.detailing import BeamDetailingResult
    from structural_lib.core.models import BeamGeometry


__all__ = [
    # Core dataclasses
    "Point3D",
    "RebarSegment",
    "RebarPath",
    "StirrupLoop",
    "Beam3DGeometry",
    "BuildingBeam3D",
    "Building3DGeometry",
    # Computation functions
    "compute_rebar_positions",
    "compute_stirrup_path",
    "compute_stirrup_positions",
    "compute_beam_outline",
    "beam_to_3d_geometry",
    "building_to_3d_geometry",
]


def _require_finite_real(name: str, value: object) -> float:
    """Return one finite geometry scalar without accepting bool."""
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a finite real number")
    normalized = float(value)
    if not math.isfinite(normalized):
        raise ValueError(f"{name} must be a finite real number")
    return normalized


def _require_positive_finite_dimension(name: str, value: object) -> float:
    """Return one usable geometry dimension without accepting bool or NaN."""
    normalized = _require_finite_real(name, value)
    if normalized <= 0.0:
        raise ValueError(f"{name} must be finite and greater than zero")
    return normalized


# =============================================================================
# Core Dataclasses
# =============================================================================


@dataclass(frozen=True, slots=True)
class Point3D:
    """
    Immutable 3D point in millimeters.

    Coordinate System:
        - x: Along beam span (longitudinal)
        - y: Beam width (transverse, +y = front)
        - z: Beam height (vertical, +z = up)

    Attributes:
        x: X-coordinate in mm (along span)
        y: Y-coordinate in mm (across width)
        z: Z-coordinate in mm (height)

    Example:
        >>> p = Point3D(0.0, 50.0, 100.0)
        >>> p.to_tuple()
        (0.0, 50.0, 100.0)
    """

    x: float
    y: float
    z: float

    def to_tuple(self) -> tuple[float, float, float]:
        """Return (x, y, z) tuple for array operations."""
        return (self.x, self.y, self.z)

    def to_dict(self) -> dict[str, float]:
        """Return JSON-serializable dict."""
        return {"x": round(self.x, 2), "y": round(self.y, 2), "z": round(self.z, 2)}

    def __add__(self, other: Point3D) -> Point3D:
        """Vector addition."""
        return Point3D(self.x + other.x, self.y + other.y, self.z + other.z)

    def __sub__(self, other: Point3D) -> Point3D:
        """Vector subtraction."""
        return Point3D(self.x - other.x, self.y - other.y, self.z - other.z)

    def scale(self, factor: float) -> Point3D:
        """Scale point by factor."""
        return Point3D(self.x * factor, self.y * factor, self.z * factor)

    def distance_to(self, other: Point3D) -> float:
        """Euclidean distance to another point."""
        dx = self.x - other.x
        dy = self.y - other.y
        dz = self.z - other.z
        return math.sqrt(dx * dx + dy * dy + dz * dz)


@dataclass(frozen=True, slots=True)
class RebarSegment:
    """
    A single straight segment of a reinforcement bar.

    Used for bends, hooks, and lap splices where the rebar changes direction.
    For straight bars, use RebarPath with a single segment.

    Attributes:
        start: Start point of segment
        end: End point of segment
        diameter: Bar diameter in mm
        segment_type: "straight", "bend", "hook_90", "hook_135", "hook_180"

    Example:
        >>> seg = RebarSegment(
        ...     start=Point3D(0, 50, 52),
        ...     end=Point3D(4000, 50, 52),
        ...     diameter=16.0,
        ...     segment_type="straight"
        ... )
    """

    start: Point3D
    end: Point3D
    diameter: float
    segment_type: str = "straight"

    @property
    def length(self) -> float:
        """Calculate segment length in mm."""
        return self.start.distance_to(self.end)

    def to_dict(self) -> dict:
        """Return JSON-serializable dict for Three.js."""
        return {
            "start": self.start.to_dict(),
            "end": self.end.to_dict(),
            "diameter": round(self.diameter, 1),
            "type": self.segment_type,
            "length": round(self.length, 1),
        }


@dataclass
class RebarPath:
    """
    Complete path of a reinforcement bar with multiple segments.

    A rebar path can consist of:
    - Single straight segment (most common)
    - Multiple segments for bent-up bars
    - Hooks at ends for anchorage

    Attributes:
        bar_id: Unique identifier (e.g., "B1", "T2")
        segments: List of RebarSegment making up the bar
        diameter: Bar diameter in mm
        bar_type: "bottom", "top", "side", "bent_up"
        zone: "start", "mid", "end", or "full" for continuous bars

    Example:
        >>> path = RebarPath(
        ...     bar_id="B1",
        ...     segments=[straight_segment, hook_segment],
        ...     diameter=16.0,
        ...     bar_type="bottom",
        ...     zone="full"
        ... )
    """

    bar_id: str
    segments: list[RebarSegment]
    diameter: float
    bar_type: str = "bottom"
    zone: str = "full"

    @property
    def total_length(self) -> float:
        """Sum of the straight segment lengths in mm."""
        return sum(seg.length for seg in self.segments)

    @property
    def start_point(self) -> Point3D:
        """Starting point of bar path."""
        return self.segments[0].start if self.segments else Point3D(0, 0, 0)

    @property
    def end_point(self) -> Point3D:
        """Ending point of bar path."""
        return self.segments[-1].end if self.segments else Point3D(0, 0, 0)

    def to_dict(self) -> dict:
        """Return JSON-serializable dict for Three.js."""
        return {
            "barId": self.bar_id,
            "segments": [seg.to_dict() for seg in self.segments],
            "diameter": round(self.diameter, 1),
            "barType": self.bar_type,
            "zone": self.zone,
            "totalLength": round(self.total_length, 1),
        }


@dataclass
class StirrupLoop:
    """
    One closed stirrup centreline polygon.

    The preview draws the Y-Z polygon at a specific X position. The leg
    count and hook type are labels on the serialized loop.

    Coordinate System:
        - position_x: Location along beam span where stirrup is placed
        - path: 2D points in Y-Z plane forming the closed loop

    Attributes:
        position_x: X-coordinate along span (mm)
        path: List of Point3D forming closed loop corners
        diameter: Stirrup bar diameter (mm)
        legs: Number of legs declared for the loop (default 2)
        hook_type: "90" or "135" (seismic)

    Example:
        >>> stirrup = StirrupLoop(
        ...     position_x=150,
        ...     path=[corner1, corner2, corner3, corner4],
        ...     diameter=8.0,
        ...     legs=2,
        ...     hook_type="135"
        ... )
    """

    position_x: float
    path: list[Point3D]
    diameter: float
    legs: int = 2
    hook_type: str = "90"

    @property
    def perimeter(self) -> float:
        """Sum the straight polygon edge lengths in mm."""
        if len(self.path) < 2:
            return 0.0
        total = 0.0
        for i in range(len(self.path)):
            next_i = (i + 1) % len(self.path)
            total += self.path[i].distance_to(self.path[next_i])
        return total

    def to_dict(self) -> dict:
        """Return JSON-serializable dict for Three.js."""
        return {
            "positionX": round(self.position_x, 1),
            "path": [p.to_dict() for p in self.path],
            "diameter": round(self.diameter, 1),
            "legs": self.legs,
            "hookType": self.hook_type,
            "perimeter": round(self.perimeter, 1),
        }


@dataclass
class Beam3DGeometry:
    """
    Complete 3D geometry for a beam section ready for visualization.

    This is the primary output dataclass that aggregates all geometric
    information needed to render a beam in Three.js or similar.

    Attributes:
        beam_id: Unique beam identifier
        story: Story/floor identifier
        dimensions: Beam dimensions {b, D, span} in mm
        concrete_outline: 8 corner points of beam bounding box
        rebars: List of all RebarPath objects
        stirrups: List of all StirrupLoop objects
        metadata: Additional info (fck, fy, cover, etc.)

    Example:
        >>> geometry = Beam3DGeometry(
        ...     beam_id="B1",
        ...     story="GF",
        ...     dimensions={"b": 300, "D": 450, "span": 4000},
        ...     concrete_outline=[...],
        ...     rebars=[bottom_bars, top_bars],
        ...     stirrups=[...],
        ...     metadata={"fck": 25, "fy": 500}
        ... )
        >>> json_data = geometry.to_dict()  # For Three.js
    """

    beam_id: str
    story: str
    dimensions: dict[str, float]
    concrete_outline: list[Point3D]
    rebars: list[RebarPath]
    stirrups: list[StirrupLoop]
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        """
        Return complete JSON-serializable dict for Three.js.

        JSON Schema follows BeamGeometry3D contract for TypeScript.
        """
        return {
            "beamId": self.beam_id,
            "story": self.story,
            "dimensions": self.dimensions,
            "concreteOutline": [p.to_dict() for p in self.concrete_outline],
            "rebars": [r.to_dict() for r in self.rebars],
            "stirrups": [s.to_dict() for s in self.stirrups],
            "metadata": self.metadata,
            "version": "1.0.0",
        }


@dataclass(frozen=True, slots=True)
class BuildingBeam3D:
    """Line representation of a beam in building context."""

    beam_id: str
    story: str
    frame_type: str
    start: Point3D
    end: Point3D

    def to_dict(self) -> dict:
        return {
            "beamId": self.beam_id,
            "story": self.story,
            "frameType": self.frame_type,
            "start": self.start.to_dict(),
            "end": self.end.to_dict(),
        }


@dataclass
class Building3DGeometry:
    """Building-level geometry for multi-beam visualization."""

    beams: list[BuildingBeam3D]
    bounding_box: dict[str, float]
    center: Point3D
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "beams": [beam.to_dict() for beam in self.beams],
            "boundingBox": self.bounding_box,
            "center": self.center.to_dict(),
            "metadata": self.metadata,
            "version": "1.0.0",
        }


# =============================================================================
# Coordinate Computation Functions
# =============================================================================


def building_to_3d_geometry(
    beams: Iterable[BeamGeometry],
    *,
    unit_scale: float = 1000.0,
    include_frame_types: tuple[str, ...] | None = None,
) -> Building3DGeometry:
    """Build line geometry for a multi-beam building view.

    Args:
        beams: Iterable of BeamGeometry (coordinates typically in meters).
        unit_scale: Positive finite millimetres per source unit (default 1000).
        include_frame_types: Optional filter for frame types ("beam", "column", "brace").

    Returns:
        Building3DGeometry with line segments, bounding box, and center.

    Raises:
        TypeError: An input is not a canonical BeamGeometry.
        ValueError: The scale is invalid or no member is selected.
    """
    from structural_lib.core.models import BeamGeometry as BeamGeometryModel

    unit_scale = _require_positive_finite_dimension("unit_scale", unit_scale)
    beam_list: list[BuildingBeam3D] = []

    for beam in beams:
        if not isinstance(beam, BeamGeometryModel):
            raise TypeError("Every building member must be a BeamGeometry.")
        frame_type = str(beam.frame_type.value)
        if include_frame_types and frame_type not in include_frame_types:
            continue

        start = Point3D(
            beam.point1.x * unit_scale,
            beam.point1.y * unit_scale,
            beam.point1.z * unit_scale,
        )
        end = Point3D(
            beam.point2.x * unit_scale,
            beam.point2.y * unit_scale,
            beam.point2.z * unit_scale,
        )

        beam_list.append(
            BuildingBeam3D(
                beam_id=beam.id,
                story=beam.story,
                frame_type=frame_type,
                start=start,
                end=end,
            )
        )

    if not beam_list:
        raise ValueError("No beams provided for building geometry")

    min_x = min(min(b.start.x, b.end.x) for b in beam_list)
    max_x = max(max(b.start.x, b.end.x) for b in beam_list)
    min_y = min(min(b.start.y, b.end.y) for b in beam_list)
    max_y = max(max(b.start.y, b.end.y) for b in beam_list)
    min_z = min(min(b.start.z, b.end.z) for b in beam_list)
    max_z = max(max(b.start.z, b.end.z) for b in beam_list)

    center = Point3D(
        (min_x + max_x) / 2,
        (min_y + max_y) / 2,
        (min_z + max_z) / 2,
    )

    bounding_box = {
        "min_x": round(min_x, 3),
        "max_x": round(max_x, 3),
        "min_y": round(min_y, 3),
        "max_y": round(max_y, 3),
        "min_z": round(min_z, 3),
        "max_z": round(max_z, 3),
    }

    return Building3DGeometry(
        beams=beam_list,
        bounding_box=bounding_box,
        center=center,
        metadata={
            "unitScale": unit_scale,
            "beamCount": len(beam_list),
        },
    )


def compute_rebar_positions(
    beam_width: float,
    beam_depth: float,
    cover: float,
    bar_count: int,
    bar_dia: float,
    stirrup_dia: float,
    is_top: bool = False,
    layers: int = 1,
) -> list[Point3D]:
    """
    Compute Y-Z positions for main bars in a beam cross-section.

    This function calculates where each bar is placed in the Y-Z plane
    (cross-section view). The X coordinate is 0; caller extends along span.

    Coordinate System:
        - Y: Across beam width (-width/2 to +width/2, center = 0)
        - Z: Beam height (0 = soffit, D = top)

    Args:
        beam_width: Beam width b (mm)
        beam_depth: Beam depth D (mm)
        cover: Clear cover (mm)
        bar_count: Total number of bars
        bar_dia: Main bar diameter (mm)
        stirrup_dia: Stirrup diameter (mm)
        is_top: True for top bars, False for bottom bars
        layers: Positive number of available layers (default 1)

    Returns:
        List of Point3D positions (x=0) for each bar

    Raises:
        ValueError: If geometry inputs are invalid or bars cannot fit.

    Example:
        >>> positions = compute_rebar_positions(
        ...     beam_width=300, beam_depth=450, cover=40,
        ...     bar_count=4, bar_dia=16, stirrup_dia=8, is_top=False
        ... )
        >>> len(positions)
        4
        >>> positions[0].z  # First bar Z (near soffit)
        56.0  # cover + stirrup_dia + bar_dia/2

    Spacing in this preview describes the drawn geometry.
    """
    if bar_count <= 0:
        return []

    beam_width = _require_positive_finite_dimension("beam_width", beam_width)
    beam_depth = _require_positive_finite_dimension("beam_depth", beam_depth)
    cover = _require_finite_real("cover", cover)
    bar_dia = _require_positive_finite_dimension("bar_dia", bar_dia)
    stirrup_dia = _require_positive_finite_dimension("stirrup_dia", stirrup_dia)
    if cover < 0:
        raise ValueError("cover must be non-negative.")
    if layers <= 0:
        raise ValueError("layers must be at least 1.")

    # Calculate Z position (height from soffit)
    edge_distance = cover + stirrup_dia + bar_dia / 2

    if is_top:
        # Top bars: measure down from top
        z_base = beam_depth - edge_distance
    else:
        # Bottom bars: measure up from soffit
        z_base = edge_distance

    # Layer spacing (if multi-layer)
    layer_spacing = bar_dia + 25
    available_depth = beam_depth - 2 * edge_distance

    # Calculate Y positions (across width)
    # Available width between stirrups
    available_width = beam_width - 2 * (cover + stirrup_dia) - bar_dia
    if available_width < 0:
        raise ValueError(
            "beam_width is too small for the specified cover/stirrup/bar diameters."
        )

    # Distribute bars across layers
    bars_per_layer = math.ceil(bar_count / layers) if layers > 0 else bar_count
    positions: list[Point3D] = []
    bar_index = 0

    for layer_num in range(layers):
        # Z for this layer
        if is_top:
            z = z_base - layer_num * layer_spacing
        else:
            z = z_base + layer_num * layer_spacing

        # Number of bars in this layer
        bars_this_layer = min(bars_per_layer, bar_count - bar_index)
        if bars_this_layer <= 0:
            break
        if layer_num * layer_spacing > available_depth:
            raise ValueError(
                "beam_depth is too small for the specified cover and bar layers."
            )

        # Y positions for this layer
        if bars_this_layer == 1:
            y_positions = [0.0]  # Single bar at center
        else:
            # Distribute evenly across available width
            # Y goes from -width/2 + edge to +width/2 - edge
            y_start = -available_width / 2
            y_spacing = available_width / (bars_this_layer - 1)
            if y_spacing < bar_dia:
                raise ValueError(
                    "beam_width is too small to place the bars without overlap."
                )
            y_positions = [y_start + i * y_spacing for i in range(bars_this_layer)]

        for y in y_positions:
            positions.append(Point3D(x=0.0, y=round(y, 2), z=round(z, 2)))
            bar_index += 1

    return positions


def compute_stirrup_path(
    beam_width: float,
    beam_depth: float,
    cover: float,
    stirrup_dia: float,
    position_x: float,
    legs: int = 2,
) -> list[Point3D]:
    """
    Compute the corner points of a stirrup in the Y-Z plane.

    Returns four centreline corners for one closed two-leg loop.
    Points are in counter-clockwise order starting from bottom-left.

    Args:
        beam_width: Beam width b (mm)
        beam_depth: Beam depth D (mm)
        cover: Clear cover (mm)
        stirrup_dia: Stirrup bar diameter (mm)
        position_x: X position along span (mm)
        legs: Number of stirrup legs. Only a two-leg closed loop is supported.

    Returns:
        List of Point3D forming closed stirrup loop

    Example:
        >>> path = compute_stirrup_path(
        ...     beam_width=300, beam_depth=450, cover=40,
        ...     stirrup_dia=8, position_x=150, legs=2
        ... )
        >>> len(path)  # 4 corners for rectangular stirrup
        4

    Raises:
        ValueError: If any geometry input is invalid or a multi-leg arrangement
            is requested. This return type represents one closed loop and
            cannot truthfully encode disconnected internal legs.
    """
    beam_width = _require_positive_finite_dimension("beam_width", beam_width)
    beam_depth = _require_positive_finite_dimension("beam_depth", beam_depth)
    cover = _require_finite_real("cover", cover)
    stirrup_dia = _require_positive_finite_dimension("stirrup_dia", stirrup_dia)
    position_x = _require_finite_real("position_x", position_x)
    if cover < 0:
        raise ValueError("cover must be finite and non-negative")
    if not _has_single_hoop_geometry(legs):
        raise ValueError(
            "legs must be 2; multi-leg stirrup geometry is not represented "
            "by one closed path"
        )

    # Inner dimensions (inside stirrup)
    half_width = beam_width / 2

    # Stirrup corners (centerline of stirrup bar)
    # Cover is to concrete face; stirrup centerline is cover + dia/2
    y_outer = half_width - cover - stirrup_dia / 2
    z_bottom = cover + stirrup_dia / 2
    z_top = beam_depth - cover - stirrup_dia / 2
    if y_outer <= 0 or z_top <= z_bottom:
        raise ValueError(
            "beam dimensions must contain the declared cover and stirrup diameter"
        )

    # Corner points (counter-clockwise from bottom-left)
    corners = [
        Point3D(position_x, -y_outer, z_bottom),  # Bottom-left
        Point3D(position_x, y_outer, z_bottom),  # Bottom-right
        Point3D(position_x, y_outer, z_top),  # Top-right
        Point3D(position_x, -y_outer, z_top),  # Top-left
    ]

    return corners


def compute_stirrup_positions(
    span: float,
    stirrup_spacing_start: float,
    stirrup_spacing_mid: float,
    stirrup_spacing_end: float,
    zone_length: float | None = None,
) -> list[float]:
    """
    Compute X positions for stirrups along beam span.

    Beam is divided into three zones:
    - Start zone (0 to zone_length): Closer spacing
    - Mid zone (zone_length to span - zone_length): Normal spacing
    - End zone (span - zone_length to span): Closer spacing

    Args:
        span: Beam span length (mm)
        stirrup_spacing_start: Spacing in start zone (mm)
        stirrup_spacing_mid: Spacing in mid zone (mm)
        stirrup_spacing_end: Spacing in end zone (mm)
        zone_length: Length of start/end zones (default: span/4)

    Returns:
        List of X positions for stirrup placement

    Raises:
        ValueError: If span, spacing or an explicit zone length is nonpositive
            or nonfinite.

    Example:
        >>> positions = compute_stirrup_positions(
        ...     span=4000,
        ...     stirrup_spacing_start=100,
        ...     stirrup_spacing_mid=150,
        ...     stirrup_spacing_end=100
        ... )
        >>> positions[0]  # First stirrup near support
        50.0  # Half of first spacing from face

    Reference:
        IS 456:2000, Cl 26.5.1.5 (stirrup spacing requirements)
    """
    return [
        x
        for x, _ in _zoned_stirrup_positions(
            span,
            stirrup_spacing_start,
            stirrup_spacing_mid,
            stirrup_spacing_end,
            zone_length,
        )
    ]


def _zoned_stirrup_positions(
    span: float,
    spacing_start: float,
    spacing_mid: float,
    spacing_end: float,
    zone_length: float | None,
) -> Iterable[tuple[float, int]]:
    span = _require_positive_finite_dimension("span", span)
    spacing_start = _require_positive_finite_dimension(
        "stirrup_spacing_start", spacing_start
    )
    spacing_mid = _require_positive_finite_dimension("stirrup_spacing_mid", spacing_mid)
    spacing_end = _require_positive_finite_dimension("stirrup_spacing_end", spacing_end)
    if zone_length is None:
        zone_length = span / 4
    else:
        zone_length = _require_positive_finite_dimension("zone_length", zone_length)
    zone_length = min(zone_length, span / 2)

    x = spacing_start / 2
    zones = (
        (zone_length, spacing_start),
        (span - zone_length, spacing_mid),
        (span - spacing_end / 2, spacing_end),
    )
    for zone_index, (limit, spacing) in enumerate(zones):
        while x < limit:
            yield round(x, 1), zone_index
            x += spacing


def compute_beam_outline(
    beam_width: float,
    beam_depth: float,
    span: float,
) -> list[Point3D]:
    """
    Compute 8 corner points of beam bounding box.

    Returns corners in a specific order for Three.js BoxGeometry:
    [0-3: bottom face, 4-7: top face]

    Args:
        beam_width: Beam width b (mm)
        beam_depth: Beam depth D (mm)
        span: Beam span length (mm)

    Returns:
        List of 8 Point3D corners

    Example:
        >>> corners = compute_beam_outline(300, 450, 4000)
        >>> len(corners)
        8
        >>> corners[0]  # Bottom-left-front at x=0
        Point3D(x=0.0, y=-150.0, z=0.0)
    """
    beam_width = _require_positive_finite_dimension("beam_width", beam_width)
    beam_depth = _require_positive_finite_dimension("beam_depth", beam_depth)
    span = _require_positive_finite_dimension("span", span)
    half_width = beam_width / 2

    # Bottom face (z=0), counter-clockwise from front-left
    bottom = [
        Point3D(0.0, -half_width, 0.0),  # Front-left
        Point3D(0.0, half_width, 0.0),  # Back-left
        Point3D(span, half_width, 0.0),  # Back-right
        Point3D(span, -half_width, 0.0),  # Front-right
    ]

    # Top face (z=D), same order
    top = [
        Point3D(0.0, -half_width, beam_depth),
        Point3D(0.0, half_width, beam_depth),
        Point3D(span, half_width, beam_depth),
        Point3D(span, -half_width, beam_depth),
    ]

    return bottom + top


def beam_to_3d_geometry(
    detailing: BeamDetailingResult,
    is_seismic: bool = False,
) -> Beam3DGeometry:
    """
    Convert BeamDetailingResult to complete 3D geometry.

    This is the main integration function that takes structural
    design output and produces visualization-ready geometry.

    Args:
        detailing: BeamDetailingResult with three longitudinal and stirrup zones
        is_seismic: Use the 135° hook label when true, 90° by default

    Returns:
        Beam3DGeometry ready for JSON serialization

    Example:
        >>> from structural_lib.codes.is456.beam.detailing import create_beam_detailing
        >>> detailing = create_beam_detailing(...)
        >>> geometry = beam_to_3d_geometry(detailing)
        >>> json_data = geometry.to_dict()  # For Three.js

    Note:
        Currently generates simplified geometry with:
        - Straight bars (no hooks/bends)
        - Zone bars deduplicated (mid zone treated as full-length)
        - One two-leg stirrup loop per station, using explicit stations when supplied
    """
    from structural_lib.services.bbs import (
        _layout_links,
        _require_zone_output_geometry,
        _side_face_centres,
    )

    if (
        detailing.design_accepted is True
        or detailing.verified_layout_sha256 is not None
    ):
        _require_zone_output_geometry(detailing)
    b = detailing.b
    D = detailing.D
    span = detailing.span
    cover = detailing.cover

    # Concrete outline
    concrete_outline = compute_beam_outline(b, D, span)
    if len(detailing.stirrups) != 3:
        raise ValueError(
            f"Expected 3 stirrup zones (start, mid, end), got {len(detailing.stirrups)}"
        )

    # Generate rebar paths
    rebars: list[RebarPath] = []
    bar_id_counter = 0

    def add_zone_rebars(
        arrangements: list,
        bar_type: str,
        is_top: bool,
    ) -> None:
        nonlocal bar_id_counter
        seen_positions: set[tuple[float, float]] = set()

        zone_specs = [
            (1, "full"),  # mid zone as canonical full-length bars
            (0, "start"),
            (2, "end"),
        ]

        for zone_idx, zone_label in zone_specs:
            if zone_idx >= len(arrangements):
                continue

            bar_arr = arrangements[zone_idx]
            if bar_arr.count <= 0:
                continue

            positions = compute_rebar_positions(
                beam_width=b,
                beam_depth=D,
                cover=cover,
                bar_count=bar_arr.count,
                bar_dia=bar_arr.diameter,
                stirrup_dia=detailing.stirrups[0].diameter,
                is_top=is_top,
                layers=bar_arr.layers,
            )

            for pos in positions:
                key = (round(pos.y, 2), round(pos.z, 2))
                if key in seen_positions:
                    continue
                seen_positions.add(key)
                bar_id_counter += 1

                start = Point3D(0.0, pos.y, pos.z)
                end = Point3D(span, pos.y, pos.z)
                segment = RebarSegment(start, end, bar_arr.diameter, "straight")
                path = RebarPath(
                    bar_id=f"{'T' if is_top else 'B'}{bar_id_counter}",
                    segments=[segment],
                    diameter=bar_arr.diameter,
                    bar_type=bar_type,
                    zone=zone_label,
                )
                rebars.append(path)

    # Process bottom and top bars (deduplicate across zones)
    add_zone_rebars(detailing.bottom_bars, bar_type="bottom", is_top=False)
    add_zone_rebars(detailing.top_bars, bar_type="top", is_top=True)

    for x, height, diameter in _side_face_centres(detailing):
        y = x - b / 2
        segment = RebarSegment(
            Point3D(0, y, height), Point3D(span, y, height), diameter
        )
        bar_id_counter += 1
        rebars.append(RebarPath(f"S{bar_id_counter}", [segment], diameter, "side"))

    # A seismic layout already specifies its hook type.
    is_seismic = is_seismic or isinstance(detailing, SeismicBeamDetailing)
    stirrups: list[StirrupLoop] = []
    for x_pos, zone_index in _layout_links(detailing):
        stirrup_info = detailing.stirrups[zone_index]
        path = compute_stirrup_path(
            beam_width=b,
            beam_depth=D,
            cover=cover,
            stirrup_dia=stirrup_info.diameter,
            position_x=x_pos,
            legs=stirrup_info.legs,
        )
        stirrup = StirrupLoop(
            position_x=x_pos,
            path=path,
            diameter=stirrup_info.diameter,
            legs=stirrup_info.legs,
            hook_type="135" if is_seismic else "90",
        )
        stirrups.append(stirrup)

    # Metadata
    metadata = {
        "cover": cover,
        "ldTension": detailing.ld_tension,
        "ldCompression": detailing.ld_compression,
        "lapLength": detailing.lap_length,
        "isSeismic": is_seismic,
        "stationBasis": (
            "explicit"
            if isinstance(detailing, BeamDetailingWithStirrupStations)
            else "zone_estimate"
        ),
        "isValid": detailing.is_valid and detailing.design_accepted is not False,
        "remarks": detailing.remarks,
    }

    return Beam3DGeometry(
        beam_id=detailing.beam_id,
        story=detailing.story,
        dimensions={"b": b, "D": D, "span": span},
        concrete_outline=concrete_outline,
        rebars=rebars,
        stirrups=stirrups,
        metadata=metadata,
    )
