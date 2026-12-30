# SPDX-License-Identifier: MIT
"""Deterministic review dossier for Building Gravity Workflow V1."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from structural_lib.core.gravity_workflow import (
    ComponentApplicabilityMatrixV1,
    GravityComponentKindV1,
    GravityComponentResultV1,
    GravityMemberActionV1,
    GravityPracticalActionReconciliationV1,
    GravityWorkflowRequestV1,
    GravityWorkflowResultV1,
)
from structural_lib.core.result_contract import (
    CalculationStatus,
    EngineeringStatus,
    FreshnessStatus,
    IntakeStatus,
    OverallStatus,
    derive_overall_status,
)
from structural_lib.services.gravity_anchorage import _bound_support_pass
from structural_lib.services.gravity_builder import (
    get_gravity_workflow_example_document_v1,
)
from structural_lib.services.gravity_workflow import (
    _aggregate_envelope,
    _checked_request,
    _current_load_path,
    _gravity_beam_identity,
    _practical_action_reconciliation,
    build_component_applicability_matrix_v1,
    run_gravity_workflow_v1,
)
from structural_lib.services.serialization import to_transport_value
from structural_lib.services.supplied_beam_check import _bound_flexure_status

__all__ = [
    "GravityCalculationBookV1",
    "GravityWorkflowDefinitionV1",
    "GravityWorkflowRunBundleV1",
    "build_gravity_calculation_book_v1",
    "get_gravity_workflow_definition_v1",
    "render_gravity_calculation_book_markdown_v1",
    "run_gravity_workflow_with_book_v1",
    "summarize_gravity_workflow_v1",
]


class _FrozenModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)


class GravityCalculationBookV1(_FrozenModel):
    """Complete machine-readable review record; not professional approval."""

    schema_version: Literal["gravity-calculation-book/v1"] = (
        "gravity-calculation-book/v1"
    )
    workflow_version: Literal["building-gravity-workflow/v1"] = (
        "building-gravity-workflow/v1"
    )
    formula_version: Literal["gravity-load-path/v1"] = "gravity-load-path/v1"
    model_hash: str
    load_model_hash: str
    ledger_hash: str
    workflow_result_hash: str
    design_basis_hash: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    design_basis_snapshot: dict[str, dict[str, dict[str, Any]]] = Field(
        default_factory=dict
    )
    model_snapshot: dict[str, Any]
    load_snapshot: dict[str, Any]
    ledger_snapshot: dict[str, Any]
    reconciliation: dict[str, Any]
    applicability: ComponentApplicabilityMatrixV1
    practical_action_reconciliation: tuple[GravityPracticalActionReconciliationV1, ...]
    actions: tuple[GravityMemberActionV1, ...]
    components: tuple[GravityComponentResultV1, ...]
    result_envelope: dict[str, Any]
    approved_exclusions: tuple[dict[str, Any], ...]
    limitations: tuple[str, ...]
    issues: tuple[dict[str, Any], ...]
    review_disposition: Literal["QUALIFIED_REVIEW_REQUIRED"] = (
        "QUALIFIED_REVIEW_REQUIRED"
    )


class GravityWorkflowRunBundleV1(_FrozenModel):
    schema_version: Literal["gravity-workflow-run-bundle/v1"] = (
        "gravity-workflow-run-bundle/v1"
    )
    workflow_result: GravityWorkflowResultV1
    calculation_book: GravityCalculationBookV1


class GravityWorkflowDefinitionV1(_FrozenModel):
    """Discoverable, non-executable capability definition for product surfaces."""

    schema_version: Literal["gravity-workflow-definition/v1"] = (
        "gravity-workflow-definition/v1"
    )
    capability_id: Literal["building.gravity.dead-live.v1"] = (
        "building.gravity.dead-live.v1"
    )
    workflow_version: Literal["building-gravity-workflow/v1"] = (
        "building-gravity-workflow/v1"
    )
    title: str
    summary: str
    accepted_topology: tuple[str, ...]
    component_adapters: dict[str, str]
    product_surfaces: dict[str, str]
    example_request: dict[str, Any]
    exclusions: tuple[str, ...]
    status_contract: Literal["structural-result-envelope/v2"] = (
        "structural-result-envelope/v2"
    )
    qualified_review_required: Literal[True] = True


def get_gravity_workflow_definition_v1() -> GravityWorkflowDefinitionV1:
    """Return the single canonical discovery record for Gravity Workflow V1."""

    return GravityWorkflowDefinitionV1(
        title="Building Gravity Workflow V1",
        summary=(
            "One rectangular, one-storey dead/live gravity load path with "
            "caller-assigned practical actions, exact ledger reconciliation, "
            "and conditional component design adapters."
        ),
        accepted_topology=(
            "one rectangular slab panel",
            "two simply supported beams in the declared X direction",
            "four braced axial-only columns",
            "four concentric footing action destinations",
        ),
        component_adapters={
            "SLAB": "design_complete_one_way_slab_is456",
            "BEAM": "design_beam_is456",
            "COLUMN": "design_column_is456",
            "FOOTING": "design_concentric_isolated_footing_is456",
        },
        product_surfaces={
            "python": "structural_lib.run_gravity_workflow_with_book_v1",
            "python_builder": (
                "structural_lib.build_rectangular_gravity_workflow_request_v1"
            ),
            "python_example": (
                "structural_lib.get_gravity_workflow_example_request_v1"
            ),
            "cli_example": "python -m structural_lib gravity-v1 example",
            "cli_run": "python -m structural_lib gravity-v1 REQUEST.json",
            "rest": "POST /api/v1/building-gravity/v1/run",
            "review_ui": "/workbench/building-gravity/v1",
        },
        example_request=get_gravity_workflow_example_document_v1(),
        exclusions=(
            "wind, seismic, and every action not explicitly assigned by the caller",
            "partial-span line actions and practical actions outside the supported kinds",
            "global frame, stiffness, finite-element, nonlinear, and spatial analysis",
            "live-load reduction and automatic engineering-assumption inference",
            "footing design without complete external service, soil, and detailing basis",
        ),
    )


def _required_actions(rows: list[GravityMemberActionV1]) -> tuple[str, ...]:
    return tuple(
        row.action_id
        for row in rows
        if row.state == "FACTORED" or row.kind is GravityComponentKindV1.FOOTING
    )


def _verify_passing_beams(
    request: GravityWorkflowRequestV1, result: GravityWorkflowResultV1
) -> None:
    """Prevent an older area-only pass or another member's result entering the book."""
    sections = {member.id: member.section_id for member in request.building.members}
    bases = {basis.beam_id: basis for basis in request.beam_design_bases}
    actions = {
        row.component_id: row
        for row in result.actions
        if row.combination_id == "ULS_1_5_DL_LL"
    }
    for component in result.components:
        if (
            component.kind is not GravityComponentKindV1.BEAM
            or component.result_envelope["overall_status"] != "PASS"
        ):
            continue
        beam_id = component.component_id
        action = actions.get(beam_id)
        basis = bases.get(beam_id)
        if (
            action is None
            or action.moment_knm is None
            or component.action_ids != (action.action_id,)
            or basis is None
            or beam_id not in sections
        ):
            raise ValueError(
                f"Beam {beam_id} has no matching factored action or section. Rerun the workflow."
            )
        identity = _gravity_beam_identity(
            action,
            basis,
            model_hash=request.model_hash,
            ledger_hash=result.ledger_hash,
            section_id=sections[beam_id],
        )
        evaluation = (component.result or {}).get("reinforcement_evaluation") or {}
        checks = evaluation.get("checks") or {}
        if (
            evaluation.get("status") != "PASS"
            or checks.get("has_known_failure") is not False
            or _bound_flexure_status(
                checks.get("physical_flexure"),
                input_hash=identity["input_hash"],
                face="BOTTOM",
                moment_knm=action.moment_knm,
            )
            != "PASS"
        ):
            raise ValueError(
                f"Beam {beam_id} lacks matching physical flexure evidence. Rerun the workflow."
            )
        if not _bound_support_pass(
            checks, basis.physical_anchorage, identity["input_hash"]
        ):
            raise ValueError(
                f"Beam {beam_id} lacks matching anchorage evidence. Rerun the workflow."
            )


