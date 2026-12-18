# SPDX-License-Identifier: MIT
"""Finite bottom-grid search on a fixed, independently bound synthetic pad."""

from __future__ import annotations

import json
import math
from hashlib import sha256
from itertools import product
from typing import Annotated, Any

from pydantic import Field

from structural_lib.codes.is456.footing.fixed_pad import (
    FixedPadSection,
    check_fixed_mesh,
)
from structural_lib.core.errors import InputContractError, StructuralLibError

from .contracts.common import StrictPublicModel, model_validate_or_error
from .contracts.frame_actions import _Digest
from .fixed_pad import review_fixed_pad_v1
from .pad_connection import review_pad_connection_v1

_Record = dict[str, Any]
_Diameter = Annotated[int, Field(gt=0, le=50)]
_Pitch = Annotated[int, Field(gt=0, le=1000)]


class _Inputs(StrictPublicModel):
    column_capture: bytes
    current_basis: _Record
    expected_column_sha256: _Digest
    request: bytes
    expected_request_sha256: _Digest
    column_trial: bytes
    expected_trial_sha256: _Digest
    mesh: bytes
    expected_mesh_sha256: _Digest
    detail: bytes
    expected_detail_sha256: _Digest
    resistance: bytes | None = None
    expected_resistance_sha256: _Digest | None = None


class _Catalogue(StrictPublicModel):
    diameters_mm: list[_Diameter] = Field(min_length=1, max_length=50)
    pitches_mm: list[_Pitch] = Field(min_length=1, max_length=1000)
    steel_density_kg_m3: float = Field(gt=0, le=100000)


