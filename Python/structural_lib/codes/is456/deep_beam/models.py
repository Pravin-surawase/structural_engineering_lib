# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Typed contracts for the bounded INDIA-2 Clause 29 deep-beam case."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum
from numbers import Real

__all__ = [
    "DeepBeamActionInput",
    "DeepBeamCheckStatus",
    "DeepBeamContractError",
    "DeepBeamGeometry",
    "DeepBeamLeverArmCase",
    "DeepBeamReinforcementInput",
    "DeepBeamSupportType",
    "DeepBeamTieLayout",
]


class DeepBeamContractError(ValueError):
    """Raised when an input is outside the frozen INDIA-2 deep-beam scope."""


class DeepBeamSupportType(StrEnum):
    """Support systems admitted by the first Clause 29 workflow."""

    SIMPLY_SUPPORTED = "simply_supported"


class DeepBeamLeverArmCase(StrEnum):
    """Normalized Clause 29.2 simply supported lever-arm branches."""

    RATIO_BELOW_ONE = "effective_span_to_depth_below_one"
    RATIO_ONE_TO_TWO = "effective_span_to_depth_from_one_to_below_two"


class DeepBeamCheckStatus(StrEnum):
    """Disposition for each bounded Clause 29 check and their composition."""

    PASS = "PASS"  # nosec B105
    FAIL = "FAIL"
    HOLD = "HOLD"


