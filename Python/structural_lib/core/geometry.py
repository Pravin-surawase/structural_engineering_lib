"""Code-agnostic geometry definitions.

Cross-section geometry classes used by all design codes.
These are pure geometric calculations - no code-specific logic.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from math import hypot
from typing import Literal

from structural_lib.core.validation import (
    require_nonnegative_real,
    require_positive_real,
)


def circle_inside_rounded_rectangle(
    x_mm: float,
    y_mm: float,
    radius_mm: float,
    left_mm: float,
    right_mm: float,
    top_mm: float,
    bottom_mm: float,
    corner_radius_mm: float,
) -> bool:
    """Contain a circle within a rounded rectangle, including tangency."""
    if (
        x_mm - radius_mm < left_mm - 1e-9
        or x_mm + radius_mm > right_mm + 1e-9
        or y_mm - radius_mm < top_mm - 1e-9
        or y_mm + radius_mm > bottom_mm + 1e-9
    ):
        return False
    dx = max(
        left_mm + corner_radius_mm - x_mm, x_mm - (right_mm - corner_radius_mm), 0.0
    )
    dy = max(
        top_mm + corner_radius_mm - y_mm, y_mm - (bottom_mm - corner_radius_mm), 0.0
    )
    if dx > 0 and dy > 0:
        return hypot(dx, dy) + radius_mm <= corner_radius_mm + 1e-9
    return True


def compute_effective_depth(
    D_mm: float,
    cover_mm: float,
    stirrup_dia_mm: float = 8.0,
    bar_dia_mm: float = 20.0,
) -> float:
    """Compute effective depth per IS 456 convention.

    d = D - cover_clear - stirrup_dia - bar_dia/2

    Args:
        D_mm: Overall beam depth (mm).
        cover_mm: Clear cover to reinforcement (mm).
        stirrup_dia_mm: Stirrup diameter (mm). Default 8mm.
        bar_dia_mm: Main bar diameter (mm). Default 20mm.

    Returns:
        Effective depth (mm).

    Raises:
        ValueError: If the input dimensions are invalid or depth is outside the section.
    """
    require_positive_real(D_mm, "D_mm")
    require_nonnegative_real(cover_mm, "cover_mm")
    require_nonnegative_real(stirrup_dia_mm, "stirrup_dia_mm")
    require_nonnegative_real(bar_dia_mm, "bar_dia_mm")
    d = D_mm - cover_mm - stirrup_dia_mm - bar_dia_mm / 2
    if d <= 0:
        raise ValueError(
            f"Effective depth must be positive: D={D_mm}, cover={cover_mm}, "
            f"stirrup={stirrup_dia_mm}, bar={bar_dia_mm} → d={d}"
        )
    if d >= D_mm:
        raise ValueError(
            f"Effective depth ({d}mm) must be less than overall depth ({D_mm}mm)"
        )
    return d


class Section(ABC):
    """Abstract base for cross-section geometry."""

    @property
    @abstractmethod
    def area(self) -> float:
        """Gross cross-sectional area (mm²)."""

    @property
    @abstractmethod
    def centroid_y(self) -> float:
        """Y-coordinate of centroid from bottom (mm)."""

    @property
    @abstractmethod
    def moment_of_inertia(self) -> float:
        """Second moment of area about centroidal axis (mm⁴)."""

    @property
    def section_modulus_bottom(self) -> float:
        """Section modulus for bottom fiber (mm³)."""
        return self.moment_of_inertia / self.centroid_y

    @property
    def section_modulus_top(self) -> float:
        """Section modulus for top fiber (mm³)."""
        return self.moment_of_inertia / (self.overall_depth - self.centroid_y)

    @property
    @abstractmethod
    def overall_depth(self) -> float:
        """Overall depth of section (mm)."""


@dataclass
class RectangularSection(Section):
    """Rectangular beam/column cross-section.

    Attributes:
        b: Width (mm)
        D: Overall depth (mm)
        d: Effective depth (mm), strictly between zero and D. Calculated if omitted.
        cover: Clear cover to reinforcement (mm)
    """

    b: float
    D: float
    d: float | None = None
    cover: float = 40.0

    def __post_init__(self) -> None:
        require_positive_real(self.b, "b")
        if self.d is None:
            self.d = compute_effective_depth(self.D, self.cover)
        else:
            require_positive_real(self.D, "D")
            require_nonnegative_real(self.cover, "cover")
            require_positive_real(self.d, "d")
            if self.d >= self.D:
                raise ValueError(
                    f"Effective depth ({self.d}mm) must be less than overall depth ({self.D}mm)"
                )

    @property
    def area(self) -> float:
        return self.b * self.D

    @property
    def centroid_y(self) -> float:
        return self.D / 2

    @property
    def moment_of_inertia(self) -> float:
        return self.b * self.D**3 / 12

    @property
    def overall_depth(self) -> float:
        return self.D


def _flanged_effective_depth(
    bf: float, Df: float, bw: float, D: float, d: float | None
) -> float:
    require_positive_real(bf, "bf")
    require_positive_real(Df, "Df")
    require_positive_real(bw, "bw")
    require_positive_real(D, "D")
    if bf < bw:
        raise ValueError("bf must be at least bw.")
    if Df > D:
        raise ValueError("Df must be at most D.")
    effective_depth = require_positive_real(D - 50 if d is None else d, "d")
    if effective_depth >= D:
        raise ValueError("d must be less than D.")
    return effective_depth


@dataclass
class TSection(Section):
    """T-beam cross-section.

    Attributes:
        bf: Flange width (mm)
        Df: Flange depth (mm)
        bw: Web width (mm)
        D: Overall depth (mm)
        d: Effective depth (mm). Defaults to D minus 50 mm.
    """

    bf: float  # Flange width
    Df: float  # Flange depth
    bw: float  # Web width
    D: float  # Overall depth
    d: float | None = None

    def __post_init__(self) -> None:
        self.d = _flanged_effective_depth(self.bf, self.Df, self.bw, self.D, self.d)

    @property
    def area(self) -> float:
        """Area = flange area + web area below flange."""
        flange_area = self.bf * self.Df
        web_area = self.bw * (self.D - self.Df)
        return flange_area + web_area

    @property
    def centroid_y(self) -> float:
        """Centroid from bottom."""
        flange_area = self.bf * self.Df
        web_area = self.bw * (self.D - self.Df)

        flange_y = self.D - self.Df / 2  # Flange centroid from bottom
        web_y = (self.D - self.Df) / 2  # Web centroid from bottom

        return (flange_area * flange_y + web_area * web_y) / self.area

    @property
    def moment_of_inertia(self) -> float:
        """I about centroidal axis using parallel axis theorem."""
        y_bar = self.centroid_y

        # Flange
        flange_area = self.bf * self.Df
        flange_y = self.D - self.Df / 2
        i_flange = self.bf * self.Df**3 / 12 + flange_area * (flange_y - y_bar) ** 2

        # Web
        web_h = self.D - self.Df
        web_area = self.bw * web_h
        web_y = web_h / 2
        i_web = self.bw * web_h**3 / 12 + web_area * (web_y - y_bar) ** 2

        return i_flange + i_web

    @property
    def overall_depth(self) -> float:
        return self.D


@dataclass
class LSection(Section):
    """L-beam (edge beam) cross-section.

    Similar to T-section but with flange on one side only.
    """

    bf: float  # Flange width (effective width on one side + bw)
    Df: float  # Flange depth
    bw: float  # Web width
    D: float  # Overall depth
    d: float | None = None

    def __post_init__(self) -> None:
        self.d = _flanged_effective_depth(self.bf, self.Df, self.bw, self.D, self.d)

    @property
    def area(self) -> float:
        flange_area = self.bf * self.Df
        web_area = self.bw * (self.D - self.Df)
        return flange_area + web_area

    @property
    def centroid_y(self) -> float:
        flange_area = self.bf * self.Df
        web_area = self.bw * (self.D - self.Df)

        flange_y = self.D - self.Df / 2
        web_y = (self.D - self.Df) / 2

        return (flange_area * flange_y + web_area * web_y) / self.area

    @property
    def moment_of_inertia(self) -> float:
        y_bar = self.centroid_y

        flange_area = self.bf * self.Df
        flange_y = self.D - self.Df / 2
        i_flange = self.bf * self.Df**3 / 12 + flange_area * (flange_y - y_bar) ** 2

        web_h = self.D - self.Df
        web_area = self.bw * web_h
        web_y = web_h / 2
        i_web = self.bw * web_h**3 / 12 + web_area * (web_y - y_bar) ** 2

        return i_flange + i_web

    @property
    def overall_depth(self) -> float:
        return self.D


def effective_flange_width(
    span: float,
    bw: float,
    actual_flange: float,
    beam_type: Literal["T", "L"] = "T",
) -> float:
    """Compute the legacy simplified effective flange width in mm.

    Args:
        span: Effective span (mm)
        bw: Web width (mm)
        actual_flange: Actual flange width available (mm)
        beam_type: "T" for T-beam, "L" for L-beam

    Returns:
        The smaller of the actual width and bw + span/6 for a T-beam
        or bw + span/12 for an L-beam.

    Notes:
        This helper omits the flange-depth term. Use the supported flanged
        beam workflow when checking an IS 456 design basis.
    """
    require_positive_real(span, "span")
    require_positive_real(bw, "bw")
    require_positive_real(actual_flange, "actual_flange")
    if actual_flange < bw:
        raise ValueError("actual_flange must be at least bw.")
    if beam_type not in ("T", "L"):
        raise ValueError("beam_type must be 'T' or 'L'.")
    return min(actual_flange, bw + span / (6 if beam_type == "T" else 12))
