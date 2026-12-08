---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: guide
complexity: advanced
tags: [is456, building-gravity, cookbook]
---

# Building Gravity V1

Start with the maintained 10 m × 4 m hall to follow loads from a rectangular
slab through two simply supported beams, four braced axial-only columns and
four footing destinations. The 3 m storey uses a 150 mm slab, 300 × 700 mm
beams and 300 × 300 mm columns. The example includes one-way slab and
column checks, beam reinforcement recommendations, and footing checks
with outstanding detailing inputs.

[All request fields and defaults](../../reference/building-gravity-v1-fields.md)
· [Topology and calculation rules](../../specs/building-gravity-v1.md)

## Run the packaged example in Python

```python
from math import isclose

from structural_lib import (
    get_gravity_workflow_example_request_v1,
    run_gravity_workflow_with_book_v1,
)

request = get_gravity_workflow_example_request_v1()
bundle = run_gravity_workflow_with_book_v1(request)
result = bundle.workflow_result
book = bundle.calculation_book
actions = {item.action_id: item for item in result.actions}

beam = actions["action:ULS_1_5_DL_LL:B1"]
assert isclose(beam.moment_knm, 407.8125)
assert isclose(beam.shear_kn, 163.125)
assert book.workflow_result_hash == result.workflow_result_hash
assert book.reconciliation["boundary_count"] == 26
assert book.reconciliation["all_balanced"]
assert result.result_envelope["overall_status"] == "HOLD"
assert result.result_envelope["issues"][0]["code"] == (
    "BEAM_SUPPLIED_REINFORCEMENT_NOT_SUPPLIED"
)
```

The ledger and the component checks answer different questions. A balanced
ledger reconciles the assigned vertical actions. A component can still hold
for missing evidence or fail a completed check. Review the component
envelopes before interpreting the aggregate. A held component can leave the
aggregate at HOLD while completed components retain their FAIL dispositions.

## Create a request for your inputs

Use `RectangularGravityWorkflowBuilderInputV1` and pass it as
`builder_input` to `build_rectangular_gravity_workflow_request_v1`. Supply
dimensions, concrete properties, loads, live-load category, source identities,
inclusion decisions, service and factored combinations, support assumptions
and a reconciliation tolerance. Every builder argument except the schema
version is required. Pass empty arrays explicitly when there are no assigned
practical actions or a component basis is unavailable. The builder computes
the model and load hashes and assigns node, panel and member IDs.

Use `GravityWorkflowRequestV1.model_validate(document)` for a Python mapping
or `model_validate_json(text)` for JSON. A manually built request must bind
`model_hash` to `building.accepted_model_hash` and `load_model_hash` to
`loads.load_model_hash`. The load model also carries the same building
hash. Rebuild the request after changing geometry, loads or combinations.
Changing a component basis changes the design-basis identity in the result.

`GravityPracticalActionV1` represents caller-assigned full-span line,
point, or slab-area loads. Supply the actual destination, case, units and
source reference. A beam point action requires a station in mm measured from
the beam start and within its span. The calculation book preserves one
reconciliation record per accepted action. IS 875 load generation, lateral
actions, live-load reduction and frame analysis are outside the V1 scope.

For footings, the load ledger ends at the column's axial handoff. Complete
footing service and factored actions require a separately provided or
verified allowance for footing self-weight and overburden. The external
soil pressure and detailing basis have their own fields and review evidence.

## Inspect each layer

| Python call | Returns |
| --- | --- |
| `get_gravity_workflow_example_request_v1()` | Typed maintained request |
| `get_gravity_workflow_example_document_v1()` | JSON-ready request without computed-only nested hashes |
| `get_gravity_workflow_definition_v1()` | Scope, transport routes and maintained example |
| `build_rectangular_gravity_workflow_request_v1(builder_input)` | Hash-bound request from the rectangular input |
| `run_gravity_workflow_v1(request)` | Member actions, component results and the workflow disposition |
| `run_gravity_workflow_with_book_v1(request)` | Workflow result and bound calculation book |
| `services.gravity_loads.build_gravity_load_ledger_v1(building, loads)` | Source, transfer and combination ledger |
| `services.gravity_workflow.build_gravity_member_actions_v1(request, ledger)` | Member actions from the bound ledger |
| `services.gravity_workflow.build_component_applicability_matrix_v1(request)` | Per-component prerequisite dispositions |
| `services.gravity_calculation_book.build_gravity_calculation_book_v1(request, result)` | Calculation book bound to a matching result |
| `services.gravity_calculation_book.render_gravity_calculation_book_markdown_v1(book)` | Markdown report |

Call the unprefixed functions from `structural_lib`. Resolve the service module
paths relative to `structural_lib`. The book records model, load, design-basis,
ledger and result identities with the actions, component dispositions and source
reconciliation.

```python
from structural_lib import (
    GravityWorkflowRequestV1,
    get_gravity_workflow_definition_v1,
    get_gravity_workflow_example_document_v1,
    run_gravity_workflow_v1,
)
from structural_lib.services.gravity_calculation_book import (
    build_gravity_calculation_book_v1,
    render_gravity_calculation_book_markdown_v1,
)
from structural_lib.services.gravity_loads import build_gravity_load_ledger_v1
from structural_lib.services.gravity_workflow import (
    build_component_applicability_matrix_v1,
    build_gravity_member_actions_v1,
)

document = get_gravity_workflow_example_document_v1()
assert get_gravity_workflow_definition_v1().example_request == document
request = GravityWorkflowRequestV1.model_validate(document)
ledger = build_gravity_load_ledger_v1(request.building, request.loads)
result = run_gravity_workflow_v1(request)
assert build_gravity_member_actions_v1(request, ledger) == result.actions
assert build_component_applicability_matrix_v1(request) == result.applicability

book = build_gravity_calculation_book_v1(request, result)
report = render_gravity_calculation_book_markdown_v1(book)
assert "BEAM_SUPPLIED_REINFORCEMENT_NOT_SUPPLIED" in report
```

## Run the same request through the CLI or review page

```bash
python -m structural_lib gravity-v1 example -o gravity-request.json
python -m structural_lib gravity-v1 gravity-request.json -o gravity-result.json
python -m structural_lib gravity-v1 gravity-request.json --format markdown -o gravity-review.md
```

`input` is the request filename or `example`. `--format` defaults to
`json` and also accepts `markdown` for a result. `-o` and `--output` name
the output file. Omit the path to write to stdout. Inspect the reported
disposition even when the command returns exit code 0.

On a running FastAPI instance, `GET /api/v1/building-gravity/v1/definition`
returns the definition and example in `data`. Send the same request body to
`POST /api/v1/building-gravity/v1/run`. A successful calculation returns the
bundle in `data`, including any HOLD or FAIL. A malformed or out-of-scope
request is rejected with HTTP 422.

In the workbench at `/workbench/building-gravity/v1`, load the maintained
example or paste the generated request. Run the gravity review and inspect the
accepted result and calculation book. Run again after editing the request to
produce the book for the new inputs.