def _component_issues(
    component: GravityComponentResultV1,
) -> tuple[dict[str, Any], ...]:
    return tuple(
        dict(issue)
        for issue in component.result_envelope.get("issues", ())
        if isinstance(issue, dict)
    )


def summarize_gravity_workflow_v1(
    request: GravityWorkflowRequestV1,
    result: GravityWorkflowResultV1 | GravityCalculationBookV1,
) -> dict[str, Any]:
    """Report current coverage, known failures and gaps without changing the result.

    Each check is a required component/action binding in this workflow. Both
    footing actions feed one component verdict. A known partial failure also
    belongs in the outstanding list. No design calculation is repeated.
    """
    request = _checked_request(request)
    ledger, expected = _current_load_path(request)
    matrix = build_component_applicability_matrix_v1(request)
    envelope = result.result_envelope
    stale = (
        request.model_hash != result.model_hash
        or request.load_model_hash != result.load_model_hash
        or ledger.ledger_hash != result.ledger_hash
        or request.design_basis_hash != result.design_basis_hash
        or envelope.get("freshness_status") == FreshnessStatus.STALE
    )
    actions = {row.action_id: row for row in result.actions}
    components = {c.component_id: c for c in result.components}
    if len(actions) != len(result.actions) or len(components) != len(result.components):
        raise ValueError(
            "Ambiguous gravity result with repeated action or component IDs"
        )
    if actions.keys() - {row.action_id for row in expected} or components.keys() - {
        item.component_id for item in matrix.entries
    }:
        raise ValueError("Unexpected action or component outside this gravity model")
    missing = [row.action_id for row in expected if row.action_id not in actions]
    changed = [
        row.action_id
        for row in expected
        if row.action_id in actions and actions[row.action_id] != row
    ]
    members: list[dict[str, Any]] = []
    checks: list[dict[str, Any]] = []
    for entry in matrix.entries:
        key = entry.component_id
        component = components.get(key)
        evidence = component.result_envelope if component else {}
        issues = _component_issues(component) if component else ()
        reasons = list(entry.hold_reasons) + [str(i["code"]) for i in issues]
        rows = [a for a in expected if a.component_id == key]
        required = _required_actions(rows)
        obsolete = stale or evidence.get("freshness_status") == FreshnessStatus.STALE
        if not component:
            reasons.append("MISSING_COMPONENT_RESULT")
        elif (
            component.kind != entry.kind
            or component.canonical_function != entry.canonical_function
        ):
            obsolete = True
        if any(a.action_id in changed for a in rows):
            obsolete = True
        if obsolete:
            reasons.append("STALE_RESULT")
        if any(a.action_id in missing for a in rows):
            reasons.append("MISSING_ACTION")
        if component and required != component.action_ids:
            reasons.append("UNBOUND_COMPONENT_ACTION")
        state = derive_overall_status(
            IntakeStatus(evidence.get("intake_status", "VALID")),
            CalculationStatus(evidence.get("calculation_status", "NOT_EVALUATED")),
            EngineeringStatus(evidence.get("engineering_status", "NOT_EVALUATED")),
        ).value
        # A governing design failure can coexist with incomplete supplied bars.
        reinforcement = (
            (component.result or {}).get("reinforcement_evaluation")
            if component
            else None
        )
        if obsolete:
            state = OverallStatus.STALE.value
        elif state in (OverallStatus.BLOCKED, OverallStatus.ERROR):
            reasons.append(state)
        elif any(
            code in reasons
            for code in (
                "SLAB_COMPONENT_REQUIRES_EFFECTIVE_ASPECT_RATIO_GT_2",
                "COLUMN_RESTRAINT_OUTSIDE_BRACED_SCOPE",
            )
        ):
            state = "UNSUPPORTED"
        elif (
            "MISSING_ACTION" in reasons
            or "UNBOUND_COMPONENT_ACTION" in reasons
            or (reinforcement and reinforcement.get("status") == "HOLD")
        ):
            state = OverallStatus.HOLD.value
        elif state in (OverallStatus.PASS, OverallStatus.FAIL) and (
            not component or component.result is None or entry.hold_reasons
        ):
            state = OverallStatus.NOT_EVALUATED.value
            reasons.append("INCOMPLETE_COMPONENT_RESULT")
        known_failure = (
            not obsolete
            and state not in (OverallStatus.BLOCKED, OverallStatus.ERROR)
            and (
                evidence.get("engineering_status") == EngineeringStatus.FAIL
                or evidence.get("overall_status") == OverallStatus.FAIL
                or (reinforcement or {}).get("checks", {}).get("has_known_failure")
                is True
            )
        )
        if known_failure and state == OverallStatus.PASS:
            state = OverallStatus.HOLD.value
            reasons.append("INCONSISTENT_COMPONENT_RESULT")
        resolved = state in (OverallStatus.PASS, OverallStatus.FAIL)
        if not resolved and not reasons:
            reasons.append(state)
        reasons = list(dict.fromkeys(reasons))
        members.append(
            {
                "component_id": key,
                "kind": entry.kind.value,
                "status": state,
                "known_failure": known_failure,
                "outstanding": not resolved,
                "issues": list(issues),
                "reasons": reasons,
            }
        )
        for action_id in required:
            checks.append(
                {
                    "check_id": action_id,
                    "component_id": key,
                    "evaluated": resolved,
                    "reasons": reasons,
                }
            )

    def ids(field: str) -> list[str]:
        return [m["component_id"] for m in members if m[field]]

    evaluated = [c["check_id"] for c in checks if c["evaluated"]]
    outstanding = [c["check_id"] for c in checks if not c["evaluated"]]
    obsolete_result = (
        stale or bool(changed) or any(m["status"] == "STALE" for m in members)
    )
    overall = envelope["overall_status"]
    if obsolete_result:
        overall = OverallStatus.STALE.value
    elif overall == "PASS" and (outstanding or missing or ids("known_failure")):
        overall = OverallStatus.HOLD.value
    return {
        "schema_version": "gravity-workflow-summary/v1",
        "overall_status": overall,
        "review_status": envelope["review_status"],
        "freshness_status": "STALE" if obsolete_result else "CURRENT",
        "model_hash": result.model_hash,
        "load_model_hash": result.load_model_hash,
        "design_basis_hash": result.design_basis_hash,
        "ledger_hash": result.ledger_hash,
        "workflow_result_hash": result.workflow_result_hash,
        "member_count": len(members),
        "member_status_counts": dict(Counter(m["status"] for m in members)),
        "passed_ids": [m["component_id"] for m in members if m["status"] == "PASS"],
        "failed_ids": ids("known_failure"),
        "held_ids": [m["component_id"] for m in members if m["status"] == "HOLD"],
        "outstanding_member_ids": ids("outstanding"),
        "members": members,
        "required_check_count": len(checks),
        "evaluated_check_count": len(evaluated),
        "outstanding_check_count": len(outstanding),
        "required_check_ids": [c["check_id"] for c in checks],
        "evaluated_check_ids": evaluated,
        "outstanding_check_ids": outstanding,
        "missing_action_ids": missing,
        "stale_action_ids": changed,
        "checks": checks,
        "coverage_complete": not outstanding and not missing and not stale,
    }


