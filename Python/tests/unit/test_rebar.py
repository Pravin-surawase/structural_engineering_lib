# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Tests for rebar validation helpers."""

from __future__ import annotations

import pytest

from structural_lib.services.rebar import apply_rebar_config, validate_rebar_config


def test_validate_rebar_config_ok() -> None:
    beam = {"b_mm": 300, "D_mm": 500, "cover_mm": 40}
    config = {"bar_count": 3, "bar_dia_mm": 16}

    report = validate_rebar_config(beam, config)

    assert report.ok is True
    assert report.details["bar_count"] == 3


def test_apply_rebar_config_ok() -> None:
    beam = {"b_mm": 300, "D_mm": 500, "cover_mm": 40, "span_mm": 5000}
    config = {"bar_count": 3, "bar_dia_mm": 16}

    result = apply_rebar_config(beam, config)

    assert result["success"] is True
    assert len(result["geometry"]["rebars"]) == 3
    assert result["geometry"]["stirrups"]


def test_validate_rebar_config_error() -> None:
    beam = {"b_mm": 300, "D_mm": 500, "cover_mm": 40}
    config = {"bar_count": 0, "bar_dia_mm": 16}

    report = validate_rebar_config(beam, config)

    assert report.ok is False
    assert report.errors


def test_apply_rebar_config_returns_invalid_for_unplaceable_layers() -> None:
    beam = {"b_mm": 300, "D_mm": 120, "cover_mm": 40, "span_mm": 5000}
    config = {"bar_count": 4, "bar_dia_mm": 16, "layers": 2}

    report = validate_rebar_config(beam, config)
    result = apply_rebar_config(beam, config)

    assert report.ok is False
    assert any("beam_depth" in error for error in report.errors)
    assert result["success"] is False
    assert result["geometry"] is None


@pytest.mark.parametrize("bar_count", [True, False, 2.5, "3", "bad", None, 0, -1])
def test_bar_count_requires_an_actual_positive_integer(bar_count: object) -> None:
    beam = {"b_mm": 300, "D_mm": 500, "cover_mm": 40, "span_mm": 5000}
    config = {"bar_count": bar_count, "bar_dia_mm": 16}

    report = validate_rebar_config(beam, config)
    result = apply_rebar_config(beam, config)

    assert report.ok is False
    assert report.details["bar_count"] == 0
    assert "bar_count must be a positive integer" in report.errors
    assert result["success"] is False
    assert result["geometry"] is None
