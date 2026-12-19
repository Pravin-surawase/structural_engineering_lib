"""Executable truth checks for the pre-1.0 API classification registry."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.repo_only

_SCRIPT = (
    Path(__file__).resolve().parents[2] / "scripts" / "generate_api_classification.py"
)
_SPEC = importlib.util.spec_from_file_location("generate_api_classification", _SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
classification = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = classification
_SPEC.loader.exec_module(classification)


@pytest.mark.parametrize("language", ["python", "", "bash"])
def test_markdown_api_alias_does_not_turn_a_link_into_a_caller(
    tmp_path, monkeypatch, language
):
    path = tmp_path / "guide.md"
    path.write_text(
        f"```{language}\nfrom structural_lib import api\napi.export_bbs(x, y)\n```\n"
        "[API reference](../reference/api.md)\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(classification, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(classification, "_iter_text_files", lambda: [path])
    _, _, callers = classification._scan_callers(
        {"structural_lib.api": {"export_bbs"}}, {"structural_lib.api"}
    )
    assert [caller["target"] for caller in callers] == ["structural_lib.api.export_bbs"]


def test_quickstart_compatibility_exception_is_per_consumer_symbol(
    tmp_path, monkeypatch
):
    path = tmp_path / "docs/developers/platform-guide.md"
    path.parent.mkdir(parents=True)
    path.write_text(
        "```python\nfrom structural_lib import api\napi.export_bbs(x, y)\n"
        "api.design_beam_is456(x)\n```\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(classification, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(classification, "_iter_text_files", lambda: [path])
    _, _, callers = classification._scan_callers(
        {"structural_lib.api": {"export_bbs", "design_beam_is456"}},
        {"structural_lib.api"},
    )
    outcomes = {caller["public_name"]: caller["disposition"] for caller in callers}
    assert outcomes["export_bbs"] == "INTENTIONAL_PUBLIC_FACADE"
    assert outcomes["design_beam_is456"] == "BLOCKED_AMBIGUOUS_OWNER"


def test_parameterized_alias_owner_resolves_to_alias_not_typing_factory() -> None:
    from scripts.generate_api_classification import _canonical_owner

    from structural_lib import BeamLineComparisonComponentV1

    assert (
        _canonical_owner(
            BeamLineComparisonComponentV1,
            "structural_lib.BeamLineComparisonComponentV1",
        )
        == "structural_lib.BeamLineComparisonComponentV1"
    )


def test_every_facade_symbol_has_exactly_one_classification() -> None:
    registry = classification.build_registry()

    for surface in registry["surfaces"]:
        names = [record["name"] for record in surface["symbols"]]
        assert len(names) == len(set(names))
        assert surface["classified_symbol_count"] == len(names)
        assert all(
            record["classification"]
            in {"stable", "preview", "compatibility", "internal"}
            for record in surface["symbols"]
        )
        assert all(
            record["claim_disposition"]
            in {"canonical", "advanced", "compatibility", "hold", "internal"}
            for record in surface["symbols"]
        )
        assert all(record["documentation"]["role"] for record in surface["symbols"])


def test_positional_policy_retains_reviewed_forms_and_rejects_signature_drift(
    monkeypatch,
):
    import inspect

    from structural_lib import api

    registry = classification.build_registry()
    # 32 compatibility functions plus one root-only observation evidence API.
    assert registry["signature_policy"]["reviewed_exception_count"] == 33
    original = api.check_beam_ductility
    signature = inspect.signature(original)
    extra = inspect.Parameter(
        "unreviewed_input", inspect.Parameter.KEYWORD_ONLY, default=None
    )
    monkeypatch.setattr(
        original,
        "__signature__",
        signature.replace(parameters=[*signature.parameters.values(), extra]),
        raising=False,
    )
    with pytest.raises(RuntimeError, match="Unreviewed positional signature deviation"):
        classification.build_registry()


def test_new_positional_deviation_fails_without_an_exception():
    import types

    module = types.ModuleType("s3_unreviewed_surface")

    def new_api(a, b, c, d):
        return a + b + c + d

    module.new_api = new_api
    sys.modules[module.__name__] = module
    try:
        with pytest.raises(
            RuntimeError, match="Unreviewed positional signature deviation"
        ):
            classification._signature_policy(
                [
                    {
                        "module": module.__name__,
                        "symbols": [
                            {
                                "name": "new_api",
                                "qualified_name": "s3_unreviewed_surface.new_api",
                                "declared_export": True,
                                "kind": "function",
                            }
                        ],
                    }
                ]
            )
    finally:
        del sys.modules[module.__name__]


def test_normal_pre1_registry_makes_no_stable_export_promise() -> None:
    registry = classification.build_registry()

    assert registry["release_channel"] == "normal"
    assert classification._release_channel("0.24.0a1") == "alpha"
    assert registry["stable_exports"] == []
    for surface in registry["surfaces"]:
        assert all(
            record["classification"] != "stable" for record in surface["symbols"]
        )


def test_public_looking_callable_leakage_is_explicitly_internal() -> None:
    registry = classification.build_registry()

    for surface in registry["surfaces"]:
        for record in surface["symbols"]:
            if not record["declared_export"]:
                assert record["classification"] == "internal"
                assert record["claim_disposition"] == "internal"


def test_canonical_task_api_is_capability_bound_and_artifact_scoped() -> None:
    registry = classification.build_registry()

    assert registry["schema_version"] == "2.0"
    assert registry["claim_surface_matrix_schema_version"] == (
        "claim-surface-matrix/v1"
    )
    assert "design_beam_is456" in registry["canonical_task_exports"]
    assert registry["canonical_journey_ids"][0] == "is456.beam.design/v1"
    assert len(registry["canonical_journey_ids"]) == 13
    assert {item["journey_id"] for item in registry["family_facade_workflows"]} == set(
        registry["canonical_journey_ids"]
    )
    assert all(
        item["request_schema"]["type"] == "object"
        and item["request_schema"]["additionalProperties"] is False
        for item in registry["family_facade_workflows"]
    )
    assert all(
        not item["unowned_field_paths"]
        and item["request_field_count"] > 0
        and item["request_field_contracts"]
        and item["validator_inventory"]
        and item["cookbook_path"].endswith(".md")
        and item["consumer_contract"].startswith("to_dict()")
        for item in registry["family_facade_workflows"]
    )
    assert registry["canonical_support_exports"] == [
        "EffectiveDepthBasisV1",
        "EffectiveDepthResolutionV1",
    ]
    assert registry["artifact_boundaries"]["not_in_wheel"] == [
        "fastapi_app",
        "react_app",
        "clients",
    ]
    journey = registry["canonical_reference_journey"]
    assert journey["task_id"] == "is456.beam.design/v1"
    assert journey["input_contract"] == "beam-design-input/v1"
    assert journey["result_contract"] == (
        "beam-design-result/v1 + structural-result-envelope/v2"
    )
    assert {surface["artifact"] for surface in journey["surfaces"]} == {
        "wheel",
        "exact_head_application",
        "repository_clients",
    }
    assert journey["compatibility_holds"] == [
        {
            "surface": "websocket_design",
            "locator": "/ws/design/{session_id}",
            "condition": "missing structural-result-envelope/v2",
            "outcome": "HOLD",
        }
    ]
    service = next(
        surface
        for surface in registry["surfaces"]
        if surface["module"] == "structural_lib.services.api"
    )
    dispositions = {
        record["name"]: record["claim_disposition"] for record in service["symbols"]
    }
    assert dispositions["design_beam_is456"] == "compatibility"
    assert dispositions["create_jobs_from_etabs_csv"] == "hold"
    facade = next(
        surface
        for surface in registry["surfaces"]
        if surface["module"] == "structural_lib.design.is456.beam"
    )
    facade_dispositions = {
        record["name"]: record["claim_disposition"] for record in facade["symbols"]
    }
    assert facade_dispositions["design"] == "canonical"
    assert facade_dispositions["design_and_detail"] == "canonical"
    family_facade_modules = {
        item["module"] for item in registry["family_facade_workflows"]
    }
    classified_modules = {surface["module"] for surface in registry["surfaces"]}
    assert family_facade_modules <= classified_modules


def test_beam_documentation_slice_has_no_baselined_or_current_debt() -> None:
    registry = classification.build_registry()
    contract = registry["documentation_contract"]

    assert contract["schema_version"] == "api-documentation-contract/v1"
    assert not contract["unbaselined_debt"]
    assert not any(
        item["qualified_name"].startswith("structural_lib.design.is456.beam.")
        for item in contract["current_debt"]
    )
    assert not any(
        name.startswith("structural_lib.design.is456.beam.")
        for name in contract["temporary_debt_baseline"]
    )

    beam_surface = next(
        surface
        for surface in registry["surfaces"]
        if surface["module"] == "structural_lib.design.is456.beam"
    )
    records = {item["name"]: item for item in beam_surface["symbols"]}
    for operation in contract["exact_wheel_beam_operations"]:
        documentation = records[operation]["documentation"]
        assert documentation["role"] == "CANONICAL_WORKFLOW_OPERATION"
        assert not documentation["missing_docstring_sections"]
        assert documentation["signature"]
        assert documentation["example_ids"]

    example_ids = {item["example_id"] for item in contract["example_inventory"]}
    assert len(example_ids) == len(contract["example_inventory"])
    assert {item["kind"] for item in contract["example_inventory"]} >= {
        "VALID",
        "INVALID",
        "ENGINEERING_FAIL",
        "ENGINEERING_HOLD",
        "DOCSTRING",
    }


def test_documentation_contract_detects_missing_canonical_sections() -> None:
    def undocumented(request: object) -> object:
        """Incomplete canonical operation."""

        return request

    record = classification._documentation_record(
        value=undocumented,
        qualified_name="example.undocumented",
        kind="function",
        declared_export=True,
        claim_disposition="canonical",
    )

    assert set(record["missing_docstring_sections"]) == set(
        classification._CANONICAL_DOCSTRING_SECTIONS
    )


def test_developer_entry_points_are_classified_as_preview_operations():
    symbols = {
        row["qualified_name"]: row
        for surface in classification.build_registry()["surfaces"]
        for row in surface["symbols"]
    }
    for name in (
        "summarize",
        "is456.beam.required_steel",
        "is456.beam.rectangular_section",
    ):
        entry = symbols[f"structural_lib.design.{name}"]
        assert entry["declared_export"] and entry["classification"] == "preview"
        assert entry["claim_disposition"] == "canonical"
        assert not entry["documentation"]["missing_docstring_sections"]
