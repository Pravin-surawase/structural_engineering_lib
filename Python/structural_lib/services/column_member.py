"""Compose one physical four-corner column check and its HTML report."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, replace
from html import escape
from typing import Any

from structural_lib.codes.is456.column.axial import (
    classify_column,
    effective_length,
    short_axial_capacity,
    unsupported_length_limit,
)
from structural_lib.codes.is456.column.four_corner import (
    check_unlocated_four_corner_bars,
    evaluate_four_corner_cage,
)
from structural_lib.codes.is456.column.uniaxial import design_short_column_uniaxial
from structural_lib.core.data_types import (
    ColumnClassification,
    ColumnUniaxialResult,
    EndCondition,
)
from structural_lib.core.result_contract import EngineeringStatus, StructuralIssueV1
from structural_lib.services.canonical_family import (
    CanonicalFamilyResultV1,
    _require_bound_family_artifact,
    canonical_family_result,
    require_request_type,
)
from structural_lib.services.contracts.column_member import (
    FourCornerColumnGeometryV1,
    FourCornerColumnInputV1,
    validate_four_corner_input,
)

_WORKFLOW = "is456.column.four-corner-member-check/v1"


def combined_column_status(*statuses: EngineeringStatus) -> EngineeringStatus:
    """Keep a known failure visible even when another check lacks evidence."""
    if EngineeringStatus.FAIL in statuses:
        return EngineeringStatus.FAIL
    if EngineeringStatus.HOLD in statuses:
        return EngineeringStatus.HOLD
    return EngineeringStatus.PASS


def record_member_length_failure(
    length_mm: float, width_mm: float, depth_mm: float, record: Callable[..., None]
) -> None:
    """Retain a physical length violation even outside a short-member profile."""
    limit, clause = unsupported_length_limit(width_mm, depth_mm)
    if length_mm > limit:
        record(
            "COLUMN.UNSUPPORTED_LENGTH",
            EngineeringStatus.FAIL,
            "geometry.unsupported_length_mm",
            f"Unsupported length exceeds the {clause} limit.",
            actual=length_mm,
            limit=limit,
            source_reference=f"IS 456:2000 {clause}",
        )


def _short_rectangular_profile(
    geometry: FourCornerColumnGeometryV1, fck_nmm2: float, record: Callable[..., None]
) -> tuple[float, bool]:
    """Apply one physical length, grade and two-axis gate to the short rectangles."""
    record_member_length_failure(
        geometry.unsupported_length_mm, geometry.b_mm, geometry.D_mm, record
    )
    le = effective_length(
        geometry.unsupported_length_mm, EndCondition[geometry.end_condition]
    )
    short = all(
        classify_column(le, dimension) is ColumnClassification.SHORT
        for dimension in (geometry.b_mm, geometry.D_mm)
    )
    record(
        "COLUMN.SHORT_PROFILE",
        EngineeringStatus.PASS if short else EngineeringStatus.HOLD,
        "geometry",
        "Both effective-length ratios must be below 12 for this profile.",
        effective_length_mm=le,
        slenderness_x=le / geometry.D_mm,
        slenderness_y=le / geometry.b_mm,
        source_reference="IS 456:2000 Cl. 25.1.2, Cl. 25.2 Table 28",
    )
    column = _rectangular_column_scope(
        le, min(geometry.b_mm, geometry.D_mm), fck_nmm2, record
    )
    return le, short and column


def _rectangular_column_scope(
    le: float, least_dimension_mm: float, fck_nmm2: float, record: Callable[..., None]
) -> bool:
    """Screen grade and pedestal applicability even for explicitly restrained axes."""
    column_limit = 3 * least_dimension_mm
    if le <= column_limit:
        record(
            "COLUMN.PEDESTAL",
            EngineeringStatus.HOLD,
            "geometry",
            "The effective length is in the pedestal range. A column result is unavailable.",
            actual=le,
            limit=column_limit,
            source_reference="IS 456:2000 Cl. 25.1.1",
        )
    if fck_nmm2 < 20:
        record(
            "COLUMN.MINIMUM_GRADE",
            EngineeringStatus.FAIL,
            "materials.fck_nmm2",
            "Reinforced concrete requires at least M20. Exposure may require more.",
            actual=fck_nmm2,
            limit=20,
            source_reference="IS 456:2000 Cl. 6.1.2, Table 5",
        )
    if fck_nmm2 > 60:
        record(
            "COLUMN.CONCRETE_PROFILE",
            EngineeringStatus.HOLD,
            "materials.fck_nmm2",
            "Above M60 the member requires independent material evidence.",
            actual=fck_nmm2,
            limit=60,
            source_reference="IS 456:2000 Amendment 4, Table 2 Note 2",
        )
    return le > column_limit


def check_four_corner_member(
    request: FourCornerColumnInputV1,
) -> CanonicalFamilyResultV1[dict[str, Any]]:
    """Compose physical cage checks and the existing principal-axis P–M owner."""
    require_request_type(request, FourCornerColumnInputV1)
    request = validate_four_corner_input(request)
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
    calculation: dict[str, Any] = {
        "scope": "short braced column, principal bending and the orthogonal minimum on the four-corner cage",
        "bending_axis": actions.bending_axis,
        "effective_length_mm": le,
        "cage": None,
        "strength": None,
        "orthogonal_minimum": None,
        "governing_axis": None,
        "governing_utilization": None,
        "checks": checks,
    }
    profile_status = combined_column_status(*(item["status"] for item in checks))
    first_detail = len(checks)
    tie = steel.tie
    cage = None
    ratio_supported = False
    if tie is None:
        area, ratio_supported, cage_checks = check_unlocated_four_corner_bars(
            b_mm=geometry.b_mm,
            D_mm=geometry.D_mm,
            bar_diameter_mm=steel.longitudinal_bar_diameter_mm,
            nominal_cover_mm=steel.nominal_cover_mm,
            project_required_cover_mm=steel.project_required_cover_mm,
            corner_inset_mm=steel.corner_inset_mm,
        )
        record(
            "COLUMN.TIE_REQUIRED",
            EngineeringStatus.HOLD,
            "reinforcement.tie",
            "Physical member checking requires the actual tie dimensions, spacing, bend, closure and hook.",
        )
    else:
        cage = evaluate_four_corner_cage(
            b_mm=geometry.b_mm,
            D_mm=geometry.D_mm,
            bar_diameter_mm=steel.longitudinal_bar_diameter_mm,
            nominal_cover_mm=steel.nominal_cover_mm,
            corner_inset_mm=steel.corner_inset_mm,
            aggregate_size_mm=steel.aggregate_size_mm,
            project_required_cover_mm=steel.project_required_cover_mm,
            project_required_bend_radius_mm=steel.project_required_bend_radius_mm,
            tie_diameter_mm=tie.diameter_mm,
            tie_spacing_mm=tie.spacing_mm,
            tie_internal_bend_radius_mm=tie.internal_bend_radius_mm,
            tie_closed=tie.closed,
            tie_hook_angle_deg=tie.hook_angle_deg,
            tie_hook_tail_mm=tie.hook_tail_mm,
        )
        calculation["cage"] = asdict(cage)
        cage_checks = cage.checks
        area = cage.supplied_steel_area_mm2
    calculation["supplied_steel_area_mm2"] = area
    for check in cage_checks:
        record(
            check.code,
            EngineeringStatus.PASS if check.passed else EngineeringStatus.FAIL,
            "reinforcement",
            check.code.removeprefix("COLUMN.").replace("_", " ").lower(),
            actual=check.actual,
            limit=check.limit,
            source_reference=check.source_reference,
        )
    restraint_status = combined_column_status(
        *(item["status"] for item in checks[first_detail:])
    )
    strength_status = EngineeringStatus.HOLD
    if cage is None:
        # A missing link leaves both lever arms unknown. The P–M owner's
        # nominal ceiling can still disprove adequacy, never establish it.
        if column_profile and ratio_supported:
            ceiling = short_axial_capacity(
                materials.fck_nmm2,
                materials.fy_nmm2,
                geometry.b_mm * geometry.D_mm,
                area,
            ).Pu_kN
            if actions.pu_kn > ceiling:
                strength_status = EngineeringStatus.FAIL
                record(
                    "COLUMN.AXIAL_CEILING",
                    strength_status,
                    "actions.pu_kn",
                    "Compression exceeds the nominal P–M ceiling even before locating the bars.",
                    actual=actions.pu_kn,
                    limit=ceiling,
                    source_reference="IS 456:2000 Cl. 39.3 nominal ceiling in the short-column P–M model",
                )
    elif column_profile and cage.strength_supported:
        offset = cage.bar_centroid_offset_mm
        width, depth = geometry.b_mm, geometry.D_mm
        if actions.bending_axis == "y":
            width, depth = depth, width

        def check_axis(
            width_mm: float, depth_mm: float, moment_knm: float
        ) -> ColumnUniaxialResult:
            return design_short_column_uniaxial(
                Pu_kN=actions.pu_kn,
                Mu_kNm=moment_knm,
                b_mm=width_mm,
                D_mm=depth_mm,
                le_mm=le,
                fck=materials.fck_nmm2,
                fy=materials.fy_nmm2,
                Asc_mm2=area,
                d_prime_mm=offset,
                l_unsupported_mm=geometry.unsupported_length_mm,
            )

        strength = check_axis(width, depth, actions.moment_knm)
        # Cl. 25.4, one principal axis at a time. The four equal
        # corner bars give the same centroid inset in both planes.
        other_axis = "y" if actions.bending_axis == "x" else "x"
        orthogonal = check_axis(depth, width, 0.0)
        for key, code, axis, response, b_mm, depth_mm in (
            (
                "orthogonal_minimum",
                "COLUMN.ORTHOGONAL_MINIMUM",
                other_axis,
                orthogonal,
                depth,
                width,
            ),
            (
                "strength",
                "COLUMN.PM_STRENGTH",
                actions.bending_axis,
                strength,
                width,
                depth,
            ),
        ):
            calculation[key] = {
                **asdict(response),
                "classification": response.classification.name,
                "axis": axis,
            }
            basis = (
                "Separate minimum"
                if response is orthogonal
                else "Applied action with minimum"
            )
            record(
                code,
                EngineeringStatus.PASS if response.is_safe else EngineeringStatus.FAIL,
                "actions",
                f"{basis} about {axis.upper()} at {response.Mu_kNm:g} kNm.",
                actual=response.utilization_ratio,
                limit=1,
                equivalent_width_mm=b_mm,
                equivalent_depth_mm=depth_mm,
                source_reference=f"IS 456:2000 Cl. 25.4 and Cl. 39.5, {response.method}",
            )
        # Compare decisions before the display ratios, which can both
        # round to unity on opposite sides of the acceptance boundary.
        strength_status = (
            profile_status
            if strength.is_safe and orthogonal.is_safe
            else EngineeringStatus.FAIL
        )
        governing = max(
            (strength, orthogonal), key=lambda r: (not r.is_safe, r.utilization_ratio)
        )
        governing_axis: str = (
            other_axis if governing is orthogonal else actions.bending_axis
        )
        if (
            strength.is_safe == orthogonal.is_safe
            and strength.utilization_ratio == orthogonal.utilization_ratio
        ):
            governing_axis = "both"
        calculation["governing_axis"] = governing_axis
        calculation["governing_utilization"] = governing.utilization_ratio
    else:
        record(
            "COLUMN.PM_BASIS",
            EngineeringStatus.HOLD,
            "reinforcement",
            "P–M requires a short column with separate, non-overlapping bar circles and 0.8–4% steel.",
        )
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
        limitations=(
            "The selected action is compression plus a moment magnitude about one principal axis.",
            "The other axis is checked separately at minimum eccentricity. Simultaneous biaxial demand requires a different check.",
            "The supported 0–2 mm corner gap is a placement assumption. It does not establish as-built restraint.",
            "Project cover and internal bend-radius requirements are supplied with a detailing reference.",
            "Joint anchorage, splices, serviceability, fire assessment and seismic confinement require their own evidence.",
        ),
        assumptions=(
            "The actual tie diameter is required to locate the four equal bars at their supplied inset.",
            "The two pairs are equivalent to equal opposite-face steel for the selected principal axis.",
            "The supplied project cover accounts for exposure and fire requirements.",
        ),
        provenance=(
            "structural_lib.codes.is456.column.four_corner.evaluate_four_corner_cage",
            "structural_lib.codes.is456.column.uniaxial.design_short_column_uniaxial",
            "IS 456:2000 Cl. 25, Cl. 26.2.2.4(b), Cl. 26.3.2, Cl. 26.4 and Cl. 26.5.3",
        ),
    )
    return replace(result, envelope=replace(result.envelope, issues=tuple(issues)))


def render_four_corner_member_html(
    result: CanonicalFamilyResultV1[dict[str, Any]],
) -> str:
    """Render the checked inputs, physical cage, checks and identities."""
    if result.workflow_id != _WORKFLOW or not isinstance(
        result.request, FourCornerColumnInputV1
    ):
        raise TypeError("A physical four-corner column member result is required")

    def text(value: Any) -> str:
        return escape(str(value))

    _require_bound_family_artifact(result)
    request = result.request
    overall = result.envelope.overall_status.value
    heading = (
        f"Engineering status {overall}"
        if overall == result.engineering_status.value
        else f"Overall status {overall}"
    )
    payload = result.to_dict()
    identity = payload["envelope"]["result_identity"]
    check_rows = "".join(
        "<tr>"
        + "".join(
            f"<td>{text(check.get(key, ''))}</td>"
            for key in (
                "code",
                "status",
                "actual",
                "limit",
                "message",
                "source_reference",
            )
        )
        + "</tr>"
        for check in payload["calculation"]["checks"]
    )
    cage = payload["calculation"]["cage"]
    bar_rows = ""
    if cage is not None:
        bar_rows = "".join(
            "<tr>"
            + "".join(
                f"<td>{text(bar[key])}</td>"
                for key in (
                    "bar_id",
                    "diameter_mm",
                    "area_mm2",
                    "x_from_left_mm",
                    "y_from_top_mm",
                )
            )
            + "</tr>"
            for bar in cage["bars"]
        )
    tie = request.reinforcement.tie
    tie_rows = "<tr><td>Actual tie</td><td>Missing</td></tr>"
    if tie is not None:
        tie_rows = "".join(
            f"<tr><td>{text(key)}</td><td>{text(value)}</td></tr>"
            for key, value in tie.model_dump().items()
        )
    input_rows = "".join(
        f"<tr><td>{text(group)}.{text(key)}</td><td>{text(value)}</td></tr>"
        for group in ("geometry", "actions", "materials", "reinforcement")
        for key, value in request.model_dump(mode="json")[group].items()
        if key != "tie"
    )
    calculation = payload["calculation"]
    strength_rows = ""
    for key, label in (
        ("strength", "Applied"),
        ("orthogonal_minimum", "Separate minimum"),
    ):
        section = calculation[key]
        if section is None:
            continue
        strength_rows += (
            "<tr>"
            + "".join(
                f"<td>{text(value)}</td>"
                for value in (
                    label,
                    section["axis"].upper(),
                    section["e_min_mm"],
                    section["eccentricity_mm"],
                    section["Pu_kN"],
                    section["Mu_kNm"],
                    section["Pu_cap_kN"],
                    section["Mu_cap_kNm"],
                    section["utilization_ratio"],
                    "PASS" if section["is_safe"] else "FAIL",
                )
            )
            + "</tr>"
        )
    if strength_rows:
        strength_rows = f"""<p>Governing axis {text(calculation["governing_axis"].upper())} · utilization {text(calculation["governing_utilization"])}</p>
