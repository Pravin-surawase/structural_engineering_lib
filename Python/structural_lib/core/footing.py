# SPDX-License-Identifier: MIT
"""Input for two symmetric rows of isolated footing dowels."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class FootingDowelPath(BaseModel):
    """Same detail at every bar. The straight leg ends at the bend tangent.

    Two equal rows run along L, with paired column bars on the inside.
    Returns point away from the column along B. Clear cover is to the
    outside of each pair. Dimensions are in mm and stress in N/mm².
    """

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
        allow_inf_nan=False,
        str_strip_whitespace=True,
    )
    footing_straight_mm: float = Field(gt=0)
    column_overlap_mm: float = Field(gt=0)
    column_height_mm: float = Field(gt=0)
    column_cover_mm: float = Field(gt=0)
    arrangement: Literal["straight", "bend_90"]
    stress_basis: Literal["full_tension", "compression"]
    review_reference: str | None = Field(default=None, min_length=1)
    compression_stress_nmm2: float | None = Field(default=None, gt=0)
    inside_radius_mm: float | None = Field(default=None, gt=0)
    tail_mm: float | None = Field(default=None, gt=0)
    reviewed_min_radius_mm: float | None = Field(default=None, gt=0)
    reviewed_min_tail_mm: float | None = Field(default=None, gt=0)
    bend_reference: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def check_shape(self) -> FootingDowelPath:
        if (
            self.stress_basis != "compression"
            and self.compression_stress_nmm2 is not None
        ):
            raise ValueError(
                "Only a compression path admits a reviewed compression stress"
            )
        if self.arrangement == "straight" and any(
            v is not None
            for v in (
                self.inside_radius_mm,
                self.tail_mm,
                self.reviewed_min_radius_mm,
                self.reviewed_min_tail_mm,
                self.bend_reference,
            )
        ):
            raise ValueError("Straight dowels cannot claim a bend or tail")
        return self