def build_gravity_calculation_book_v1(
    request: GravityWorkflowRequestV1,
    result: GravityWorkflowResultV1,
) -> GravityCalculationBookV1:
    """Bind accepted inputs, ledger, actions, results, and holds in one dossier."""
    request = _checked_request(request)

    if (
        request.model_hash != result.model_hash
        or request.load_model_hash != result.load_model_hash
    ):
        raise ValueError(
            "workflow result model or load-model identity does not match request"
        )
    if result.design_basis_hash is None:
        raise ValueError(
            "workflow result has no design basis identity; rerun the request"
        )
    if request.design_basis_hash != result.design_basis_hash:
        raise ValueError("workflow result design basis identity does not match request")
    ledger, expected = _current_load_path(request)
    if ledger.ledger_hash != result.ledger_hash:
        raise ValueError("workflow result ledger identity does not match replay")
    matrix = build_component_applicability_matrix_v1(request)
    if (
        result.actions != expected
        or result.applicability != matrix
        or result.practical_action_reconciliation
        != _practical_action_reconciliation(request, ledger)
        or len(result.components) != len(matrix.entries)
    ):
        raise ValueError("Incomplete or changed gravity load path. Rerun the workflow.")
    for entry, component in zip(matrix.entries, result.components, strict=True):
        required = _required_actions(
            [a for a in expected if a.component_id == entry.component_id]
        )
        if (
            component.component_id != entry.component_id
            or component.kind != entry.kind
            or component.canonical_function != entry.canonical_function
            or component.action_ids != required
        ):
            raise ValueError(
                f"Unbound gravity component {entry.component_id}. Rerun the workflow."
            )
    _verify_passing_beams(request, result)
    if result.result_envelope != _aggregate_envelope(result.components):
        raise ValueError(
            "Gravity result differs from the component decisions. Rerun the workflow."
        )
    issues = tuple(
        issue
        for component in result.components
        for issue in _component_issues(component)
    )
    max_residual = max((abs(item.residual_kn) for item in ledger.balances), default=0.0)
    return GravityCalculationBookV1(
        model_hash=result.model_hash,
        load_model_hash=result.load_model_hash,
        ledger_hash=result.ledger_hash,
        workflow_result_hash=result.workflow_result_hash,
        design_basis_hash=result.design_basis_hash,
        design_basis_snapshot=request.design_basis_snapshot(),
        model_snapshot=to_transport_value(request.building),
        load_snapshot=to_transport_value(request.loads),
        ledger_snapshot=to_transport_value(ledger),
        reconciliation={
            "all_balanced": ledger.all_balanced,
            "boundary_count": len(ledger.balances),
            "maximum_absolute_residual_kn": max_residual,
            "balance_tolerance_kn": request.loads.balance_tolerance_kn,
            "accepted_entry_count": ledger.accepted_entry_count,
            "blocked_entry_count": ledger.blocked_entry_count,
        },
        applicability=result.applicability,
        practical_action_reconciliation=result.practical_action_reconciliation,
        actions=result.actions,
        components=result.components,
        result_envelope=result.result_envelope,
        approved_exclusions=tuple(
            to_transport_value(item) for item in request.loads.approved_exclusions
        ),
        limitations=result.limitations,
        issues=issues,
    )