<p>Capacity pairs are on each demand ray. Values are rounded for display. Decisions use unrounded results.</p>
<table><tr><th>Demand</th><th>Axis</th><th>Minimum e (mm)</th><th>Design e (mm)</th><th>P (kN)</th><th>Design M (kN·m)</th>
<th>Capacity P (kN)</th><th>Capacity M (kN·m)</th><th>Utilization</th><th>P–M check</th></tr>{strength_rows}</table>"""
    else:
        strength_rows = "<p>No P–M result available. See the checks above.</p>"
    references = "".join(f"<li>{text(value)}</li>" for value in result.provenance)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Four-corner column check</title>
<style>body{{font:16px system-ui,sans-serif;margin:2rem;color:#162238}}
table{{border-collapse:collapse;width:100%;margin:1rem 0}}td,th{{border:1px solid #c4ceda;padding:.45rem;text-align:left}}
th{{background:#eef3f8}}code{{overflow-wrap:anywhere}}h1,h2{{color:#183f65}}</style></head>
<body><h1>Four-corner column member check</h1>
<p>Member {text(request.identity.member_id or "unspecified")} · Case {text(request.identity.case_id)} · Storey {text(request.identity.story or "unspecified")}</p>
<p>Source {text(request.identity.source_reference or "unspecified")}</p>
<p><strong>{text(heading)}</strong> · {text(result.envelope.review_status.value)}</p>
<p>Strength {text(calculation["strength_status"])} · Restraint {text(calculation["restraint_status"])}</p>
<p>{text(payload["calculation"]["scope"])}</p>
<p>Input SHA-256 <code>{text(identity["input_hash"])}</code></p>
<p>Workflow <code>{text(result.workflow_id)}</code> · Library {text(identity["library_version"])}</p>
<h2>Checked inputs</h2><table><tr><th>Field and unit</th><th>Value</th></tr>{input_rows}</table>
<h2>Actual tie</h2><table><tr><th>Field and unit</th><th>Value</th></tr>{tie_rows}</table>
<h2>Resolved longitudinal bars</h2><p>Supplied area {text(calculation["supplied_steel_area_mm2"])} mm². Coordinates are mm from the left and top concrete faces.</p>
<table><tr><th>Bar</th><th>Diameter mm</th><th>Area mm²</th><th>x mm</th><th>y mm</th></tr>{bar_rows}</table>
<h2>Checks</h2><table><tr><th>Check</th><th>Status</th><th>Actual</th><th>Limit</th><th>Meaning</th><th>Source</th></tr>{check_rows}</table>
<h2>Principal-axis strength</h2>{strength_rows}
<h2>Calculation sources</h2><ul>{references}</ul>
<h2>Scope</h2><ul>{"".join(f"<li>{text(value)}</li>" for value in result.limitations)}</ul>
</body></html>"""
