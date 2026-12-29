"""F0 contract, recipe, result, and discovery convergence evidence."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from structural_lib.core.errors import InputContractError
from structural_lib.core.result_contract import FreshnessStatus, IntakeStatus
from structural_lib.core.version import get_library_content_identity
from structural_lib.design import summarize
from structural_lib.services.capabilities import get_supported_is456_capabilities
from structural_lib.services.family_facade_registry import FAMILY_FACADE_WORKFLOWS
from structural_lib.services.serialization import to_transport_value

pytestmark = pytest.mark.repo_only

_SCRIPT = (
    Path(__file__).resolve().parents[3]
    / "scripts"
    / "verify_lib_pro_013_f0_family_artifact.py"
)
_SPEC = importlib.util.spec_from_file_location("f0_family_artifact", _SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
recipes = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = recipes
_SPEC.loader.exec_module(recipes)


# Canonical JSON of the 13 requests saved by the 0.33.0 wheel (SHA-256
# a7ff26eb3ab892ac7b61722ece09ecff5465db31bd21ed1ef8690219a85d728b).
# A round trip through the same writer and reader cannot catch wire drift.
_RELEASE_REQUESTS = {
    "is456.beam.design/v1": "b60f948bc0be9ce4eecac044bdfa5ce0be6355aeca0de95d4a5cc413b88333ea",
    "is456.column.supplied-steel-check/v1": "1ac9594b002195d9d4bd23a21c59eff870dfff399cccd6a625759085e8340771",
    "is456.combined-footing.symmetric/v1": "9494fcc108cf8d5fad7b44b5ffb7d6be338f7c32792180b4d9bb0636f83bc5ed",
    "is456.deep-beam.simply-supported/v1": "b12b3ccde4d31a9dd5ca4ec72982a695d83595b2d5ebbc8bb8adcd05d7a78fa0",
    "is456.flat-slab.regular-interior/v1": "bc15b0d2dac6d04b9dd297ae771fb761c3ed89d55dd1e0d814968f57e99273b0",
    "is456.isolated-footing.concentric/v1": "bc840b06ccf1f0d32b388ffcdc56703edb39d074161bb38886c084a5abc1661d",
    "is456.slab.continuous-one-way/v1": "8f1c898084123eab93c98c4b844ad2464dfe215defed17fac31c4df0b28fffdb",
    "is456.slab.one-way/v1": "6a440885fe81023d0704c8470ecf754650fdfbaf0f07661651a03b0970d0986d",
    "is456.slab.two-way/v1": "1da369569c15c8408ffa1fbc971bc535b0895a598dad9011217a018fd0be8b0b",
    "is456.staircase.straight-flight/v1": "f999073f029c74617369db2bd86b35e0b3e11f2c5bd16a2e9633802e19a445f0",
    "is456.strap-footing.property-line/v1": "c1676f8bc2a562ae3672a7c2013994320cd32c14b6cb7605ff6299f559f62f55",
    "is456.torsion.design/v1": "efffbd91ada344c47947d8a08af10032cee505ba36365ca7bdc5ac7c4e03e4ec",
    "is456.wall.braced-axial/v1": "799268807869260aae067f37ce8f612e597241a49836d452ce0447f7bfef7061",
}


@pytest.mark.parametrize("recipe", recipes.recipe_specs(), ids=lambda r: r.journey_id)
def test_json_loaders_preserve_typed_requests_and_field_errors(recipe):
    module = __import__(recipe.module, fromlist=[recipe.loader])
    expected = getattr(module, recipe.loader)(recipe.payload)
    load_json = getattr(module, recipe.loader + "_json")
    text = expected.model_dump_json()
    normalized = json.dumps(
        json.loads(text), sort_keys=True, separators=(",", ":")
    ).encode()
    assert (
        hashlib.sha256(normalized).hexdigest() == _RELEASE_REQUESTS[recipe.journey_id]
    )
    assert load_json(text) == expected
    assert load_json(b"\xef\xbb\xbf" + text.encode("utf-8")) == expected

    invalid = json.loads(text)
    recipes._set_path(invalid, recipe.invalid_path, recipe.invalid_value)
    with pytest.raises(InputContractError) as error:
        load_json(json.dumps(invalid))
    assert error.value.issues


@pytest.mark.parametrize("invalid", [True, 1.0, "1"])
def test_deep_beam_requires_an_integer_face_grid_count(invalid):
    from structural_lib.design.is456 import deep_beam

    recipe = next(
        recipe
        for recipe in recipes.recipe_specs()
        if recipe.module == deep_beam.__name__
    )
    payload = deepcopy(recipe.payload)
    payload["geometry_topology"]["beam_width_mm"] = 200.0
    payload["materials_reinforcement"].update(
        face_grid_count=1,
        vertical_side_bar_spacing_mm=200.0,
        horizontal_side_bar_spacing_mm=175.0,
    )
    assert deep_beam.design(deep_beam.load(payload)).engineering_status.value == "HOLD"

    payload["materials_reinforcement"]["face_grid_count"] = invalid
    for load, value in (
        (deep_beam.load, payload),
        (deep_beam.load_json, json.dumps(payload)),
    ):
        with pytest.raises(InputContractError) as error:
            load(value)
        assert [issue.path for issue in error.value.issues] == [
            "materials_reinforcement.face_grid_count"
        ]


def test_isolated_footing_reports_unsupported_grade_at_intake():
    from structural_lib.design.is456 import isolated_footing

    recipe = next(
        recipe
        for recipe in recipes.recipe_specs()
        if recipe.module == isolated_footing.__name__
    )
    payload = deepcopy(recipe.payload)
    materials = payload["materials_reinforcement"]
    materials["footing_concrete_fck_nmm2"] = 40
    request = isolated_footing.load(payload)
    assert request.materials_reinforcement.footing_concrete_fck_nmm2 == 40
    assert isolated_footing.design(request).calculation.depth_candidates

    materials["footing_concrete_fck_nmm2"] = 45
    with pytest.raises(InputContractError) as error:
        isolated_footing.load(payload)
    assert [issue.path for issue in error.value.issues] == [
        "materials_reinforcement.footing_concrete_fck_nmm2"
    ]


def test_isolated_footing_typed_facade_accepts_reviewed_bend_geometry():
    from structural_lib.design.is456 import isolated_footing

    recipe = next(
        recipe
        for recipe in recipes.recipe_specs()
        if recipe.module == isolated_footing.__name__
    )
    payload = deepcopy(recipe.payload)
    bars = payload["materials_reinforcement"]
    bars["bottom_bar_end_arrangement"] = "bend_90"
    without_geometry = isolated_footing.design(isolated_footing.load(payload))
    assert without_geometry.engineering_status.value == "HOLD"

    bars.update(bend_internal_radius_mm=24.0, extension_after_bend_mm=144.0)
    payload["evidence_review"].update(
        bend_geometry_source_reference="example:reviewed-bend-90",
        bend_geometry_source_is_approved=True,
    )
    request = isolated_footing.load_json(json.dumps(payload))
    result = isolated_footing.design(request)
    assert result.engineering_status.value == "FAIL"
    assert result.calculation.dowel_path_check.holds == ("DOWEL_PATH_MISSING",)
    assert result.calculation.detailing_status == "FAIL"
    assert result.calculation.detailing.cage.clashing_corners == 4
    detailing = result.calculation.detailing
    assert detailing is not None
    for row in (detailing.lower, detailing.upper):
        assert row is not None
        assert row.end_anchorage.arrangement == "bend_90"
        assert row.end_anchorage.anchorage_is_adequate
        assert row.total_bar_length_mm > row.straight_bar_length_mm


@pytest.mark.parametrize(
    "recipe",
    [r for r in recipes.recipe_specs() if r.module.rsplit(".", 1)[-1] != "beam"],
    ids=lambda recipe: recipe.journey_id,
)
def test_public_typed_builders_preserve_requests_results_and_error_paths(recipe):
    module = __import__(recipe.module, fromlist=[recipe.loader])
    loaded = getattr(module, recipe.loader)(recipe.payload)
    builder_name = "input" + recipe.loader.removeprefix("load")
    builder = getattr(module, builder_name)
    # Each model type is available at the documented facade import path.
    groups = {
        name: getattr(loaded, name)
        for name in type(loaded).model_fields
        if name != "schema_version"
    }
    for value in groups.values():
        assert getattr(module, type(value).__name__) is type(value)
    rebuilt = builder(**groups)
    mapped = builder(**recipe.payload)
    assert rebuilt == mapped == loaded
    result = getattr(module, recipe.operation)(rebuilt)
    assert result.to_dict() == getattr(module, recipe.operation)(loaded).to_dict()
    with pytest.raises(InputContractError) as error:
        builder(**{**recipe.payload, next(iter(groups)): {}})
    assert any(
        issue.path.startswith(next(iter(groups))) for issue in error.value.issues
    )


def test_all_thirteen_facade_classes_run_valid_and_invalid_recipes() -> None:
    receipts = recipes.run_recipes()

    assert len(receipts) == 13
    assert {item["journey_id"] for item in receipts} == {
        item.journey_id for item in FAMILY_FACADE_WORKFLOWS
    }
    assert all(item["invalid_issue_codes"] for item in receipts)
    assert {item["engineering_status"] for item in receipts} == {
        "PASS",
        "FAIL",
        "HOLD",
    }


def test_evidence_heavy_schemas_expose_exactly_five_required_groups() -> None:
    request_names = {
        "braced-wall-input/v1",
        "straight-flight-staircase-input/v1",
        "simply-supported-deep-beam-input/v1",
        "regular-interior-flat-slab-input/v1",
        "concentric-isolated-footing-input/v1",
        "symmetric-combined-footing-input/v1",
        "property-line-strap-footing-input/v1",
    }
    for recipe in recipes.recipe_specs():
        if recipe.payload.get("schema_version") in request_names:
            raise AssertionError("recipes must rely on the frozen contract default")
        module = __import__(recipe.module, fromlist=[recipe.loader])
        request = getattr(module, recipe.loader)(recipe.payload)
        if request.schema_version not in request_names:
            continue
        schema = type(request).model_json_schema(mode="validation")
        required = set(schema["required"])
        assert required == {
            "identity_source",
            "geometry_topology",
            "actions",
            "materials_reinforcement",
            "evidence_review",
        }


@pytest.mark.parametrize(
    "recipe",
    [r for r in recipes.recipe_specs() if r.module.endswith(".slab")],
    ids=lambda r: r.journey_id,
)
def test_slab_layout_null_is_distinct_from_using_only_declared_depth(recipe):
    module = __import__(recipe.module, fromlist=[recipe.loader])
    load = getattr(module, recipe.loader + "_json")
    request = load(json.dumps(recipe.payload))
    saved = json.loads(request.model_dump_json())
    assert saved["geometry"] == recipe.payload["geometry"]
    saved["geometry"]["bar_layout"] = None
    explicit = load(json.dumps(saved))
    assert to_transport_value(explicit) == saved
    result = getattr(module, recipe.operation)(explicit)
    assert summarize(result, current_request=request).status == "STALE"


_NEW_REINFORCEMENT = {
    "deep_beam": {"tie_layout"},
    "wall": {
        "nominal_cover_mm",
        "maximum_aggregate_size_mm",
        "vertical_steel_not_required_for_compression",
    },
    "staircase": {
        "lower_landing",
        "upper_landing",
        "clear_cover_mm",
        "main_bars_outer",
        "maximum_aggregate_size_mm",
    },
    "flat_slab": {"bar_layout"},
    "isolated_footing": {"dowel_path", "mat_grid", "mat_transverse_tolerance_mm"},
    "combined_footing": {
        "bottom_outer_layer",
        "top_longitudinal_bar_count",
        "bottom_longitudinal_bar_count",
        "transverse_bar_count",
        "top_longitudinal_effective_depth_mm",
        "bottom_longitudinal_effective_depth_mm",
        "transverse_effective_depth_mm",
    },
    "strap_footing": {
        "top_row_from_top_mm",
        "bottom_row_from_top_mm",
        "first_side_row_from_top_mm",
    },
}


@pytest.mark.parametrize(
    "recipe",
    [
        r
        for r in recipes.recipe_specs()
        if r.module.split(".")[-1] in _NEW_REINFORCEMENT
    ],
    ids=lambda r: r.journey_id,
)
def test_released_reinforcement_fields_round_trip_without_losing_explicit_nulls(recipe):
    module = __import__(recipe.module, fromlist=[recipe.loader])
    load = getattr(module, recipe.loader + "_json")
    run = getattr(module, recipe.operation)
    request = load(json.dumps(recipe.payload))
    group = "materials_reinforcement"
    new = _NEW_REINFORCEMENT[recipe.module.split(".")[-1]]
    expected = deepcopy(recipe.payload[group])
    if "dowel_path" in new:
        expected.update(bend_internal_radius_mm=None, extension_after_bend_mm=None)
    saved = json.loads(request.model_dump_json())
    assert saved[group] == expected
    result = run(request)
    assert saved == result.to_dict()["request"] == to_transport_value(request)
    schema = type(request.materials_reinforcement).model_json_schema(
        mode="serialization"
    )
    assert set(schema["properties"]) == set(expected) | new

    for field in new:
        original = deepcopy(saved)
        original[group][field] = None
        supplied = load(json.dumps(original))
        assert json.loads(supplied.model_dump_json()) == original
        assert to_transport_value(supplied) == original
        checked = run(supplied)
        assert checked.to_dict()["request"] == original
        assert (
            checked.envelope.result_identity.input_hash
            != result.envelope.result_identity.input_hash
        )
        assert summarize(result, current_request=supplied).status == "STALE"
        assert summarize(checked, current_request=request).status == "STALE"


def test_schema_and_result_status_are_finite_and_orthogonal() -> None:
    for recipe in recipes.recipe_specs():
        module = __import__(recipe.module, fromlist=[recipe.loader])
        request = getattr(module, recipe.loader)(recipe.payload)
        result = getattr(module, recipe.operation)(request)
        payload = result.to_dict()

        view = summarize(result, current_request=request)
        assert view.scope == result.envelope.result_identity.calculation_identity
        assert view.case_id == request.identity.case_id and view.checks
        assert (
            view.status == view.engineering_status == recipe.expected_engineering_status
        )
        assert view.eligible == result.is_ok == (view.status == "PASS")
        assert view.review_required and result.to_dict() == payload
        assert view.status != "FAIL" or view.failed_checks
        assert view.status != "HOLD" or view.open_checks
        original_identity = result.envelope.result_identity
        assert (
            original_identity.library_content_identity == get_library_content_identity()
        )
        for change in (
            {"input_hash": "a" * 64},
            {"library_version": "0.0.0-other"},
            {"library_content_identity": "b" * 64},
            {"library_content_identity": None},
        ):
            expired = replace(
                result,
                envelope=replace(
                    result.envelope,
                    result_identity=replace(original_identity, **change),
                ),
            )
            stale = summarize(expired, current_request=request)
            assert not expired.is_ok and not stale.eligible
            assert (
                stale.status == "STALE"
                and stale.engineering_status == view.engineering_status
            )
            assert expired.to_dict()["envelope"]["overall_status"] == "STALE"
        for edit, expected in (
            ({"freshness_status": FreshnessStatus.STALE}, "STALE"),
            ({"intake_status": IntakeStatus.PARTIAL}, "HOLD"),
        ):
            changed = replace(result, envelope=replace(result.envelope, **edit))
            assert not changed.is_ok and not summarize(changed).eligible
            assert summarize(changed).status == expected
        json.dumps(payload, allow_nan=False)
        assert payload["envelope"]["intake_status"] == "VALID"
        assert payload["envelope"]["calculation_status"] == "COMPLETED"
        assert payload["envelope"]["engineering_status"] == (
            recipe.expected_engineering_status
        )
        assert payload["envelope"]["qualified_review_required"] is True


def test_design_functions_reject_unvalidated_request_objects() -> None:
    for recipe in recipes.recipe_specs():
        module = __import__(recipe.module, fromlist=[recipe.operation])
        with pytest.raises(InputContractError, match="request must be"):
            getattr(module, recipe.operation)(object())


def test_capability_truth_remains_thirteen_supported_and_held_families_unchanged() -> (
    None
):
    supported = get_supported_is456_capabilities()
    coverage = json.loads(
        (
            Path(__file__).resolve().parents[3]
            / "docs"
            / "verification"
            / "indian-code-capability-coverage.json"
        ).read_text(encoding="utf-8")
    )
    # The service authority contains ten IS 456 families.  The cross-standard
    # coverage authority adds the three retained IS 13920 families.
    assert len(supported) == 10
    assert coverage["capability_summary"] == {
        "supported_families": 13,
        "held_families": 8,
        "total_declared_families": 21,
        "supported_pct": 61.9,
    }
    assert {item.element for item in supported} >= {
        "beam",
        "column",
        "solid_slab",
        "wall",
        "stair",
        "deep_beam",
        "flat_slab",
        "isolated_footing",
        "combined_footing",
        "strap_footing",
    }


@pytest.mark.parametrize("recipe", recipes.recipe_specs(), ids=lambda r: r.journey_id)
def test_every_family_admission_defaults_schema_and_json_policy(recipe):
    """Exercise shared policy through each real facade, including JSON intake."""
    from jsonschema import Draft202012Validator

    module = __import__(recipe.module, fromlist=[recipe.loader])
    load = getattr(module, recipe.loader)
    load_json = getattr(module, recipe.loader + "_json")
    request = load(recipe.payload)
    schema = type(request).model_json_schema()
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(request.model_dump(mode="json"))
    assert (
        request.schema_version == type(request).model_fields["schema_version"].default
    )
    assert load_json(request.model_dump_json()) == request

    def numeric_leaf(value, model, path=()):
        for name, item in value.items():
            if type(item) in (int, float) and model.model_fields[name].is_required():
                return (*path, name)
            if isinstance(item, dict):
                found = numeric_leaf(item, getattr(model, name), (*path, name))
                if found:
                    return found
        return None

    path = numeric_leaf(recipe.payload, request)
    assert path is not None
    for invalid in (True, None, "123", float("inf"), float("nan")):
        payload = deepcopy(recipe.payload)
        parent = payload
        for part in path[:-1]:
            parent = parent[part]
        parent[path[-1]] = invalid
        with pytest.raises(InputContractError):
            load(payload)
        with pytest.raises(InputContractError):
            load_json(json.dumps(payload))

    with pytest.raises(InputContractError):
        load({**recipe.payload, "ignored_structural_input": 1})
    group = next(k for k, v in recipe.payload.items() if isinstance(v, dict))
    payload = deepcopy(recipe.payload)
    payload[group]["ignored_structural_input"] = 1
    with pytest.raises(InputContractError):
        load(payload)
    payload = deepcopy(recipe.payload)
    del payload[group]
    with pytest.raises(InputContractError):
        load(payload)
    duplicate = (
        '{"schema_version":'
        + json.dumps(request.schema_version)
        + ","
        + request.model_dump_json()[1:]
    )
    with pytest.raises(InputContractError) as error:
        load_json(duplicate)
    assert any(issue.code == "DUPLICATE_JSON_KEY" for issue in error.value.issues)


def test_deep_beam_layout_is_bound_to_the_saved_result():
    from structural_lib.design.is456 import deep_beam

    data = deepcopy(
        next(
            r.payload for r in recipes.recipe_specs() if r.module == deep_beam.__name__
        )
    )
    held = deep_beam.design(deep_beam.load(data))
    assert "tie_layout" in summarize(held).open_checks
    layout = {
        "bar_centres_mm": [[85, 60], [215, 60], [85, 250], [215, 250]],
        "nominal_cover_mm": 25,
        "maximum_aggregate_size_mm": 20,
        "left_support_width_mm": 200,
        "right_support_width_mm": 200,
        "left_end_distance_mm": 900,
        "right_end_distance_mm": 900,
    }
    data["materials_reinforcement"]["tie_layout"] = layout
    request = deep_beam.load_json(json.dumps(data))
    good = deep_beam.design(request)
    assert summarize(good).eligible
    assert good.to_dict()["request"] == {
        **data,
        "schema_version": request.schema_version,
    }
    layout["right_end_distance_mm"] = 800
    failed = deep_beam.design(deep_beam.load(data))
    assert "right_end_fit" in summarize(failed).failed_checks
    assert summarize(replace(good, calculation=failed.calculation)).status == "STALE"
    actions = request.actions.model_copy(update={"hanging_load_kn": 400})
    with pytest.raises(InputContractError):
        deep_beam.design(request.model_copy(update={"actions": actions}))