def _encode(record: _Record) -> bytes:
    return json.dumps(
        record, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def _alternative(inputs: _Record, dia: int, pitch: int) -> _Record:
    """Change just the grid and its dependent identities after baseline validation."""
    mesh = json.loads(inputs["mesh"])
    if (dia, pitch) == (mesh["diameter_mm"], mesh["pitch_mm"]):
        return inputs
    draft = inputs.copy()

    def bind(name: str, record: _Record) -> str:
        raw = _encode(record)
        draft[name] = raw
        digest = sha256(raw).hexdigest()
        draft[f"expected_{name}_sha256"] = digest
        return digest

    mesh.update(diameter_mm=dia, pitch_mm=pitch)
    detail = json.loads(inputs["detail"])
    suffix = f"-M{dia}-{pitch}"
    detail.update(trial_id=mesh["revision"] + suffix, mesh_sha256=bind("mesh", mesh))
    resistance = json.loads(inputs["resistance"])
    resistance.update(
        revision=resistance["revision"] + suffix, detail_sha256=bind("detail", detail)
    )
    bind("resistance", resistance)
    return draft


def _schedule(p: FixedPadSection, density: float, aggregate: float) -> _Record:
    mesh = check_fixed_mesh(p)
    clear, required = p.mesh_clearance_mm(aggregate)
    if clear < required:
        mesh["failed"].append("BOTTOM_BAR_SPACING")
    length = mesh["bar_length_mm"]
    volume = 2 * p.provided_mm2 * length
    return {
        "bars_per_axis": p.bars_per_axis,
        "bar_length_mm": length,
        "bottom_length_m": 2 * p.bars_per_axis * length / 1000,
        "bottom_volume_mm3": volume,
        "bottom_mass_kg": volume * density / 1e9,
        "nominal_mm2": p.nominal_mm2_m * p.side_mm / 1000,
        "provided_mm2": p.provided_mm2,
        "credited_mm2_m": p.steel_mm2_m,
        "clear_spacing_mm": clear,
        "required_spacing_mm": required,
        **{
            key: mesh[key]
            for key in (
                "minimum_mm2",
                "edge_centre_mm",
                "side_clear_mm",
                "required_tension_mm",
                "available_each_end_mm",
                "failed",
            )
        },
    }


def _governing(pad: _Record, connection: _Record, lower: float) -> _Record:
    """Identify every tied case and face, retaining the concurrent rows separately."""
    values: dict[str, dict[str, float]] = {
        "service": {},
        "punching": {},
        "flexure": {},
        "one_way": {},
    }
    for case, source in pad["transfer"]["cases"].items():
        if source["design_use"] == "service":
            screen = source["service_screen"]
            values["service"][case] = screen["maximum_kpa"] / screen["limit_kpa"]
            continue
        balance = connection["cases"][case]["balance"]
        values["punching"][case] = balance["maximum_mpa"] / balance["limit_mpa"]
        for axis, section in pad["cases"][case]["strength"]["axes"].items():
            for sign, face in section["sides"].items():
                name = f"{case}.{axis}{sign}"
                values["flexure"][name] = (
                    face["moment_knm_m"] / section["resistance_knm_m"]
                )
                values["one_way"][name] = face["shear_mpa"] / lower
    answer = {}
    for key, ratios in values.items():
        maximum = max(ratios.values())
        answer[key] = {
            "ratio": maximum,
            "locations": sorted(
                k
                for k, v in ratios.items()
                if math.isclose(v, maximum, rel_tol=1e-10, abs_tol=1e-12)
            ),
        }
    return answer


def _review(inputs: _Record, p: FixedPadSection, row: _Record) -> _Record:
    pad = review_fixed_pad_v1(
        **{
            name: inputs[name]
            for name in (
                "column_capture",
                "current_basis",
                "expected_column_sha256",
                "request",
                "expected_request_sha256",
                "mesh",
                "expected_mesh_sha256",
            )
        }
    )
    connection = review_pad_connection_v1(**inputs)
    evidence: _Record = {
        "pad": pad,
        "connection": connection,
        "documents": {k: inputs[k].decode() for k in ("mesh", "detail", "resistance")},
        "centres_mm": [
            (2 * i + 1 - p.bars_per_axis) * p.pitch_mm / 2
            for i in range(p.bars_per_axis)
        ],
        "shear_lower_bound_mpa": p.shear_lower_bound_mpa,
    }
    if pad["status"] != "REVIEWED" or connection["status"] != "REVIEWED":
        row["holds"] = ["BLOCKED_REVIEW"]
        return evidence
    row["failed"] = sorted(set(pad["failed"] + connection["failed"]))
    row["holds"] = sorted(set(connection["holds"] + connection["missing_inputs"]))
    if connection["connection_status"] != "PASS" or row["failed"] or row["holds"]:
        if not row["failed"] and not row["holds"]:
            row["holds"].append("CONNECTION_NOT_VERIFIED")
        return evidence
    for case, source in pad["transfer"]["cases"].items():
        linked = connection["cases"][case]
        if linked["status"] != "CHECKED" or linked["balance"]["status"] != "BALANCED":
            row["holds"].append(case + ".TRANSFER")
        if source["design_use"] == "service":
            if source["service_screen"]["status"] != "PASS":
                row["holds"].append(case + ".SERVICE")
            continue
        # Only the D12D full cut can supersede the eccentric normal-pressure
        # sensitivity. All actual strength failures remain disqualifying.
        strength = pad["cases"][case]["strength"]
        sensitivity = (
            strength["status"] == "HOLD"
            and strength.get("punching", {}).get("model")
            == "NORMAL_PRESSURE_SENSITIVITY"
        )
        if linked.get("punching") != "PASS" or (
            strength["status"] != "PASS" and not sensitivity
        ):
            row["holds"].append(case + ".STRENGTH")
    if not row["holds"]:
        governing = _governing(pad, connection, p.shear_lower_bound_mpa)
        evidence["governing"] = governing
        if governing["one_way"]["ratio"] > 1:
            row["holds"].append("TABLE_19_CONTINUITY_REQUIRED")
    return evidence


def select_fixed_pad_mesh_v1(
    *,
    baseline: _Record,
    diameters_mm: list[int],
    pitches_mm: list[int],
    steel_density_kg_m3: float,
) -> _Record:
    """Search a catalogue against the pinned inputs of review_pad_connection_v1.

    Supply the original raw arguments including their separately retained hashes.
    Only the two bottom layers may change. The common density converts cut volume
    into kg, excluding allowances and other reinforcement. Integer sizes in mm.
    The result preserves every rejection, tie and replay document. Selection is
    conditional on the supplied synthetic basis and confers no design approval.
    """
    result: _Record = {
        "schema_version": "fixed-pad-search/v1",
        "status": "BLOCKED",
        "issues": [],
        "foundation_status": "HOLD",
        "building": "HOLD",
        "selected": None,
        "ranked": [],
        "minimum_ties": [],
        "bottom_saving_percent": None,
        "candidates": {},
        "reviews": {},
        "objective": "minimum_bottom_volume_mm3_then_diameter_mm_then_pitch_mm",
    }
    try:
        inputs = model_validate_or_error(_Inputs, baseline).model_dump()
        domain = model_validate_or_error(
            _Catalogue,
            {
                "diameters_mm": diameters_mm,
                "pitches_mm": pitches_mm,
                "steel_density_kg_m3": steel_density_kg_m3,
            },
        )
    except InputContractError as exc:
        result["issues"] = [issue.to_dict() for issue in exc.issues]
        return result
    # Validate every dependency before deriving even one new digest. A failed
    # engineering trial may be improved, an unbound source cannot be searched.
    initial = review_pad_connection_v1(**inputs)
    if initial["status"] != "REVIEWED":
        result["issues"] = initial["issues"]
        return result
    if inputs["resistance"] is None:
        result.update(
            status="HOLD",
            issues=[{"code": "MISSING_RESISTANCE"}],
            baseline_failed=initial["failed"],
        )
        return result
    f, m = initial["dimensions"], initial["mesh"]
    density = domain.steel_density_kg_m3
    aggregate = json.loads(inputs["column_trial"])["reinforcement"]["aggregate_size_mm"]

    def section(d: float, pitch: float) -> FixedPadSection:
        return FixedPadSection(
            f["x_mm"],
            f["thickness_mm"],
            f["column_x_mm"],
            f["column_y_mm"],
            m["common_fck_mpa"],
            m["common_fy_mpa"],
            m["clear_cover_mm"],
            d,
            pitch,
        )

    options = sorted(set(domain.diameters_mm))
    pitches = sorted(set(domain.pitches_mm))
    source = {k: v for k, v in inputs.items() if k.startswith("expected_")}
    catalogue = {
        "diameters_mm": options,
        "pitches_mm": pitches,
        "steel_density_kg_m3": density,
    }
    result.update(
        basis=initial["basis"],
        source=source,
        catalogue=catalogue,
        search_sha256=sha256(
            _encode(
                {
                    "source": source,
                    "catalogue": catalogue,
                    "objective": result["objective"],
                }
            )
        ).hexdigest(),
        baseline=_schedule(
            section(m["diameter_mm"], m["pitch_mm"]), density, aggregate
        ),
        baseline_connection=initial["connection_status"],
        baseline_failed=initial["failed"],
        baseline_holds=initial["holds"],
        limits=initial["limits"],
        source_ids=initial["source_ids"],
        clauses=sorted(
            set(
                initial["clauses"]
                + ["26.3.2", "26.5.2.1", "34.3", "34.5", "40.2 Table 19"]
            )
        ),
    )
    rows = result["candidates"]
    for dia, pitch in product(options, pitches):
        key = f"{dia}@{pitch}"
        draft = _alternative(inputs, dia, pitch)
        row: _Record = {
            "diameter_mm": dia,
            "pitch_mm": pitch,
            "holds": [],
            "failed": [],
            "status": "REJECTED",
            "full_review": False,
            **{
                k + "_sha256": draft["expected_" + k + "_sha256"]
                for k in ("mesh", "detail", "resistance")
            },
        }
        rows[key] = row
        try:
            p = section(dia, pitch)
            row.update(_schedule(p, density, aggregate))
        except (ValueError, StructuralLibError) as exc:
            row["failed"] = ["LAYOUT"]
            row["reason"] = str(exc)
            continue
        if row["failed"]:
            continue
        row["full_review"] = True
        result["reviews"][key] = _review(draft, p, row)
        row["status"] = (
            "REJECTED" if row["failed"] else "HOLD" if row["holds"] else "ELIGIBLE"
        )

    def rank(key: str) -> tuple[int, int, int]:
        # The length, number of layers and pi/4 factor are fixed across
        # layouts. Count times diameter squared preserves ties exactly.
        r = rows[key]
        return (
            r["bars_per_axis"] * r["diameter_mm"] ** 2,
            r["diameter_mm"],
            r["pitch_mm"],
        )

    result["counts"] = {
        status: sum(r["status"] == status for r in rows.values())
        for status in ("REJECTED", "HOLD", "ELIGIBLE")
    }
    ranked = sorted((k for k, r in rows.items() if r["status"] == "ELIGIBLE"), key=rank)
    if not ranked:
        result["status"] = "HOLD" if result["counts"]["HOLD"] else "NO_FEASIBLE"
        return result
    best = ranked[0]
    saving = 100 * (
        1 - rows[best]["bottom_volume_mm3"] / result["baseline"]["bottom_volume_mm3"]
    )
    result.update(
        status="SELECTED",
        ranked=ranked,
        selected=best,
        minimum_ties=[k for k in ranked if rank(k)[0] == rank(best)[0]],
        bottom_saving_percent=saving,
    )
    return result