def run_gravity_workflow_with_book_v1(
    request: GravityWorkflowRequestV1,
) -> GravityWorkflowRunBundleV1:
    """Run the workflow and create its bound calculation book."""

    result = run_gravity_workflow_v1(request)
    return GravityWorkflowRunBundleV1(
        workflow_result=result,
        calculation_book=build_gravity_calculation_book_v1(request, result),
    )


def render_gravity_calculation_book_markdown_v1(
    book: GravityCalculationBookV1,
) -> str:
    """Render a compact human review view without changing calculation truth."""

    envelope_issues = book.result_envelope.get("issues", [])
    governing_issue = (
        envelope_issues[0]
        if isinstance(envelope_issues, list)
        and envelope_issues
        and isinstance(envelope_issues[0], dict)
        else None
    )
    lines = [
        "# Building Gravity Workflow V1 Calculation Book",
        "",
        f"- Overall status: `{book.result_envelope['overall_status']}`",
        *(
            [
                "- Governing reason: "
                f"`{governing_issue.get('code', 'UNSPECIFIED')}` — "
                f"{governing_issue.get('message', '')}"
            ]
            if governing_issue is not None
            else []
        ),
        f"- Model hash: `{book.model_hash}`",
        f"- Load-model hash: `{book.load_model_hash}`",
        f"- Ledger hash: `{book.ledger_hash}`",
        f"- Workflow-result hash: `{book.workflow_result_hash}`",
        f"- Formula identity: `{book.formula_version}`",
        f"- Review: `{book.review_disposition}`",
        "",
        "## Reconciliation",
        "",
        f"- All boundaries balanced: `{book.reconciliation['all_balanced']}`",
        f"- Boundaries checked: `{book.reconciliation['boundary_count']}`",
        "- Maximum absolute residual: "
        f"`{book.reconciliation['maximum_absolute_residual_kn']} kN`",
        "",
        "## Component dispositions",
        "",
        "| Component | Kind | Status | Canonical function |",
        "|---|---|---|---|",
    ]
    lines.extend(
        "| {id} | {kind} | {status} | `{function}` |".format(
            id=item.component_id,
            kind=item.kind.value,
            status=item.result_envelope["overall_status"],
            function=item.canonical_function,
        )
        for item in book.components
    )
    lines.extend(["", "## Supplied design bases", ""])
    if book.design_basis_hash is None:
        lines.append("Design basis identity is unavailable in this calculation book.")
    else:
        lines.extend([f"- Design basis hash: `{book.design_basis_hash}`", ""])
        for kind, bases in sorted(book.design_basis_snapshot.items()):
            for component_id, basis in sorted(bases.items()):
                lines.extend([f"### {kind.title()} {component_id}", ""])
                lines.extend(
                    f"    {line}"
                    for line in json.dumps(
                        basis, indent=2, ensure_ascii=False, sort_keys=True
                    ).splitlines()
                )
                lines.append("")
        if not any(book.design_basis_snapshot.values()):
            lines.append("No component design bases were supplied.")
    lines.extend(["", "## Explicit limitations", ""])
    lines.extend(f"- {item}" for item in book.limitations)
    lines.extend(["", "## Approved exclusions", ""])
    lines.extend(
        f"- `{item['category']}` — {item['reason']}"
        for item in book.approved_exclusions
    )
    lines.extend(["", "## Issues and holds", ""])
    if book.issues:
        lines.extend(
            f"- `{item.get('code', 'UNSPECIFIED')}` at "
            f"`{item.get('path', '$')}` — {item.get('message', '')}"
            for item in book.issues
        )
    else:
        lines.append("- None recorded.")
    lines.extend(
        [
            "",
            "> This calculation book records bounded software output. "
            "Qualified structural-engineering review remains required.",
            "",
        ]
    )
    return "\n".join(lines)
