---
owner: Main Agent
status: active
last_updated: 2026-09-27
doc_type: reference
complexity: intermediate
tags: [api, reference]
---

# Which API Should I Use?

Choose the surface by the work you need to do. All contracts remain pre-1.0;
pin the installed distribution for reproducible calculations.

| Task | Public entry point | Start here |
|---|---|---|
| Supported IS 456 element design/checks | `structural_lib.design.is456` | [Family cookbook](../cookbook/python/family-facades.md) |
| Layered rectangular column response at a prescribed neutral axis | `structural_lib.design.is456.column.layered_section_response` | [Column section guide](../cookbook/python/layered-column-section.md) |
| Physical beam reinforcement, analysis and project workflows | `structural_lib.beam` | [Beam library guide](../library/getting-started.md) |
| Physical BBS, measured quantities, declared costs and package data | `structural_lib.construction`, `structural_lib.reporting` | [Construction guide](../library/reference/wp07-construction-calculation-package.md) |
| Finite-domain candidate ranking with actual evidence | `structural_lib.beam_optimization` | [Candidate workflow](../library/reference/wp08-beam-optimization.md) |
| Offline replay of captured analysis evidence | `structural_lib.analysis_snapshot` | [Snapshot replay](../library/reference/wp10-analysis-snapshot.md) |
| An individual expert calculation | `structural_lib.codes.is456` | [Code reference](../api-reference/index.md#is-456-code-modules) |
| JSON files and exports | `python -m structural_lib` | [CLI reference](../cookbook/cli-reference.md) |
| HTTP applications | FastAPI routes in `/docs` and `/openapi.json` | [Canonical beam contract](beam-facade.md) |
| An existing script using root/service functions | Retained `structural_lib`, `structural_lib.api`, `structural_lib.services.api` functions | [Compatibility reference](api.md) |

## Element workflow: construct, calculate, inspect

Use the family module for both operations and its request group types. For
example, `column.ColumnGeometryV1` describes geometry; `column.input(...)`
combines explicit groups and `column.check(request)` evaluates supplied steel.
The [typed workflow example](../../Python/examples/canonical_workflows.py)
executes a beam schedule, column check, slab check, JSON round-trip and rejected
input. It targets the current source/wheel; newly exposed group imports and slab
builders require that build rather than an older published wheel.

```python
from structural_lib.design.is456 import column

# payload is the explicit input mapping from the column cookbook.
request = column.load(payload)
result = column.check(request)
print(result.engineering_status.value)
print(result.calculation["governing_check"])
print(result.qualified_review_required)
serializable_result = result.to_dict()
```

For new typed code, construct the named groups and pass them to `input`.
For JSON text or UTF-8 bytes, use `load_json`; for an existing Python mapping,
use `load`. JSON loaders reject duplicate fields and non-finite numbers before
validation. All routes use the same request model; none guesses geometry, materials,
load basis, reinforcement or review evidence. Slab routes use
`input_one_way`, `input_continuous_one_way` or `input_two_way` and matching
`load_*`/`design_*` names.

For example, `column.load_json(Path("column.json").read_bytes())` loads a saved
request after importing `Path` from `pathlib`. Slab JSON loaders are named
`load_one_way_json`, `load_continuous_one_way_json`, and `load_two_way_json`.

Invalid intake raises `InputContractError`; inspect `error.issues` for the
field path, code and constraint. A valid request may calculate an engineering
`FAIL` or `HOLD` and return normally. `PASS` covers the documented checks;
`qualified_review_required` remains separate. Read `limitations`, `assumptions`
and `provenance` before consuming the result.

### Transfer a result or an input issue

Serialize a typed result with `result.to_dict()`. For a mixed payload,
`structural_lib.services.serialization.to_transport_value(value)` projects typed
result envelopes and input issues to their versioned form. The envelope keeps
engineering outcome, freshness and qualified review separate. Use
`overall_status` for the current result badge and keep the engineering and
review statuses visible when displaying evidence.

```python
import json

from structural_lib.design.is456 import beam
from structural_lib.services.serialization import to_transport_value

request = beam.input(
    member_id="B1", story="L1", case_id="ULS", span_mm=None,
    b_mm=300, D_mm=500, d_mm=457, fck_nmm2=25, fy_nmm2=500,
    mu_knm=100, vu_kn=75, d_dash_mm=43, asv_mm2=100,
)
result = beam.design(request)
payload = json.loads(json.dumps(to_transport_value(result), allow_nan=False))
assert payload["identity"]["member_id"] == "B1"
assert payload["envelope"]["overall_status"] == "PASS"
assert payload["envelope"]["qualified_review_required"] is True
```

The example applies to the source build that accompanies this reference.
Accepted legacy beam unit aliases such as `IS 456` and `mm-kN-kNm-Nmm2`
represent the same `IS456` calculation identity in that build. The returned
`design_inputs` retains the supplied unit label. Keep the original version and
hash with exported evidence from earlier builds.

### Compose beam detailing and BBS

The beam facade additionally supports explicit design → detailing → BBS.
See its [reference](beam-facade.md) and the runnable typed example for matching
reinforcement geometry and effective-depth inputs.
Use `beam.design_and_detail(request)` after choosing the standard in
`request.detailing`. The optional `detailing_standard=` keyword asserts that
same choice. Optional `pt_percent` or `ast_mm2_for_shear` describes the
longitudinal steel used for concrete shear strength; it does not select bars.
Generated bars must provide that basis before a schedule can be accepted.
The [design/detailing review](../planning/library-usability-improvement.md#function-review-lib-deep-review-001)
and [supplied-bar/anchorage/serviceability review](../planning/library-usability-improvement.md#function-review-lib-deep-review-002)
show the source owners, numerical comparisons, repaired failures and remaining
review scope.

## Physical beam and project workflows

The [physical section and fit review](../planning/library-usability-improvement.md#function-review-lib-deep-review-003)
records the separate steel-area limits, cross-face gaps and rounded-link
enclosure. The [multilayer milestone](../planning/multilayer-member-workflow.md)
adds per-bar strain, material-profile and equilibrium outputs.

`structural_lib.beam` exposes the newer explicit physical-bar, analysis,
serviceability, detailing and complete-member workflow. Construction quantities
and calculation packages live in `structural_lib.construction` and
`structural_lib.reporting`; ranking lives in `structural_lib.beam_optimization`.
This group has its
own request/result vocabulary, including execution, applicability, completeness
and freshness. Follow the [beam library guide](../library/getting-started.md);
do not mix its result states with the element facade envelope by name alone.

Use `OperationResult.output_as` to connect typed records without rebuilding
nested mappings, `MemberLeafEvidence.from_result` to retain real leaf evidence,
and `bind_candidate_evaluation` to compose real member/quantity/cost results.
The runnable physical and candidate examples are linked from their guides.

For one complete supported ordinary beam, run the
[complete member example](../../Python/examples/complete_member_workflow.py)
with the current source build. Its frozen profile retains 19 required checks,
source-checked case admission and independent calculations through physical BBS
and HTML/JSON/CSV output. The [acceptance record](../planning/library-usability-improvement.md#lib-member-workflow-001-frozen-acceptance-case)
distinguishes this case from the smaller teaching profiles and from general
member design or professional approval.

Select `--case multilayer` for the second frozen case: two layers on each face,
27 required checks, 43 bars, independent section references and a per-bar
stress/force report. Both cases use span/depth screening and independently
supplied cracked SLS inputs; neither calculates long-term displacement.

## Expert calculation and compatibility

Expert functions perform individual calculations. Their parameter names,
units and sign conventions belong to that function; do not infer them from a
service wrapper. These checks do not automatically form a complete member
workflow.

Existing root and `api` imports continue to delegate to their maintained
owners. They are supported compatibility routes, not a reason to duplicate
formulas or migrate working callers unnecessarily. The machine-readable
[API classification](api-classification.json) records retained surfaces.

## HTTP boundary

`POST /api/v2/design/beam` accepts the canonical nested beam request. Use
`request.model_dump(mode="json")` when calling it from Python and consult
`/openapi.json` for the exact transport schema. Retained V1 routes may have
separate field names and response wrappers. A successful HTTP request can
contain an engineering failure; inspect the result status, not just HTTP 200.

The retained HTTP and WebSocket beam design paths also return evaluated shear
fields when applied shear is zero. Their `shear_capacity` is the calculated
section resistance in kN with the proposed vertical stirrup area and spacing.
The field is `null` when the shear check fails or the response includes combined
torsion. The worked design supplies required reinforcement and still requires
qualified review. The rectangular V1 design paths admit M15 through M40
concrete for the Table 19 shear check.