def _positive_finite(value: float, field_name: str, unit: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise DeepBeamContractError(f"{field_name} must be a real value in {unit}")
    normalized = float(value)
    if not math.isfinite(normalized) or normalized <= 0.0:
        raise DeepBeamContractError(
            f"{field_name} must be finite and positive in {unit}"
        )
    return normalized


def _nonnegative_finite(value: float, field_name: str, unit: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise DeepBeamContractError(f"{field_name} must be a real value in {unit}")
    normalized = float(value)
    if not math.isfinite(normalized) or normalized < 0.0:
        raise DeepBeamContractError(
            f"{field_name} must be finite and non-negative in {unit}"
        )
    return normalized


def _non_blank(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise DeepBeamContractError(f"{field_name} must be a non-blank string")
    return value.strip()


@dataclass(frozen=True)
class DeepBeamGeometry:
    """Caller-confirmed geometry and external bearing/nodal prerequisite.

    All dimensions are in mm. Only a simply supported, top-loaded, solid
    rectangular member without openings, dapped ends, or hanging action is
    admitted by the first INDIA-2 deep-beam workflow.
    """

    centre_to_centre_span_mm: float
    clear_span_mm: float
    overall_depth_mm: float
    beam_width_mm: float
    support_type: DeepBeamSupportType
    solid_rectangular_section: bool
    openings_present: bool
    dapped_ends_present: bool
    top_loaded: bool
    hanging_action_required: bool
    bearing_nodal_zone_verified: bool
    geometry_basis_reference: str
    bearing_nodal_zone_reference: str

    def __post_init__(self) -> None:
        for name in (
            "centre_to_centre_span_mm",
            "clear_span_mm",
            "overall_depth_mm",
            "beam_width_mm",
        ):
            object.__setattr__(
                self,
                name,
                _positive_finite(getattr(self, name), name, "mm"),
            )
        if self.clear_span_mm >= self.centre_to_centre_span_mm:
            raise DeepBeamContractError(
                "clear_span_mm must be less than centre_to_centre_span_mm"
            )
        if self.support_type is not DeepBeamSupportType.SIMPLY_SUPPORTED:
            raise DeepBeamContractError(
                "support_type must be DeepBeamSupportType.SIMPLY_SUPPORTED"
            )
        if self.solid_rectangular_section is not True:
            raise DeepBeamContractError(
                "solid_rectangular_section must be explicitly True"
            )
        if self.openings_present is not False:
            raise DeepBeamContractError("openings_present must be explicitly False")
        if self.dapped_ends_present is not False:
            raise DeepBeamContractError("dapped_ends_present must be explicitly False")
        if self.top_loaded is not True:
            raise DeepBeamContractError("top_loaded must be explicitly True")
        if self.hanging_action_required is not False:
            raise DeepBeamContractError(
                "hanging_action_required must be explicitly False"
            )
        if self.bearing_nodal_zone_verified is not True:
            raise DeepBeamContractError(
                "bearing_nodal_zone_verified must be explicitly True"
            )
        object.__setattr__(
            self,
            "geometry_basis_reference",
            _non_blank(self.geometry_basis_reference, "geometry_basis_reference"),
        )
        object.__setattr__(
            self,
            "bearing_nodal_zone_reference",
            _non_blank(
                self.bearing_nodal_zone_reference,
                "bearing_nodal_zone_reference",
            ),
        )


@dataclass(frozen=True)
class DeepBeamActionInput:
    """Geometry, material grades, and caller-supplied positive design moment."""

    geometry: DeepBeamGeometry
    concrete_grade_nmm2: float
    steel_grade_nmm2: float
    factored_positive_moment_knm: float
    action_basis_reference: str

    def __post_init__(self) -> None:
        if not isinstance(self.geometry, DeepBeamGeometry):
            raise DeepBeamContractError("geometry must be a DeepBeamGeometry")
        concrete_grade = _positive_finite(
            self.concrete_grade_nmm2,
            "concrete_grade_nmm2",
            "N/mm2",
        )
        if concrete_grade not in {
            20.0,
            25.0,
            30.0,
            35.0,
            40.0,
            45.0,
            50.0,
            55.0,
            60.0,
        }:
            raise DeepBeamContractError(
                "concrete_grade_nmm2 must be a standard M20-M60 grade"
            )
        steel_grade = _positive_finite(
            self.steel_grade_nmm2,
            "steel_grade_nmm2",
            "N/mm2",
        )
        if steel_grade not in {415.0, 500.0}:
            raise DeepBeamContractError(
                "steel_grade_nmm2 must be Fe415 or Fe500 for this route"
            )
        object.__setattr__(self, "concrete_grade_nmm2", concrete_grade)
        object.__setattr__(self, "steel_grade_nmm2", steel_grade)
        object.__setattr__(
            self,
            "factored_positive_moment_knm",
            _positive_finite(
                self.factored_positive_moment_knm,
                "factored_positive_moment_knm",
                "kN m",
            ),
        )
        object.__setattr__(
            self,
            "action_basis_reference",
            _non_blank(self.action_basis_reference, "action_basis_reference"),
        )


@dataclass(frozen=True)
class DeepBeamTieLayout:
    """Straight, uncoated parallel bars on an aligned grid, all dimensions in mm.

    Each centre is (x from the left web face, y above the tension face).
    End distances run from each inner bearing face to the concrete end,
    including any projection beyond the full, centred bearing.
    """

    bar_centres_mm: tuple[tuple[float, float], ...]
    nominal_cover_mm: float
    maximum_aggregate_size_mm: float
    left_support_width_mm: float
    right_support_width_mm: float
    left_end_distance_mm: float
    right_end_distance_mm: float

    def __post_init__(self) -> None:
        for name in (
            "nominal_cover_mm",
            "maximum_aggregate_size_mm",
            "left_support_width_mm",
            "right_support_width_mm",
            "left_end_distance_mm",
            "right_end_distance_mm",
        ):
            object.__setattr__(
                self, name, _positive_finite(getattr(self, name), name, "mm")
            )
        if (
            self.left_end_distance_mm < self.left_support_width_mm
            or self.right_end_distance_mm < self.right_support_width_mm
        ):
            raise DeepBeamContractError(
                "Each concrete end must contain its full support width"
            )
        if (
            not isinstance(self.bar_centres_mm, (list, tuple))
            or not self.bar_centres_mm
        ):
            raise DeepBeamContractError("bar_centres_mm requires x,y pairs")
        points = []
        for pair in self.bar_centres_mm:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                raise DeepBeamContractError(
                    "Each bar_centres_mm entry must contain x and y"
                )
            points.append(
                (
                    _nonnegative_finite(pair[0], "x", "mm"),
                    _nonnegative_finite(pair[1], "y", "mm"),
                )
            )
        object.__setattr__(self, "bar_centres_mm", tuple(points))

    def check_schedule(
        self, geometry: DeepBeamGeometry, count: int, furthest_mm: float
    ) -> None:
        if len(self.bar_centres_mm) != count:
            raise DeepBeamContractError("bar_centres_mm must match main_bar_count")
        if max(y for _, y in self.bar_centres_mm) != furthest_mm:
            raise DeepBeamContractError(
                "Furthest main bar centre conflicts with bar_centres_mm"
            )
        centres = (
            geometry.clear_span_mm
            + (self.left_support_width_mm + self.right_support_width_mm) / 2
        )
        if not math.isclose(
            centres, geometry.centre_to_centre_span_mm, rel_tol=0, abs_tol=1e-8
        ):
            raise DeepBeamContractError(
                "Centred support widths conflict with the clear and centre spans"
            )


@dataclass(frozen=True)
class DeepBeamReinforcementInput:
    """Caller-provided positive tie, anchorage, and side-face reinforcement.

    Bar diameters, spacings, tension-face distance, and support embedments are
    in mm. The furthest distance refers to a bar centre. Areas are computed; this contract never selects bars. Bundles and
    splices are outside the first INDIA-2 deep-beam route.
    """

    action: DeepBeamActionInput
    main_bar_count: int
    main_bar_diameter_mm: float
    furthest_main_bar_from_tension_face_mm: float
    main_bars_continuous_between_supports: bool
    main_bars_bundled: bool
    main_bar_splices_present: bool
    left_support_embedment_mm: float
    right_support_embedment_mm: float
    face_grid_count: int
    vertical_side_bar_diameter_mm: float
    vertical_side_bar_spacing_mm: float
    horizontal_side_bar_diameter_mm: float
    horizontal_side_bar_spacing_mm: float
    reinforcement_basis_reference: str
    tie_layout: DeepBeamTieLayout | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.action, DeepBeamActionInput):
            raise DeepBeamContractError("action must be a DeepBeamActionInput")
        if (
            isinstance(self.main_bar_count, bool)
            or not isinstance(self.main_bar_count, int)
            or self.main_bar_count <= 0
        ):
            raise DeepBeamContractError("main_bar_count must be a positive integer")
        for name in (
            "main_bar_diameter_mm",
            "furthest_main_bar_from_tension_face_mm",
            "vertical_side_bar_diameter_mm",
            "vertical_side_bar_spacing_mm",
            "horizontal_side_bar_diameter_mm",
            "horizontal_side_bar_spacing_mm",
        ):
            object.__setattr__(
                self,
                name,
                _positive_finite(getattr(self, name), name, "mm"),
            )
        if self.tie_layout is not None:
            if not isinstance(self.tie_layout, DeepBeamTieLayout):
                raise DeepBeamContractError("tie_layout must be a DeepBeamTieLayout")
            self.tie_layout.check_schedule(
                self.action.geometry,
                self.main_bar_count,
                self.furthest_main_bar_from_tension_face_mm,
            )
        for name in ("left_support_embedment_mm", "right_support_embedment_mm"):
            object.__setattr__(
                self,
                name,
                _nonnegative_finite(getattr(self, name), name, "mm"),
            )
        if not isinstance(self.main_bars_continuous_between_supports, bool):
            raise DeepBeamContractError(
                "main_bars_continuous_between_supports must be a boolean"
            )
        if self.main_bars_bundled is not False:
            raise DeepBeamContractError("main_bars_bundled must be explicitly False")
        if self.main_bar_splices_present is not False:
            raise DeepBeamContractError(
                "main_bar_splices_present must be explicitly False"
            )
        if (
            isinstance(self.face_grid_count, bool)
            or not isinstance(self.face_grid_count, int)
            or self.face_grid_count not in {1, 2}
        ):
            raise DeepBeamContractError("face_grid_count must be integer 1 or 2")
        required_grid_count = 2 if self.action.geometry.beam_width_mm > 200.0 else 1
        if self.face_grid_count != required_grid_count:
            raise DeepBeamContractError(
                f"face_grid_count must be {required_grid_count} for the supplied "
                "beam_width_mm"
            )
        if (
            self.vertical_side_bar_diameter_mm > 16.0
            or self.horizontal_side_bar_diameter_mm > 16.0
        ):
            raise DeepBeamContractError(
                "side-face bar diameter must not exceed 16 mm for the Clause "
                "32.5 deformed-bar minimum-ratio category"
            )
        object.__setattr__(
            self,
            "reinforcement_basis_reference",
            _non_blank(
                self.reinforcement_basis_reference,
                "reinforcement_basis_reference",
            ),
        )
