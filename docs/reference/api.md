---
owner: Main Agent
status: active
last_updated: 2026-12-25
doc_type: reference
complexity: intermediate
tags: []
---

# IS 456 Structural Library — API Reference

The public result dataclasses `api.ComplianceCaseResult`,
`api.ComplianceReport`, and `api.DesignAndDetailResult` are pre-1.0 Beta-preview
exports. They describe software calculation evidence; none is professional
approval.

**Type:** Reference
**Audience:** Developers
**Status:** Pre-1.0 Public API — Supported Cases Only
**Importance:** Critical
**Document Version:** 0.34.0
**Created:** 2025-01-01
**Last Updated:** 2026-12-25<br>

---

**Scope:** Contract-tested calculation and checking APIs with route-specific
geometry, loading, reinforcement, and evidence boundaries. The primary combined
beam route covers rectangular flexure and shear (plus optional serviceability),
while torsion and other specialist beam cases remain separate utilities. Column
interaction workflows are limited to rectangular/square sections with symmetric
two-face reinforcement idealization. These APIs are design aids for qualified
review, not professional approval or complete IS 456 coverage.

---

## Canonical family facade namespace

New external construction journeys begin at `structural_lib.design.is456`.
The package root exposes `design` in `dir(structural_lib)` for discovery, while
maintained flat/service imports remain compatibility routes with no removal
schedule.

The [13-journey cookbook](../cookbook/python/family-facades.md) contains one
copy-paste payload per advertised route. The generated
[family facade contract reference](family-facade-contracts.md) supplies live
constructor/operation signatures, request-schema hashes, units, enums,
structured issue codes, and result/review status guidance. Full schemas and
per-field validation decisions live under `family_facade_workflows` in
`api-classification.json`.

The completed beam vertical slice has a focused generated
[facade reference](beam-facade.md),
[`beam.input()` arguments and worked examples](../cookbook/python/beam-design.md#python-api),
a supplied-reinforcement
[V2 recipe](../cookbook/python/beam-supplied-check.md), and an explicit
[flat-V1 migration](../migration/beam-supplied-check-v2.md). Prefer those pages
to hand-copied signatures elsewhere in this historical compatibility index.

These facades construct and delegate. They do not generate loads, geometry,
topology, geotechnical inputs, evidence, review acceptance, or new engineering
support.

---

## API Manifest (Public Signatures)

Machine-readable signatures live in `docs/reference/api-manifest.json`.

### W3J calculation dossier and review-evidence foundation

The root `structural_lib` exports the provider-neutral dossier functions:

```python
def build_calculation_dossier_v1(request: CalculationDossierBuildRequestV1, /) -> CalculationDossierBuildResultV1: ...
def record_review_attestation_v1(dossier: CalculationDossierV1, attestation: ReviewAttestationV1, /) -> AttestedCalculationDossierV1: ...
def attach_digital_signature_evidence_v1(dossier: AttestedCalculationDossierV1, evidence: DigitalSignatureEvidenceV1, /) -> SignedCalculationDossierV1: ...
def verify_signed_calculation_dossier_v1(dossier: SignedCalculationDossierV1, *, verification_time_utc: str) -> DossierVerificationResultV1: ...
```

Core models also export `DossierIdentityV1`, `DossierArtifactV1`,
`ProfessionalIdentityV1`, `ReviewScopeV1` and `DossierIssueV1`. The pure service
owns canonical request/scope/attested-envelope hashes and immutable ordered
review history. A build is complete or blocked without a partial dossier;
wrong scope, revision or signed-artifact identity fails closed. Public models
are strict, finite and frozen; optional identities use the existing five-state
evidence type. Revalidate JSON with the model's `model_validate_json` method.

This API does not sign, read external files, authenticate a signing provider or
establish professional eligibility. Provider-reported signature, chain,
non-revocation and credential evidence remain separate from recomputed local
hash/scope results. Even all-positive provider claims retain
`SIGNATURE_PENDING` and an UNAVAILABLE provider-trust state; real
`SIGNED_VERIFIED` requires a separately accepted external-trust adapter. Claimed
review acceptance never changes the underlying software PASS/FAIL/HOLD state
or produces professional approval. See the
[W3J contract semantics](../planning/etabs-excel-professional-surface-audit.md#w3j-provider-neutral-contract-checkpoint-2026-08-31).

```bash
.venv/bin/python scripts/generate_api_manifest.py
```

The canonical public import path is `structural_lib.services.api`.
`structural_lib.api` and selected package-root imports are compatibility paths
that delegate to the same objects. Capability boundaries are discoverable with
`api.get_supported_is456_capabilities()`, their units/status semantics with
`api.get_supported_is456_semantic_contract()`, and the canonical JSON-safe form
with `api.get_supported_is456_capability_document()`.

LIB-IS456 workflows include `api.check_isolated_footing_load_transfer` and the
slab compatibility and complete-workflow functions below. Result/capability
types include `api.LoadTransferResult`, `api.OneWaySlabDesignResult`,
`api.CompleteOneWaySlabDesignResult`,
`api.ContinuousOneWaySlabDesignResult`,
`api.TwoWaySlabPanelWorkflowResult`, and `api.IS456Capability`.
The bounded staircase route returns `api.StraightFlightStaircaseResult` from
`api.StraightFlightStaircaseInput` and retains
`api.StraightFlightStaircaseProvenance`.
The bounded braced-wall Python route returns `api.BracedWallDesignResult` from
`api.BracedWallDesignInput` and retains `api.BracedWallDesignProvenance`.
The bounded simply supported deep-beam route returns
`api.SimplySupportedDeepBeamDesignResult` from
`api.SimplySupportedDeepBeamDesignInput` through
`api.design_simply_supported_deep_beam_is456` and retains
`api.SimplySupportedDeepBeamDesignProvenance`.
The bounded regular interior flat-slab route returns
`api.RegularInteriorFlatSlabDesignResult` from
`api.RegularInteriorFlatSlabDesignInput` through
`api.design_regular_interior_flat_slab_is456` and retains
`api.RegularInteriorFlatSlabDesignProvenance`; aggregate dispositions use
`api.RegularInteriorFlatSlabDesignStatus`.

```python
from structural_lib import api

# Interior flexure compatibility route.
interior_flexure = api.design_two_way_slab_is456(...)

# Bounded two-way workflows.
two_way_builtin = api.design_two_way_slab_panel_builtin_is456(...)
two_way_external = api.design_two_way_slab_panel_is456(...)
```

For the one-way scalar services and runnable facade requests, see the
[simply supported one-way guide](../cookbook/python/slab-one-way.md) and
[continuous one-way guide](../cookbook/python/slab-continuous-one-way.md).
The scalar entry points are `api.design_one_way_slab_is456`,
`api.design_complete_one_way_slab_is456`,
`api.design_continuous_one_way_slab_is456`, and
`api.design_continuous_one_way_slab_builtin_is456`.
The continuous facade returns a calculated flexural-capacity `FAIL` and its
diagnostic. The scalar Python services raise
`ContinuousSlabCapacityExceededError` with that diagnostic in `error.result`.

The built-in continuous route resolves normalized IS 456 Tables 12/13 values
from action/load locations. The built-in two-way route derives its Table 26/27
case from the declared physical edges and corner restraint, uses exact tabulated
points or adjacent linear interpolation, and rejects extrapolation. External
coefficient carriers remain available and never claim library verification.
All complete routes return provenance, provided-bar checks, ordinary one-way
concrete-shear and strict reviewed span/depth serviceability evidence. The
serviceability carrier explicitly reports direct deflection and crack width as
held pending slab-specific service-action, duration, reinforcement/geometry,
effective-inertia and service-stress validation. If concrete shear capacity is
exceeded, the result requires increased depth or separate engineering; it never
automatically designs slab shear reinforcement.

Every slab call consumes one caller-selected factored UDL or one declared
coefficient-method action basis. Built-in coefficient lookup does not generate
project load combinations, load patterns, concentrated/opening effects, or an
envelope. Complete workflow results serialize this boundary in
`load_envelope_status`. The separate regular-interior flat-slab route described
below is the only supported flat-slab/punching case. Alternate flat slabs,
openings, concentrated loads, irregular panels, and FEM remain held.

Supported-case discovery is available through
`api.get_supported_is456_capabilities`. CLI and REST consumers use
`api.get_supported_is456_capability_document` so the public supported/held
boundary is serialized from the same registry.

The immutable `api.WorkflowCatalog` returned by
`api.get_workflow_catalog()` projects all supported component-family records,
registers composed application workflows such as Building Gravity V1, and
retains approved automation adapters as a separate list. Transport and tooling
surfaces consume `api.get_workflow_catalog_document()` or the stable
`api.serialize_workflow_catalog()` representation. The composed gravity record
is discoverable but remains explicitly ineligible for autonomous tool execution.

### Building Gravity V1 onboarding surface

[Building Gravity V1 examples and functions](../cookbook/python/building-gravity-v1.md)
· [All request fields and defaults](building-gravity-v1-fields.md)

The stable facades export the complete versioned request/result and onboarding
surface: `api.GravityWorkflowRequestV1`, `api.GravityWorkflowResultV1`,
`api.GravityWorkflowRunBundleV1`, `api.GravityWorkflowDefinitionV1`,
`api.GravityPracticalActionKindV1`, `api.GravityPracticalActionUnitsV1`,
`api.GravityPracticalActionV1`,
`api.GravityPracticalActionReconciliationV1`,
`api.RectangularGravityWorkflowBuilderInputV1`,
`api.build_rectangular_gravity_workflow_request_v1`,
`api.get_gravity_workflow_example_document_v1`,
`api.get_gravity_workflow_example_request_v1`,
`api.get_gravity_workflow_definition_v1`, `api.run_gravity_workflow_v1`, and
`api.run_gravity_workflow_with_book_v1`. Catalogue consumers can use the typed
`api.ComposedWorkflowCapability` record without treating discoverability as
tool approval.

Use `api.summarize_gravity_workflow_v1(request, result)` with the workflow
result or its calculation book. Check `failed_ids` alongside
`outstanding_member_ids` even when `overall_status` is `HOLD`. A component
can have a known failure and still need more evidence.

For a simply supported beam with full-span bottom bars, supply
`api.GravityPhysicalAnchorageV1` in `GravityBeamDesignBasisV1.physical_anchorage`.
Provide both `api.GravitySupportFaceV1` records and the individual
`api.GravityAnchorageBarV1` paths. Use `api.GravityAnchorageBendV1` for a
referenced 90-degree end detail. Omitting the physical basis keeps the
[default width screen](../specs/building-gravity-v1.md#choose-the-beam-anchorage-method).

`api.GravityPracticalActionV1` accepts only caller-assigned full-span wall/beam
line, beam point, and supported slab-area actions. Source identity/reference,
DL/LL case, exact units, destination, magnitude, station where applicable, and
assignment basis are mandatory. The workflow exposes one
`api.GravityPracticalActionReconciliationV1` per accepted action with exact
source/destination ledger identities, totals, residual, tolerance, and balance
status. It does not infer destinations, generate IS 875 loads, or add a frame
solver.

### ETABS W3 result-catalogue and beam-demand contracts

The vendor-neutral W3 contract surface accepts normalized immutable inputs; it
does not itself attach to ETABS, run analysis, select output, or mutate a model.
`api.ETABSResultCatalogueBuildRequestV1` produces either an accepted
`api.ETABSResultCatalogueV1` or a blocked
`api.ETABSResultCatalogueBuildResultV1` through
`api.build_etabs_result_catalogue_v1`. Capacity is explicit in
`api.ETABSResultCatalogueCapacityV1`; status and issues use
`api.W3BuildStatusV1` and `api.W3BuildIssueV1` with no partial value on a
blocked result.

The installed-runtime boundary is represented by
`api.ETABSCatalogueAdapterRequestV1`,
`api.ETABSCatalogueSelectionRequestV1`, and
`api.extract_etabs_result_catalogue_v1`, which return a complete
`api.ETABSCatalogueAdapterResultV1`. Every proved getter invocation is retained
as `api.ETABSGetterCallEvidenceV1`, with explicit
`api.ETABSGetterContainerKindV1` and `api.ETABSGetterOutcomeV1` values. The
adapter consumes a caller-supplied SapModel-shaped provider and never imports
COM, attaches to ETABS, selects output, runs analysis, or returns a partial
catalogue after any provider, shape, status, or semantic failure.

The Windows localhost transport adds the preflight-bound getter-only types
`api.ETABSLiveCatalogueRunRequestV1`, `api.ETABSLiveCatalogueTransportV1`,
`api.ETABSLiveCatalogueStateV1`, `api.ETABSLiveCaseStatusV1`, and
`api.ETABSLiveSelectionStateV1`, plus
`api.run_etabs_live_catalogue_v1`. The matching FastAPI operations are
`POST /api/v1/etabs-bridge/v1/result-catalogue` for one complete live catalogue
and `POST /api/v1/etabs-bridge/v1/beam-demand` for deterministic derivation from
retained baseline/catalogue evidence. The live operation proves the exact saved
copy, lock, units, case statuses, output selections, and file identity unchanged
before and after extraction; it contains no setter, force, analysis, design,
save, or Excel operation.

`structural_lib.LinearStaticInitialConditionV1` retains the installed raw blank or
`None` sentinel and normalizes only those documented forms to
`ZERO_UNSTRESSED`. A real prior-case name remains unsupported and blocks the
adapter; it is never silently treated as a zero-state case.

`structural_lib.LoadCaseDefinitionV1.raw_auto_flag` retains the exact integer
returned by installed `LoadCases.GetTypeOAPI_1`. Its `is_auto` field uses
`EvidenceValueV1[bool]`: documented raw values 0 and 1 are `PRESENT`; any other
installed integer is retained but the Boolean interpretation is `UNAVAILABLE`
with reason `ETABS_AUTO_FLAG_SEMANTICS_UNDOCUMENTED`. The adapter never applies
Python truthiness to an undocumented vendor value.

Catalogue identity is deterministic through
`api.canonical_etabs_result_catalogue_hash_basis_json_v1` and
`api.verify_etabs_result_catalogue_hash_v1`. A caller combines the accepted
catalogue with the immutable W2 baseline in
`api.BeamDemandDerivationRequestV1`; `api.derive_beam_demand_snapshot_v1`
returns `api.BeamDemandBuildResultV1` with same-row signed-action provenance.
Snapshot identity uses
`api.canonical_beam_demand_snapshot_hash_basis_json_v1` and
`api.verify_beam_demand_snapshot_hash_v1`. Lossless bounded access to retained
W2 station rows is available through `api.query_beam_action_rows_v1`, which
returns `api.BeamActionPageV1`.

These contracts do not establish independent frame-analysis parity. ETABS
remains the global-analysis authority, and engineering/professional approval
remains outside the software API.

Beam reinforcement truth is exposed separately through
`api.evaluate_supplied_beam_reinforcement_v1` and its immutable selection,
layer, supply, and result types. Required steel, a preliminary bar
recommendation, and source-referenced supplied bars are distinct fields and
must not be relabelled as one another.

The exact public types are `api.BeamReinforcementEvaluationV1`,
`api.BeamReinforcementSelectionConstraintsV1`,
`api.LongitudinalBarLayersV1`, `api.SuppliedBeamReinforcementV1`,
`api.GravityBeamDesignBasisV1`, `api.GravityBeamReinforcementBasisV1`, and
`api.GravityLongitudinalBarLayersV1`.

### ETABS W3F normalized model and joint-result snapshots

These are pure, positional-only builders over normalized immutable evidence,
not COM getters. `api.ETABSModelContextV1` binds the exact saved file/version,
lock, present/database units, runtime/getter identity and complete analysis
state; `api.ETABSOutputSelectionStateV1` retains every current case/combination
selection flag. No unit or selection setter is assumed.

| Builder | Request | Complete-or-blocked result | Accepted snapshot |
|---|---|---|---|
| `api.build_etabs_model_definition_snapshot_v1` | `api.ETABSModelDefinitionBuildRequestV1` | `api.ETABSModelDefinitionBuildResultV1` | `api.ETABSModelDefinitionSnapshotV1` |
| `api.build_etabs_displacement_snapshot_v1` | `api.ETABSDisplacementBuildRequestV1` | `api.ETABSDisplacementBuildResultV1` | `api.ETABSDisplacementSnapshotV1` |
| `api.build_etabs_reaction_snapshot_v1` | `api.ETABSReactionBuildRequestV1` | `api.ETABSReactionBuildResultV1` | `api.ETABSReactionSnapshotV1` |

The matching positional-only verifiers are
`api.verify_etabs_model_definition_snapshot_hash_v1`,
`api.verify_etabs_displacement_snapshot_hash_v1` and
`api.verify_etabs_reaction_snapshot_hash_v1`. Builders retain explicit bounded
topology, section/material properties, modifiers, supports/springs, releases,
offsets/insertion, signed frame/nodal loads and supplied diaphragm/slab context.
Joint results retain all six signed components, exact selection/step/object/
element/source-row identities and source counts; no group may be truncated.
Translations are mm, rotations rad, forces kN and moments kN.m. Missing
required/BLOCKED evidence, changed identity/state or exceeded capacity returns
no partial snapshot. Optional missing evidence holds dependent calibration;
hash verification is integrity evidence, not a professional signature.

This L1 software contract does not establish installed extraction, a solver,
model-specific calibration, ETABS parity or engineering/professional approval.

## 0. Unified CLI (v0.9.4+)

The library provides a unified command-line interface:

```bash
# Design beams from CSV/JSON input
python -m structural_lib design input.csv -o results.json

# Design with advisory insights (v0.13.0+)
python -m structural_lib design input.csv -o results.json --insights

# Generate bar bending schedule
python -m structural_lib bbs results.json -o schedule.csv

# Generate DXF drawings (requires ezdxf)
python -m structural_lib dxf results.json -o drawings.dxf

# Generate and run the maintained Building Gravity V1 request
python -m structural_lib gravity-v1 example -o gravity-request.json
python -m structural_lib gravity-v1 gravity-request.json -o gravity-result.json

# Check BBS vs DXF bar mark consistency
python -m structural_lib mark-diff --bbs schedule.csv --dxf drawings.dxf

# Render DXF to PNG/PDF (optional)
.venv/bin/python scripts/dxf_render.py drawings.dxf -o drawings.png

# Run complete job from spec file
python -m structural_lib job job.json -o ./output

# Validate inputs/results
python -m structural_lib validate job.json

# Critical set from job outputs (sorted utilization)
python -m structural_lib critical ./output --top 10 --format=csv -o critical.csv

# Report from job outputs (JSON/HTML)
python -m structural_lib report ./output --format=html -o report.html

# Report from design results JSON (batch packaging)
python -m structural_lib report design_results.json --format=html -o report/ --batch-threshold 80

# Get help
python -m structural_lib --help
python -m structural_lib design --help
```

Notes:
- `critical` and `report` accept the job output folder created by `python -m structural_lib job`.
- `report` can also consume a `design_results.json` file for batch packaging (`--batch-threshold`).

---

## 1. Conventions
- **Units:**
  - Moments (`Mu`, `Mu_Lim`): **kN·m**
  - Shear Forces (`Vu`, `Vus`): **kN**
  - Dimensions (`b`, `d`, `D`): **mm**
  - Areas (`Ast`, `Asv`): **mm²**
  - Stresses (`fck`, `fy`, `Tv`, `Tc`): **N/mm²** (MPa)
  - Percentages (`pt`): **%** (e.g., 1.2 for 1.2%)
  - Boundary conversions (public -> internal):
    - kN -> N (×1,000)
    - kN·m -> N·mm (×1,000,000)
- **Sign Conventions:**
  - Inputs are generally treated as absolute values for design checks.
  - UI/Application layer is responsible for handling signs before calling these libraries.
- **Return Values:**
  - VBA (planned): User Defined Types (UDTs) for complex results, or simple types (`Double`) for helpers.
  - Python: `dataclasses` or simple types (`float`).
  - Excel UDFs: wrapper functions (VBA) to expose selected helpers (TBD).


### 1.1 Shared numeric and input boundaries

| Operation | Arguments and defaults | Result |
|---|---|---|
| `core.numerics.safe_divide` | `numerator`, `denominator`, `default=0.0` | Quotient, or the caller's default when the denominator's magnitude is below `1e-12`. |
| `core.numerics.approx_equal` | `a`, `b`, `rel_tol=1e-9`, `abs_tol=0.0` | Boolean using Python's `math.isclose` comparison. |
| `core.numerics.clamp` | `value`, `min_val`, `max_val` | Value limited to the inclusive interval. Reversed bounds raise `ValueError`. |
| `core.validation.validate_finite_real` | `value`, `field_name` | List of errors with code `E_INPUT_017` for nonreal, nonfinite or nonrepresentable values. Booleans and numeric strings are rejected. |
| `core.validation.validate_finite_reals` | Named values as keyword arguments | List of errors in input order, attributed to the named fields. |
| `core.validation.require_finite_real` | `value`, `field_name` | Float, or `ValueError` naming the rejected field. |
| `core.validation.require_positive_real` | `value`, `field_name` | Finite float strictly greater than zero, or `ValueError`. |
| `core.validation.require_nonnegative_real` | `value`, `field_name` | Finite float greater than or equal to zero, or `ValueError`. |
| `core.validation.require_nonblank_string` | `value`, `field_name` | Stripped nonempty string, or `ValueError`. |
| `core.validation.require_strict_bool` | `value`, `field_name` | Boolean. Integers and other truthy values raise `ValueError`. |
| `core.validation.validate_units` | `units` | `"IS456"` for an accepted unit string. Missing or unsupported units raise `UnitsValidationError`. |

```python
from structural_lib.core.numerics import approx_equal, clamp, safe_divide
from structural_lib.core.validation import (
    require_finite_real,
    validate_finite_reals,
    validate_units,
)

assert approx_equal(safe_divide(6, 4), 1.5)
assert safe_divide(6, 0, default=-1) == -1
assert clamp(120, 0, 100) == 100
assert validate_units("mm-kN-kNm-Nmm2") == "IS456"
assert require_finite_real(150, "moment") == 150.0
issues = validate_finite_reals(shear=80, moment=10**400, span=True)
assert [issue.field for issue in issues] == ["moment", "span"]
assert all(issue.code == "E_INPUT_017" for issue in issues)
```

---

## 1A-pre. Diagnostics & Code Quality

### `show_versions(as_dict=False) → VersionInfo | None`

Print library + dependency versions (inspired by sklearn's `show_versions`). Returns `api.VersionInfo` if `as_dict=True`.

```python
api.show_versions()          # prints to stdout
info = api.show_versions(as_dict=True)  # returns VersionInfo
```


### Runtime version identity

`core.version.get_runtime_version_identity(package_origin=None)` returns the
identity of the imported library. Pass a string or path to inspect an
explicit package origin. `core.version.get_runtime_version(package_origin=None)`
returns the package version string. The active import's identity is cached
for the process lifetime.

`RuntimeVersionIdentityV1` records `execution_mode`, `package_version`,
`package_origin`, `source_version`, `distribution_version`,
`metadata_matches_runtime`, and `schema_version="runtime-version-identity/v1"`.
Call `to_dict()` for serialization. A source checkout reads its adjacent
project version. An installed distribution reads its own distribution metadata.

```python
import structural_lib
from structural_lib.core.version import get_runtime_version, get_runtime_version_identity

identity = get_runtime_version_identity()
assert identity.package_version == get_runtime_version() == structural_lib.__version__
assert identity.to_dict()["package_origin"] == identity.package_origin
```

### `api.VersionInfo`

Frozen dataclass: `library_version`, `python_version`, `os_info`, `key_dependencies`.

### `check_code(code_id: str) → CheckCodeReport`

Validates a design code implementation — checks importability, clause decorators, frozen results, param naming. Returns `api.CheckCodeReport`.

```python
report = api.check_code("is456")
assert report.all_importable
```

### `api.CheckCodeReport`

Frozen dataclass: `code_id`, `all_importable`, `all_decorated`, `all_frozen`, `all_results_valid`, `all_params_named`, `no_boundary_violations`, `issues`.

---

## 1A. Public Entry Points (Python) (`api.py`)

These entrypoints are intended to remain stable even as internal modules evolve.

### `api.EffectiveDepthBasisV1`

Frozen input record for deriving effective depth from clear cover, stirrup
diameter, and tension-bar diameter. It is the complete alternative to supplying
an explicit `d_mm`.

### `api.EffectiveDepthResolutionV1`

Frozen output record that states whether effective depth was explicit or
derived, the overall and effective depths used, and the derivation basis when
applicable.

### 1A.1 Single-Case Design/Check (`design_beam_is456`)

**Notes:**
- Strength checks are always run.
- Serviceability checks run only when their params are provided.
- `units` is **mandatory** to enforce explicit units at the API boundary.
- The `d_mm` keyword remains required for compatibility. Supply exactly one of
  a numeric `d_mm` or `d_mm=None` with a complete `effective_depth_basis`; the
  public `EffectiveDepthBasisV1` provides the derived form, and the returned
  `EffectiveDepthResolutionV1` transport record states what the calculation
  consumed.

```python
def design_beam_is456(
    *,
    units: str,
    case_id: str = "CASE-1",
    mu_knm: float,
    vu_kn: float,
    b_mm: float,
    D_mm: float,
    d_mm: float | None,
    fck_nmm2: float,
    fy_nmm2: float,
    fy_transverse_nmm2: float | None = None,
    torsion_corner_bar_centres_mm: tuple[float, float] | None = None,
    d_dash_mm: float | None = None,
    asv_mm2: float | None = None,
    stirrup_legs: int | None = None,
    pt_percent: float | None = None,
    ast_mm2_for_shear: float | None = None,
    deflection_params: DeflectionParams | None = None,
    crack_width_params: CrackWidthParams | None = None,
    tu_knm: float = 0.0,
    cover_mm: float | None = None,
    stirrup_dia_mm: float | None = None,
    effective_depth_basis: (
        EffectiveDepthBasisV1 | CentroidCoverDepthBasisV1 | None
    ) = None,
) -> ComplianceCaseResult
```

Required inputs are `units`, the section dimensions `b_mm`, `D_mm` and
`d_mm`, factored actions `mu_knm` and `vu_kn`, and grades `fck_nmm2` and
`fy_nmm2`. Use IS 456 units of mm, N/mm², kN and kN·m. The optional inputs
in the retained signature have the following meanings.

| Input | Meaning and default |
|---|---|
| `case_id` | Identifier of the supplied action case. Defaults to `"CASE-1"`. |
| `effective_depth_basis` | Defaults to `None` with an explicit depth. With `d_mm=None`, use a cover and bar-size basis or a centroid-cover basis. |
| `fy_transverse_nmm2` | Stirrup grade in N/mm². The default `None` uses the longitudinal grade. |
| `d_dash_mm` | Depth in mm to the compression steel centroid. With no torsion, the default uses 50 mm for explicit depth, or `D_mm - d_mm` after resolving a supplied depth basis. Torsion requires an explicit value. |
| `asv_mm2` | Defaults to `None`. If a physical link is specified its active area governs and any supplied area must agree. The historical 100 mm² label for two Ø8 legs resolves to 32π mm². An area-only call without link geometry retains the historical default of 100 mm². |
| `stirrup_legs` | Number of active vertical legs, 2 to 6. Defaults to two with a diameter. Positive torsion requires two legs in a closed hoop. |
| `pt_percent`, `ast_mm2_for_shear` | Percentage or area in mm² of continuing longitudinal tension steel. Both default to `None`, which uses the flexure-required tension steel. When both are supplied, they must agree. |
| `deflection_params`, `crack_width_params` | Legacy dictionaries for the corresponding serviceability checks. Each defaults to `None`. |
| `tu_knm` | Factored torsion in kN·m. Defaults to zero. |
| `cover_mm`, `stirrup_dia_mm` | Clear cover and link diameter in mm. Both default to `None`. A cover and bar depth basis supplies the same diameter used for shear. When only legs or torsion specify a link, the diameter defaults to 8 mm. Positive torsion requires clear cover. |
| `torsion_corner_bar_centres_mm` | Optional horizontal and vertical distances in mm between corner bar centres for torsion. See the [torsion guide](../cookbook/python/torsion-design.md). |

`ComplianceCaseResult.result_envelope` is the canonical PASS/FAIL/HOLD carrier;
`is_ok` remains a compatibility boolean.

The source revision after 0.33.0 checks one physical link on the ordinary
rectangular route. Read `result.shear.stirrups` for the exact component rates,
geometry limits, area, grade, selected pitch and shear capacity. Compare capacity
to Ve when torsion is active. A zero pitch with no capacity means no available
selection. An absent check supplies no resistance. Always read the overall result
because a feasible link alone cannot qualify the member. See the
[worked controls](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md#se8a--one-stirrup-selection-for-shear-and-torsion).

For ordinary beam shear, `pt_percent` must be within the supported range of
0.15–3.0%. When the beam calculation derives this percentage from
`ast_mm2_for_shear` or from the flexure-required steel, an out-of-range result
reports the derived value and its source in `E_SHEAR_006`. The shear check
fails and its transported utilization is `null`.

The S0/S1 development candidate preserves native floating-point utilization
fields, including the positive-infinity sentinel used to rank failed cases.
For JSON, use the result's `to_dict()` through canonical consumers or
`services.serialization.to_transport_value()`. A check that could not evaluate
its utilization is represented by `null` and an optional
`unavailable_utilizations` record keyed by the exact field path, for example:

```json
{
  "governing_utilization": null,
  "utilizations": {"flexure": 9.556747467663845, "shear": null},
  "unavailable_utilizations": {
    "utilizations.shear": {
      "code": "UTILIZATION_NOT_EVALUATED",
      "reason": "shear (pt must be within Table 19 range (0.15-3.0 percent))"
    },
    "governing_utilization": {
      "code": "UTILIZATION_NOT_EVALUATED",
      "reason": "At least one governing check has no evaluated utilization."
    }
  }
}
```

This is an admitted engineering FAIL, not a zero ratio, engineering PASS or
input rejection. Existing finite ratios and failed-check identities are
retained; unexpected NaN/infinity outside the declared unavailable fields
still raises a calculation/transport error. Compliance reports apply the same
rule to their governing and per-check summary ratios. These changes are
included in the published 0.26.0 package.

Saved job and pipeline reports preserve these null values and their reasons.
HTML and critical-set CSV display `Unavailable` with the reason; they do not
substitute a percentage. Critical sets list unevaluated cases first for review,
then retain descending order for finite ratios. Finite report formats and CSV
columns remain compatible.

### 1A.1A Bounded Sagging T-Beam (`design_flanged_beam_is456`)

This dedicated route computes effective flange width from the declared span
and physical flange geometry, then composes maintained flanged flexure,
web-width shear, and optional explicit serviceability checks. It accepts
already-factored supplied actions; it does not generate a load envelope.

```python
def design_flanged_beam_is456(
    *,
    units: str,
    case_id: str = "CASE-1",
    beam_type: str,                  # "T"
    moment_region: str,              # "sagging"
    load_case_basis: str,            # single_factored_case or supplied_governing_envelope
    mu_knm: float,
    vu_kn: float,
    bw_mm: float,
    D_mm: float,
    d_mm: float,
    span_mm: float,
    flange_thickness_mm: float,
    flange_overhang_left_mm: float,
    flange_overhang_right_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    d_dash_mm: float = 50.0,
    asv_mm2: float = 100.0,
    pt_percent: float | None = None,
    ast_mm2_for_shear: float | None = None,
    deflection_params: dict | None = None,
    crack_width_params: dict | None = None,
    tu_knm: float = 0.0,
    torsion_redistribution_basis: str | None = None,
) -> FlangedBeamDesignResult
```

`api.FlangedBeamDesignResult` serializes the composed `design`, physical and
effective section geometry, explicit units, source/clause identifiers,
assumptions, held boundaries, and the combined `is_ok` outcome.

The supported section is a monolithic T-beam in sagging bending with positive
flange overhangs on both sides. L-beams, hogging/flange-in-tension, flanged
torsion and redistribution, load-envelope generation, composed flanged
detailing, hollow/box, deep, prestressed, and axially loaded beams fail closed
or remain explicit holds. Qualified structural-engineering review is still
required before stable or engineering use.

### 1A.2 Multi-Case Compliance (`check_beam_is456`)

```python
def check_beam_is456(
    *,
    units: str,
    cases: Sequence[dict],
    b_mm: float,
    D_mm: float,
    d_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    d_dash_mm: float = 50.0,
    asv_mm2: float = 100.0,
    pt_percent: float | None = None,
    deflection_defaults: dict | None = None,
    crack_width_defaults: dict | None = None,
) -> ComplianceReport
```

Batch cases accept omitted or zero `tu_knm`. A nonzero torsion action
raises a diagnostic naming the case. Use the single-case beam design route
with the required torsion geometry to check that action.

### 1A.3 Detailing Output (`detail_beam_is456`)

```python
def detail_beam_is456(
    *,
    units: str,
    beam_id: str,
    story: str,
    b_mm: float,
    D_mm: float,
    span_mm: float,
    cover_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    ast_start_mm2: float,
    ast_mid_mm2: float,
    ast_end_mm2: float,
    asc_start_mm2: float = 0.0,
    asc_mid_mm2: float = 0.0,
    asc_end_mm2: float = 0.0,
    stirrup_dia_mm: float = 8.0,
    stirrup_spacing_start_mm: float = 150.0,
    stirrup_spacing_mid_mm: float = 200.0,
    stirrup_spacing_end_mm: float = 150.0,
    is_seismic: bool = False,
    preferred_tension_bar_dia_mm: float | None = None,
    preferred_compression_bar_dia_mm: float | None = None,
    nominal_top_steel_ratio: float = 0.25,
    stirrup_legs: int | None = None,
    torsion_primary_required_mm2: float | None = None,
    torsion_opposite_required_mm2: float = 0.0,
    torsion_max_stirrup_spacing_mm: float | None = None,
    side_face_bar_dia_mm: float | None = None,
    primary_tension_face: Literal["TOP", "BOTTOM"] = "BOTTOM",
) -> BeamDetailingResult
```

| Arguments | Meaning |
| --- | --- |
| `units`, `beam_id`, `story` | Required IS 456 unit label and member identity. The examples use `"IS456"`. |
| `b_mm`, `D_mm`, `span_mm`, `cover_mm` | Required section width, depth, span and clear cover in mm. |
| `fck_nmm2`, `fy_nmm2` | Required concrete strength and longitudinal steel yield strength in N/mm². |
| `ast_start_mm2`, `ast_mid_mm2`, `ast_end_mm2` | Required tension steel areas at the three sections in mm². |
| `asc_start_mm2`, `asc_mid_mm2`, `asc_end_mm2`, `nominal_top_steel_ratio` | Opposite-face steel areas in mm². At a section with zero Asc, the selector uses the drafting ratio times Ast. |
| `stirrup_dia_mm`, `stirrup_spacing_start_mm`, `stirrup_spacing_mid_mm`, `stirrup_spacing_end_mm`, `stirrup_legs` | Link diameter and section spacings in mm. Omit the leg count or pass `None` to use the width-based selection. |
| `preferred_tension_bar_dia_mm`, `preferred_compression_bar_dia_mm` | Preferred standard diameters on the selected and opposite faces. `None` lets the ordinary selector choose. |
| `is_seismic` | Selects IS 13920 beam detailing on the actual rows and links. Use the clear span between joint faces. |
| `primary_tension_face` | Physical face carrying the Ast demand. |
| `torsion_primary_required_mm2`, `torsion_opposite_required_mm2`, `torsion_max_stirrup_spacing_mm`, `side_face_bar_dia_mm` | Primary and opposite torsion areas in mm², link spacing limit in mm, and optional side-bar diameter in mm. A supplied primary area activates the torsion route. This route requires the explicit corner diameters and link limit, and a side-bar diameter when the depth exceeds 450 mm. |

The returned `BeamDetailingResult` includes bar and link selections,
`is_valid`, and the separate tension, compression and lap lengths. See the
[worked development-length and schedule example](../cookbook/python/ordinary-beam-member.md#read-development-lengths-and-schedule-allowances).

#### Seismic beam detailing and schedule scope

For the typed beam workflow, select `DetailingStandard.IS13920` in
`BeamDetailingOptionsV1`. The selected standard stays attached to the physical
layout. A preliminary strength pass alone cannot authorize the bar schedule.
Recheck both faces, the link-only resistance for the supplied action, the end
and middle pitches and the actual link positions. A standalone draft has no
strength acceptance. Changed rows or stations require a fresh check.

For example, a 300 × 550 mm M25/Fe500 section needs 396 mm² per face under
the IS 13920 minimum. Two Ø16 bars supply 402.12 mm². With 40 mm cover,
Ø8 links, three Ø20 bottom bars and two Ø16 top bars, the two effective
depths are 492 and 494 mm. The supported continuous-row model uses the
tighter pitch limit (96 mm at the ends) over the longer end zone (988 mm).
At 5,000 mm clear span, 96 mm end and 125 mm middle pitches give 46 links
including the two zone boundaries once each. Changing an end pitch to
97 mm fails. The two legs of a single closed hoop have 135° hooks.

The estimate covers a continuous row on each face and one closed hoop per
station. Multiple layers or additional link paths need explicit placement.
Seismic capacity design, seismic load selection, extra yielding regions,
anchorage in the adjacent columns, laps and fabrication require separate
evidence. Reports on ordinary IS 456 designs show the gross-area comparison
as an advisory. A joint check needs its own applicability and actions.

### 1A.4 Combined Design + Detailing (`design_and_detail_beam_is456`)

Convenience function that combines `design_beam_is456()` and `detail_beam_is456()` into a single call. Ideal for Streamlit dashboards and quick prototyping.

```python
def design_and_detail_beam_is456(
    *,
    units: str,
    beam_id: str,
    story: str,
    span_mm: float,
    mu_knm: float,
    vu_kn: float,
    b_mm: float,
    D_mm: float,
    d_mm: float | None = None,  # None uses a preliminary depth
    cover_mm: float = 40.0,
    fck_nmm2: float = 25.0,
    fy_nmm2: float = 500.0,
    d_dash_mm: float = 50.0,
    asv_mm2: float | None = None,
    stirrup_dia_mm: float = 8.0,
    stirrup_spacing_support_mm: float = 150.0,
    stirrup_spacing_mid_mm: float = 200.0,
    is_seismic: bool = False,
) -> DesignAndDetailResult
```

**Returns:** `DesignAndDetailResult` with:
- `design`: ComplianceCaseResult (flexure, shear, serviceability)
- `detailing`: BeamDetailingResult (bars, stirrups, development lengths)
- `geometry`: Dict of geometric properties
- `materials`: Dict of material properties
- `is_ok`: True if design is safe and detailing is valid
- `summary()`: Human-readable summary
- `to_dict()`: Serialize to dictionary
- `to_json()`: Serialize to JSON string

**Example:**
```python
from structural_lib import api

result = api.design_and_detail_beam_is456(
    units="IS456",
    beam_id="B1",
    story="GF",
    span_mm=5000,
    mu_knm=150,
    vu_kn=80,
    b_mm=300,
    D_mm=500,
    d_mm=444,
)
print(result.summary())  # 'B1@GF: 300×500mm, Ast=901mm², OK'
print(round(result.design.flexure.Ast_required, 2))  # 900.57 on current source
```

The current source sizes this ideal layer at 900.57 mm². Version 0.34.0
gave 900.12 mm². Both use the same selected bars in this example.

For these bars, `d_mm = 500 - 40 - 8 - 16/2 = 444`, measured to the
tension-bar centroid. Omitting `d_mm` uses `D_mm - cover_mm` as the
preliminary strength depth. The strength depth must match the generated
centroid, or the combined call raises `DETAILING_EFFECTIVE_DEPTH_MISMATCH`.

Compatibility identity note: `design_and_detail_beam_is456()` uses `beam_id`,
while `design_beam_is456()` uses `case_id`.

### 1A.4A Supplied Reinforcement Evaluation

`evaluate_supplied_beam_reinforcement_v1()` consumes the exact required
`Ast`/`Asc` from a design result, explicit bar-selection constraints, and an
optional source-referenced layer-by-layer arrangement. It reuses the maintained
bar optimizer, clear-spacing rule, effective-depth geometry, and conservative
simple-support anchorage check.

The result keeps three claims separate:

- `ast_required_mm2` and `asc_required_mm2` are calculated demand;
- `recommended_tension` is explicitly preliminary and is never supplied
  detailing; and
- `supplied_tension` and `supplied_compression_or_hanger` are evaluated only
  when the caller provides exact layers and a source reference.

Missing supplied bars return `HOLD` while retaining the calculated demand and,
when feasible, a recommendation. Inadequate area, clear spacing, effective
depth, group separation, or anchorage returns `FAIL`. `PASS` is bounded to the
documented rectangular, non-bundled, one-diameter-per-group case and still
requires qualified review. Curtailment, laps, joint congestion, construction
sequence, and seismic capacity design remain outside this result.

`check_min_spacing()` accepts centre-to-centre spacing because it normally
receives `calculate_bar_spacing()` output. It subtracts the bar diameter and
checks the resulting clear distance. Neither function rounds the engineering
spacing before the compliance decision.


#### Direct supplied-reinforcement inputs

All arguments to `evaluate_supplied_beam_reinforcement_v1` are keyword-only.
The arguments below that accept `None` must still be supplied explicitly.

| Arguments | Meaning |
|---|---|
| `ast_required_mm2`, `asc_required_mm2` | Design tension and compression demand in mm². Use zero when the design requires no compression steel. |
| `b_mm`, `D_mm`, `d_design_mm`, `d_dash_design_mm` | Section width, overall depth, design effective depth and design compression centroid depth, in mm. Compression depth accepts `None`. |
| `cover_mm`, `stirrup_dia_mm` | Clear cover and stirrup diameter in mm. |
| `fck_nmm2`, `fy_nmm2`, `vu_kn` | Concrete and steel strengths in N/mm² and factored shear magnitude in kN. |
| `support_width_start_mm`, `support_width_end_mm`, `support_width_source_reference` | Supports widths in mm with a source reference. Use `None` for unknown values. |
| `selection` | Explicit `BeamReinforcementSelectionConstraintsV1` used for the preliminary recommendation and spacing/depth checks. |
| `supplied` | An exact `SuppliedBeamReinforcementV1` arrangement or `None` when it has yet to be supplied. |

`LongitudinalBarLayersV1(diameter_mm, bars_per_layer,
vertical_center_spacings_mm=())` uses one diameter per face group. The
bar-count and spacing inputs are tuples. Supply one centre spacing in
mm for every gap between layers. The record provides `count`,
`layers` and `area_provided_mm2`.

`BeamReinforcementSelectionConstraintsV1` requires
`permitted_diameters_mm` (strictly increasing), `maximum_layers`,
`maximum_bars_per_layer`, `nominal_max_aggregate_size_mm`,
`effective_depth_tolerance_mm`, `objective` and `source_reference`.
Choose `"min_area"`, `"min_bar_count"` or `"max_spacing"`.

`SuppliedBeamReinforcementV1` requires `tension`,
`compression_or_hanger`, `bar_type` (`"deformed"` or `"plain"`),
`has_standard_bend_at_start`, `has_standard_bend_at_end` and
`source_reference`. The returned `BeamReinforcementEvaluationV1`
exposes the checked arrangement, preliminary recommendation, issues,
clause references and provenance. Its `to_dict()` form retains the
qualified-review requirement.

```python
from structural_lib import (
    BeamReinforcementSelectionConstraintsV1,
    LongitudinalBarLayersV1,
    SuppliedBeamReinforcementV1,
    evaluate_supplied_beam_reinforcement_v1,
)

selection = BeamReinforcementSelectionConstraintsV1(
    permitted_diameters_mm=(12.0, 16.0, 20.0), maximum_layers=2,
    maximum_bars_per_layer=8, nominal_max_aggregate_size_mm=20,
    effective_depth_tolerance_mm=5, objective="min_area",
    source_reference="Example selection basis",
)
provided = SuppliedBeamReinforcementV1(
    tension=LongitudinalBarLayersV1(diameter_mm=16, bars_per_layer=(4,)),
    compression_or_hanger=LongitudinalBarLayersV1(diameter_mm=12, bars_per_layer=(2,)),
    bar_type="deformed", has_standard_bend_at_start=True,
    has_standard_bend_at_end=True, source_reference="Example bar schedule",
)
inputs = {
    "ast_required_mm2": 700, "asc_required_mm2": 0,
    "b_mm": 300, "D_mm": 500, "d_design_mm": 459, "d_dash_design_mm": None,
    "cover_mm": 25, "stirrup_dia_mm": 8, "fck_nmm2": 25, "fy_nmm2": 415, "vu_kn": 60,
    "support_width_start_mm": 1600, "support_width_end_mm": 1600,
    "support_width_source_reference": "Example support dimensions", "selection": selection,
}
result = evaluate_supplied_beam_reinforcement_v1(**inputs, supplied=provided)
assert result.status == "PASS" and result.to_dict()["qualified_review_required"]
assert evaluate_supplied_beam_reinforcement_v1(**inputs, supplied=None).status == "HOLD"
```

For candidate budgets and fixed-demand comparisons, see the
[project candidate search reference](../library/reference/wp08-beam-optimization.md#project-candidate-search-projections).

### 1A.4.1 Structured Input Classes (v0.17.0+)

Professional input dataclasses for type-safe, validated beam design inputs.

**Available classes:** `api.BeamInput`, `api.BeamGeometryInput`, `api.MaterialsInput`,
`api.LoadsInput`, `api.LoadCaseInput`, `api.DetailingConfigInput`

#### BeamGeometryInput (`api.BeamGeometryInput`)

Beam geometry parameters with validation.

```python
@dataclass(frozen=True)
class BeamGeometryInput:
    b_mm: float       # Beam width (mm)
    D_mm: float       # Overall depth (mm)
    span_mm: float    # Clear span (mm)
    d_mm: float | None = None  # Effective depth (auto-calculated if None)
    cover_mm: float = 40.0     # Clear cover (mm)
    stirrup_dia_mm: float = 8.0
    bar_dia_mm: float = 20.0

    # Properties
    effective_depth: float  # d_mm or D_mm - cover_mm - stirrup_dia_mm - bar_dia_mm / 2
    span_depth_ratio: float  # L/d ratio

    # Factory methods
    @classmethod
    def from_dict(cls, data: dict) -> BeamGeometryInput
```

#### MaterialsInput (`api.MaterialsInput`)

Material properties with common grade factory methods.

```python
@dataclass(frozen=True)
class MaterialsInput:
    fck_nmm2: float   # Concrete strength (N/mm²)
    fy_nmm2: float    # Steel yield strength (N/mm²)
    es_nmm2: float = 200000.0  # Steel modulus

    # Properties
    concrete_grade: str  # "M25"
    steel_grade: str     # "Fe 500"

    # Factory methods
    @classmethod
    def m25_fe500(cls) -> MaterialsInput  # Most common
    @classmethod
    def m30_fe500(cls) -> MaterialsInput
    @classmethod
    def m20_fe415(cls) -> MaterialsInput  # Legacy
    @classmethod
    def m35_fe500(cls) -> MaterialsInput
```

#### LoadsInput / LoadCaseInput (`api.LoadsInput`, `api.LoadCaseInput`)

Load specifications for single and multi-case design.

```python
@dataclass(frozen=True)
class LoadsInput:
    mu_knm: float      # Factored moment (kN·m)
    vu_kn: float       # Factored shear (kN)
    case_id: str = "CASE-1"

@dataclass(frozen=True)
class LoadCaseInput:
    case_id: str       # Load case identifier
    mu_knm: float      # Factored moment (kN·m)
    vu_kn: float       # Factored shear (kN)
    description: str = ""
```

#### DetailingConfigInput (`api.DetailingConfigInput`)

Detailing configuration with seismic presets.

```python
@dataclass(frozen=True)
class DetailingConfigInput:
    stirrup_dia_mm: float = 8.0
    stirrup_spacing_start_mm: float = 150.0
    stirrup_spacing_mid_mm: float = 200.0
    stirrup_spacing_end_mm: float | None = None  # Uses start spacing when omitted
    is_seismic: bool = False
    preferred_bar_dias: tuple[float, ...] = (12.0, 16.0, 20.0, 25.0)
    max_bar_layers: int = 2
    d_dash_mm: float = 50.0
    asv_mm2: float = 100.0

    # Factory methods
    @classmethod
    def seismic(cls, zone: int = 3) -> DetailingConfigInput
    @classmethod
    def gravity_only(cls) -> DetailingConfigInput
```

#### BeamInput (`api.BeamInput`)

Complete beam input container.

```python
@dataclass
class BeamInput:
    beam_id: str
    story: str
    geometry: BeamGeometryInput
    materials: MaterialsInput
    loads: LoadsInput | None = None
    load_cases: list[LoadCaseInput] = field(default_factory=list)
    detailing_config: DetailingConfigInput = field(default_factory=DetailingConfigInput)
    units: str = "IS456"

    # Properties
    has_multiple_cases: bool
    governing_moment: float
    governing_shear: float

    # Serialization
    def to_dict(self) -> dict
    def to_json(self, indent: int = 2) -> str
    def to_json_file(self, path: str | Path) -> Path

    @classmethod
    def from_dict(cls, data: dict) -> BeamInput
    @classmethod
    def from_json(cls, json_string: str) -> BeamInput
    @classmethod
    def from_json_file(cls, path: str | Path) -> BeamInput
```

#### Core section properties

`RectangularSection(b, D, d=None, cover=40.0)` defaults effective depth to
overall depth less clear cover, an 8 mm link, and half a 20 mm bar diameter.
`TSection(bf, Df, bw, D, d=None)` and `LSection(bf, Df, bw, D, d=None)`
default to `D - 50` mm. Here `bf` is total flange width, `Df` is flange
depth, and `bw` is web width. Supply dimensions in mm. Each section exposes
gross area, centroid from the bottom, second moment of area about the
horizontal centroidal axis, and the bottom and top section moduli. A flanged
section requires `bf >= bw`, `0 < Df <= D`, and `0 < d < D`.

```python
from structural_lib.core import RectangularSection, TSection
from structural_lib.core.geometry import effective_flange_width

rect = RectangularSection(b=300, D=500)
assert rect.area == 150_000
assert rect.d == 442
flanged = TSection(bf=1000, Df=120, bw=300, D=600, d=545)
assert flanged.area == 264_000
assert abs(flanged.centroid_y - 376.36363636) < 1e-8
assert effective_flange_width(6000, 300, 1500, beam_type="L") == 800
```

The legacy `effective_flange_width(span, bw, actual_flange, beam_type="T")`
uses positive lengths in mm and limits the width to the lesser of
`actual_flange` and `bw + span/6` for T or `bw + span/12` for L. Use the
[flanged beam workflow](../cookbook/python/t-beam-member.md) for an
engineering flange-width check that includes the selected structural basis.

### 1A.4.2 Design from Structured Input (`design_from_input`)

Design using `BeamInput` dataclass instead of individual parameters.

Supply either `loads` or a nonempty `load_cases` list with distinct case IDs.
Geometry uses mm, strengths use N/mm², and actions use kN·m and kN. Flat data
can use `mu_knm` and `vu_kn`, `Mu` and `Vu`, or `mu` and `vu`. An explicit
zero survives parsing. The detailed result carries the selected case ID and
its concurrent action pair. The `governing_moment` and `governing_shear`
properties are separate maxima for display. When requesting detailing, use a
bar and link basis that matches the resulting reinforcement centroid. If
detailing is held for a depth mismatch, use `include_detailing=False` to
inspect the strength check while reconciling the two depth bases.

With `load_cases`, the largest bending case seeds one proposed cage. Verify
`result.is_ok`, `result.detailing.design_accepted` and the evidence in
`result.detailing.case_checks`. Each concurrent pair must work at the start,
middle and end zones. Use the complete accepted result for `compute_bbs`.
The selected calculation alone cannot authorize a multi-case schedule.
The structured input covers nonnegative M and V only. For explicit
service checks use the compliance or typed beam interface.

```python
def design_from_input(
    beam: BeamInput,
    *,
    include_detailing: bool = True,
) -> DesignAndDetailResult | ComplianceReport
```

**Example (simple):**
```python
from structural_lib.api import (
    BeamInput, BeamGeometryInput, MaterialsInput, LoadsInput,
    design_from_input
)

beam = BeamInput(
    beam_id="B1",
    story="GF",
    geometry=BeamGeometryInput(b_mm=300, D_mm=500, span_mm=5000, bar_dia_mm=16),
    materials=MaterialsInput.m25_fe500(),
    loads=LoadsInput(mu_knm=150, vu_kn=80),
)
result = design_from_input(beam)
print(result.summary())
```

**Example (from JSON file):**
```python
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from structural_lib.api import BeamInput

payload = {
    "beam_id": "B1", "story": "GF", "b": 300, "D": 500, "span": 5000,
    "fck": 25, "fy": 500, "mu": 0, "vu": 70,
}
with TemporaryDirectory() as directory:
    path = Path(directory) / "B1.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    beam = BeamInput.from_json_file(path)
    assert beam.loads.mu_knm == 0
    assert beam.loads.vu_kn == 70
```

**Example (select and detail one governing case):**
```python
from structural_lib.api import (
    BeamGeometryInput, BeamInput, LoadCaseInput, MaterialsInput, design_from_input,
)

beam = BeamInput(
    beam_id="B2",
    story="1F",
    geometry=BeamGeometryInput(b_mm=300, D_mm=600, span_mm=6000, bar_dia_mm=16),
    materials=MaterialsInput.m25_fe500(),
    load_cases=[
        LoadCaseInput("ULS-1", mu_knm=110, vu_kn=70),
        LoadCaseInput("ULS-2", mu_knm=150, vu_kn=95),
    ],
)
report = design_from_input(beam, include_detailing=False)
detailed = design_from_input(beam)
assert report.governing_case_id == detailed.design.case_id == "ULS-2"
assert (detailed.design.Mu_knm, detailed.design.Vu_kn) == (150, 95)
```

### 1A.4.3 Verification & Audit Trail (v0.17.0+)

Provides SHA-256 based verification and immutable audit logging for engineering calculations.

**Available classes:** `api.AuditTrail`, `api.AuditLogEntry`, `api.CalculationHash`

**Available functions:** `api.compute_hash`, `api.create_calculation_certificate`, `api.verify_calculation`

#### CalculationHash (`api.CalculationHash`)

Immutable hash of calculation inputs and outputs for integrity verification.

```python
@dataclass(frozen=True)
class CalculationHash:
    input_hash: str       # SHA-256 hash of inputs
    output_hash: str      # SHA-256 hash of outputs
    combined_hash: str    # Combined verification hash
    algorithm: str        # "sha256"
    timestamp: str        # ISO 8601 timestamp

    @classmethod
    def from_calculation(cls, inputs: dict, outputs: dict) -> CalculationHash

    def verify_inputs(self, inputs: dict) -> bool
    def verify_outputs(self, outputs: dict) -> bool
    def to_dict(self) -> dict
```

#### AuditTrail (`api.AuditTrail`)

Collects calculation records and supports later comparison of their digests.

```python
@dataclass
class AuditTrail:
    project_id: str
    entries: list[AuditLogEntry]
    created_at: str
    library_version: str

    def log_design(self, beam_id: str, story: str, inputs: dict, outputs: dict, metadata: dict | None = None) -> AuditLogEntry
    def log_verification(self, beam_id: str, story: str, original_hash: str, verification_result: bool, metadata: dict | None = None) -> AuditLogEntry
    def get_entry_by_id(self, entry_id: str) -> AuditLogEntry | None
    def get_entries_for_beam(self, beam_id: str, story: str | None = None) -> list[AuditLogEntry]
    def verify_entry(self, entry_id: str, inputs: dict, outputs: dict) -> tuple[bool, str]
    def export_log(self, path: str | Path) -> Path
    @classmethod
    def from_json_file(cls, path: str | Path) -> AuditTrail
```

#### Convenience Functions

```python
# Create verification certificate
def create_calculation_certificate(
    inputs: dict, outputs: dict,
    project_id: str = "", beam_id: str = "", engineer: str = ""
) -> dict

# Verify calculation against certificate
def verify_calculation(inputs: dict, outputs: dict, certificate: dict) -> tuple[bool, str]

# Compute SHA-256 hash of data
def compute_hash(data: dict) -> str
```

**Example (save and verify an audit record):**
```python
from pathlib import Path
from tempfile import TemporaryDirectory

from structural_lib import api

trail = api.AuditTrail(project_id="PROJECT-001")
inputs = {"b_mm": 300, "D_mm": 500}
outputs = {"illustrative_steel_area_mm2": 856}
entry = trail.log_design("B1", "GF", inputs, outputs)
with TemporaryDirectory() as directory:
    path = trail.export_log(Path(directory) / "audit_log.json")
    reopened = api.AuditTrail.from_json_file(path)
    passed, message = reopened.verify_entry(entry.entry_id, inputs, outputs)
    assert passed
```

**Example (compare a retained certificate):**
```python
from structural_lib import api

inputs = {"b_mm": 300, "D_mm": 500}
outputs = {"illustrative_steel_area_mm2": 856}
cert = api.create_calculation_certificate(
    inputs=inputs,
    outputs=outputs,
    project_id="PROJECT-001",
    beam_id="B1",
    engineer="J. Smith",
)
passed, msg = api.verify_calculation(inputs, outputs, cert)
assert passed
assert not api.verify_calculation(inputs, {"illustrative_steel_area_mm2": 900}, cert)[0]
```

Verification compares the input, output, and combined SHA-256 digests to a
retained certificate. Project ID, beam ID, and engineer are descriptive fields.
Use the separate qualification and approval workflow for engineering sign-off.

### 1A.4.4 Calculation Report Generation (v0.17.0+) (`api.CalculationReport`)

For a retained CLI design-results JSON file, use the batch report workflow.
The summary uses the rows in the report. When a member has an overall status
in its result envelope, its row uses that status. Results such as HOLD count
under **Other statuses**.

```bash
python -m structural_lib report design_results.json --format json -o report.json
python -m structural_lib report design_results.json --format html \
    --batch-threshold 1 -o reports/
```

The positional argument accepts a design-results JSON file or a job output
folder. The default format is JSON. Omit `-o` / `--output` to write to stdout.
For design-results HTML, `--batch-threshold` defaults to 80 beams. At or
above it, supply an output path for the index and member pages. For job
folders, `--job` and `--results` accept explicit paths. Their defaults are
`inputs/job.json` and `design/design_results.json` under the job output folder.

The Python job report API also supports PDF. Install
`structural-lib-is456[pdf]` with the native WeasyPrint dependencies available.
Call `structural_lib.services.report.export_pdf(data)` with the same `ReportData`
returned by `load_report_data`; the return value contains the PDF bytes.

Professional engineering calculation sheet generation supporting multiple output formats (HTML, JSON, Markdown).

**Available classes:** `api.CalculationReport`, `api.ProjectInfo`, `api.InputSection`, `api.ResultSection`

**Available functions:** `api.generate_calculation_report`

#### ProjectInfo (`api.ProjectInfo`)

Project and engineer metadata for reports.

```python
@dataclass
class ProjectInfo:
    project_name: str = "Untitled Project"
    project_number: str = ""
    client_name: str = ""
    engineer_name: str = ""
    checker_name: str = ""
    revision: str = "A"
    date: str = ""  # Auto-set if not provided
```

#### CalculationReport (`api.CalculationReport`)

Complete calculation report container.

```python
@dataclass
class CalculationReport:
    report_id: str            # Unique report identifier
    project_info: ProjectInfo
    beam_id: str
    story: str
    inputs: InputSection
    results: ResultSection
    code_references: list[str] = []
    notes: list[str] = []
    verification_hash: str = ""
    generated_at: str = ""    # Auto-set

    @classmethod
    def from_design_result(
        cls, result, beam_id: str = "B1", story: str = "GF",
        project_info: dict | None = None
    ) -> CalculationReport

    def to_dict(self) -> dict
    def to_json(self, indent: int = 2) -> str
    def export_json(self, path: str | Path) -> Path
    def export_html(self, path: str | Path) -> Path
    def export_markdown(self, path: str | Path) -> Path
```

#### Convenience Function

```python
def generate_calculation_report(
    result,
    beam_id: str = "B1",
    story: str = "GF",
    project_info: dict | None = None,
    output_path: str | Path | None = None,
    output_format: str = "html",
) -> CalculationReport
```

The calculation report accepts canonical `BeamDesignResultV1` and
`BeamDesignAndDetailResultV1`, legacy `DesignAndDetailResult`, and design-only
`ComplianceCaseResult`, and exports HTML, JSON or Markdown. The shared adapter
retains known geometry/materials/actions, the original request/envelope and
review requirement, evaluated serviceability checks and failure reasons.
Actual provided bars remain distinct from required steel; missing detailing
is explicitly unavailable. `reports.generate_html_report` accepts the same
named results with a complete base fallback or optional Jinja2 templates.
PDF rendering uses the `[pdf]` extra and the resulting HTML. Raw canonical
`api.compute_report(..., format="json")` retains its existing result schema;
its separate HTML admission remains unchanged.
For legacy combined results, `source.calculation_envelope` preserves the
original strength-check envelope and identity. The report's `result_envelope`
represents the aggregate outcome, including explicit invalid detailing.
Its aggregate identity is unavailable because the legacy producer did not
mint one; the source calculation identity remains available separately.
Invalid detailing is listed as `detailing_invalid` with its retained reason.
Required tension steel is separate from selected bars. A combined report
shows the provided areas by face and zone, while a design-only report
identifies the bar layout as unavailable.

**Example (HTML report generation):**
```python
from structural_lib import api

# Design the beam
result = api.design_and_detail_beam_is456(
    units="IS456", beam_id="B1", story="GF", span_mm=6000,
    b_mm=300, D_mm=500, d_mm=444, cover_mm=40,
    fck_nmm2=25, fy_nmm2=500, mu_knm=150, vu_kn=100,
)

# Generate professional calculation report
report = api.generate_calculation_report(
    result=result,
    beam_id="B1",
    story="GF",
    project_info={
        "project_name": "Tower A Design",
        "project_number": "PRJ-2026-001",
        "client_name": "ABC Builders",
        "engineer_name": "J. Smith",
        "checker_name": "P. Johnson",
    },
    output_path="reports/B1_calculation.html",
    output_format="html",
)
print(f"Report generated: {report.report_id}")
```

**Example (with audit trail integration):**
```python
from structural_lib import api

# Design and create audit trail
result = api.design_and_detail_beam_is456(...)
cert = api.create_calculation_certificate(
    inputs={"b_mm": 300, ...},
    outputs={"ast_required": 856, ...},
)

# Create report with verification hash
report = api.CalculationReport.from_design_result(
    result=result,
    beam_id="B1",
    project_info={"project_name": "Tower A"},
)
report.verification_hash = cert["combined_hash"]
report.export_html("B1_verified.html")
```

### 1A.4.5 Engineering Testing Utilities (v0.17.0+)

Import these helpers from `structural_lib.services.testing_strategies` or
the compatibility path `structural_lib.testing_strategies`. They use the
Python standard library. Their results support software verification.

#### ToleranceSpec

| Argument | Default | Meaning |
|---|---|---|
| `relative` | `0.001` | Fraction of the magnitude of the expected value. |
| `absolute` | `0.1` | Fixed tolerance in the units of the compared quantity. |
| `description` | `""` | Human-readable description. |

`is_close(actual, expected)` compares the absolute difference against
`absolute + relative * abs(expected)` and returns false for nonfinite
values. `assert_close(actual, expected, message="")` raises
`AssertionError` on failure. The predefined specifications below list
relative tolerance first and absolute tolerance second.

| Constant | Relative | Absolute |
|---|---:|---:|
| `AREA_TOLERANCE` | 0.001 | 1.0 mm² |
| `LENGTH_TOLERANCE` | 0.001 | 0.1 mm |
| `FORCE_TOLERANCE` | 0.001 | 0.01 kN |
| `STRESS_TOLERANCE` | 0.01 | 0.1 N/mm² |
| `RATIO_TOLERANCE` | 0.001 | 0.0001 |

```python
from structural_lib.testing_strategies import AREA_TOLERANCE, ToleranceSpec

AREA_TOLERANCE.assert_close(1017.88, 1018.0, message="Steel area")
exact = ToleranceSpec(relative=0, absolute=0.05, description="mm")
assert exact.is_close(4.01, 4)
assert not exact.is_close(4, float("inf"))
```

#### BoundaryValueGenerator

`BoundaryValueGenerator(min_val, max_val, typical_val=None, epsilon=None,
include_invalid=False)` uses the midpoint for an omitted `typical_val`
and 0.001 of the range width for an omitted `epsilon`. `generate()`
returns the bounds, nearby inner values and the typical value. Set
`include_invalid=True` to add one epsilon outside each bound.

```python
from structural_lib.testing_strategies import BoundaryValueGenerator

values = BoundaryValueGenerator(
    min_val=20, max_val=80, typical_val=40, epsilon=1, include_invalid=True,
).generate()
assert values == [19, 20, 21, 40, 79, 80, 81]
```

#### PropertyBasedTester

`PropertyBasedTester(seed=None)` and `reset(seed=None)` use a generated
seed when omitted. Supply an integer seed for reproducibility on the same
library version. `generate_beam_cases(n=100, ranges=None)` returns
`RandomTestCase(seed, inputs, expected_properties=[])` records. Cases
contain millimetre geometry, material strengths in N/mm², moment in kN·m
and shear in kN. Pass `units="IS456"` when forwarding the inputs to
`api.design_beam_is456`. The labels in `expected_properties` describe
potential checks for a caller that also supplies a provided-steel layout.

`BeamParameterRanges()` accepts the following optional minimum and maximum
arguments. These are sample ranges. Custom ranges must admit a feasible
sampled geometry and include a supported sample grade. `get_boundary_generator(param)`
supports the parameter names in the first column. Span is available there
for boundary sampling.

| Parameter | Optional minimum field and default | Optional maximum field and default | Units |
|---|---|---|---|
| `b` | `b_min=200` | `b_max=600` | mm |
| `D` | `D_min=300` | `D_max=1000` | mm |
| `d` | `d_min=250` | `d_max=950` | mm |
| `span` | `span_min=2000` | `span_max=10000` | mm |
| `cover` | `cover_min=25` | `cover_max=75` | mm |
| `fck` | `fck_min=20` | `fck_max=50` | N/mm² |
| `fy` | `fy_min=415` | `fy_max=550` | N/mm² |
| `mu` | `mu_min=10` | `mu_max=500` | kN·m |
| `vu` | `vu_min=5` | `vu_max=300` | kN |

```python
from structural_lib import api
from structural_lib.testing_strategies import (
    BeamParameterRanges,
    PropertyBasedTester,
    assert_beam_design_valid,
)

ranges = BeamParameterRanges(
    D_min=500, D_max=550, d_min=400, d_max=450,
    fck_min=25, fck_max=30, fy_min=500, fy_max=500,
    mu_min=75, mu_max=100, vu_min=30, vu_max=50,
)
tester = PropertyBasedTester(seed=42)
cases = tester.generate_beam_cases(n=5, ranges=ranges)
for case in cases:
    assert 400 <= case.inputs["d_mm"] <= 450
    assert case.inputs["fck_nmm2"] in (25, 30)
    result = api.design_beam_is456(units="IS456", **case.inputs)
    assert_beam_design_valid(result)
tester.reset(seed=42)
assert tester.generate_beam_cases(n=5, ranges=ranges) == cases
```

#### RegressionTestSuite

`RegressionTestSuite(baseline_dir)` loads named JSON baselines from a string
or path. `add_baseline(name, inputs, outputs, version="", tolerances=None)`
adds a `RegressionBaseline` to the suite, and `save()` writes the files.
`compare(name, actual_outputs)` returns `(field, passed, message)` tuples
for the expected fields. Missing fields fail. Numerical fields use the
given tolerance or the `ToleranceSpec()` defaults. Other fields use
equality. An unknown name raises `ValueError`.

`RegressionBaseline(version, inputs, outputs, tolerances={}, hash="")`
uses a fresh tolerance mapping if omitted and derives a short fingerprint
from version, inputs and outputs when `hash` is empty.
`RegressionBaseline.from_dict(data)` restores saved fields, and
`baseline.to_dict()` serializes them. `create_test_case_id(inputs)`
derives a short identifier from the JSON input mapping.

```python
from tempfile import TemporaryDirectory

from structural_lib.testing_strategies import RegressionTestSuite, ToleranceSpec

with TemporaryDirectory() as folder:
    suite = RegressionTestSuite(folder)
    suite.add_baseline(
        name="steel-area", inputs={"b_mm": 300}, outputs={"ast_mm2": 800.0},
        version="0.32.1", tolerances={"ast_mm2": ToleranceSpec(0, 1)},
    )
    suite.save()
    restored = RegressionTestSuite(folder)
    assert restored.compare("steel-area", {"ast_mm2": 800.5})[0][1]
    assert not restored.compare("steel-area", {"ast_mm2": 802.0})[0][1]
```

#### BeamDesignInvariants

`BeamDesignInvariants.check_all(result)` checks the native beam
`ComplianceCaseResult` for successful flexure and shear and finite
calculated tension steel within its returned bounds. It also accepts
legacy result objects that expose their provided steel as
`flexure.ast_provided`; `get_all()` lists the six legacy checks. The
`InvariantCheck(name, description, check_fn, severity="critical")`
carrier exposes `check(result)`, returning `(passed, message)`.
`assert_beam_design_valid(result)` raises `AssertionError` when the
applicable checks fail. Review the detailing result separately for provided
steel and cage geometry.

### 1A.5 API Helpers

#### Beam Detailing Helpers

### `build_detailing_input(result, *, beam_id='B1', b_mm=300.0, D_mm=500.0, d_mm=450.0, span_mm=4000.0, cover_mm=40.0, fck_nmm2=25.0, fy_nmm2=500.0) → dict`

Factory that builds a validated detailing input dict for `api.compute_detailing()` from a `ComplianceCaseResult`.

```python
design = api.design_beam_is456(b_mm=300, D_mm=500, fck=25, fy=415, Mu_kNm=120, Vu_kN=80)
inp = api.build_detailing_input(design, beam_id="B1", span_mm=6000)
```

### `check_anchorage_at_simple_support(bar_dia_mm, fck_nmm2, fy_nmm2, vu_kn, support_width_mm, cover_mm=40.0, bar_type='deformed', has_standard_bend=True) → AnchorageCheckResult`

IS 456 Cl 26.2.3.3 — Checks anchorage at simple supports.

```python
result = api.check_anchorage_at_simple_support(
    bar_dia_mm=16, fck_nmm2=25, fy_nmm2=415,
    vu_kn=80, support_width_mm=300,
)
assert result.is_adequate
```

#### Validation

### `api.ValidationReport`

Frozen dataclass: `ok: bool`, `errors: list[str]`, `warnings: list[str]`, `details: dict | None`. Returned by `api.validate_job_spec()`, `api.validate_design_results()`.

#### General Helpers

```python
def get_library_version() -> str
def validate_job_spec(path: str) -> ValidationReport
def validate_design_results(path: str) -> ValidationReport
def check_beam_ductility(b: float, D: float, d: float, fck: float, fy: float, min_long_bar_dia: float) -> DuctileBeamResult
def check_beam_slenderness(b_mm: float, d_mm: float, l_eff_mm: float, beam_type: str = "simply_supported", has_lateral_restraint: bool = False) -> SlendernessResult
def check_deflection_span_depth(span_mm: float, d_mm: float, support_condition: str = "simply_supported", ...) -> DeflectionResult
def check_crack_width(exposure_class: str = "moderate", limit_mm: float | None = None, ...) -> CrackWidthResult
def check_compliance_report(
    cases: Sequence[dict],
    b_mm: float,
    D_mm: float,
    d_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    d_dash_mm: float = 50.0,
    asv_mm2: float = 100.0,
    pt_percent: float | None = None,
    deflection_defaults: dict | None = None,
    crack_width_defaults: dict | None = None,
) -> ComplianceReport
def optimize_beam_cost(
    *,
    units: str,
    span_mm: float,
    mu_knm: float,
    vu_kn: float,
    cost_profile: CostProfile | None = None,
    cover_mm: int | None = None,
    effective_depth_deduction_mm: float | None = None,
    fck_nmm2: int | None = None,
    fy_nmm2: int | None = None,
    constraints: OptimizationConstraints | None = None,
    asv_mm2: float = 100.53,
    max_alternatives: int = 3,
) -> CostOptimizationResult
def suggest_beam_design_improvements(
    *,
    units: str,
    design: BeamDesignOutput,
    span_mm: float | None = None,
    mu_knm: float | None = None,
    vu_kn: float | None = None,
) -> dict
def smart_analyze_design(
    *,
    units: str,
    span_mm: float,
    mu_knm: float,
    vu_kn: float,
    b_mm: float,
    D_mm: float,
    d_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    d_dash_mm: float = 50.0,
    asv_mm2: float = 100.0,
    include_cost: bool = True,
    include_suggestions: bool = True,
    include_sensitivity: bool = True,
    include_constructability: bool = True,
    cost_profile: CostProfile | None = None,
    weights: dict[str, float] | None = None,
    output_format: str = "dict",
) -> dict | str
```

Notes:
- `check_beam_slenderness()` (v0.17.5+) checks lateral stability per IS 456 Cl 23.3.
  Returns `SlendernessResult` with `is_ok`, `slenderness_ratio`, `limit`, and `message`.
  Supports beam types: 'simply_supported', 'continuous', 'cantilever'.
  Set `has_lateral_restraint=True` when slab provides lateral support to compression flange.
- `check_compliance_report()` assumes IS456 units (mm, N/mm², kN, kN·m) and does
  not accept a `units` argument. Use `check_beam_is456()` when you want explicit
  unit validation at the API boundary. Rows can specify `required_checks`
  containing `deflection` and/or `crack_width`. Omit an optional check.
  A null override, inconsistent depth or missing required evidence raises
  a validation error. A valid check exceeding its limit returns a failure.
  The span/depth screen uses the design depth. Reinforcement-dependent
  inputs need fresh evidence when a layout changes.
- `api.optimize_beam_cost()` returns the lowest-cost valid candidate plus
  alternatives, baseline cost, savings, and metadata. Exact concrete/steel
  grades, section grid, effective-depth deduction, supplied stirrup area, and
  cost profile are decisive when supplied. An infeasible search raises
  `api.OptimizationInfeasibleError`; it never returns an engineering result.
- `suggest_beam_design_improvements()` (v0.14.0+) returns AI-driven design improvement
  suggestions covering geometry, steel, cost, constructability, serviceability, and materials.
  Each suggestion includes impact level, confidence score, IS 456 clause references, and
  actionable steps. See [Design Suggestions Guide](../getting-started/design-suggestions-guide.md).
- `smart_analyze_design()` (v0.15.0+) returns unified smart design dashboard combining cost
  optimization, design suggestions, sensitivity analysis, and constructability assessment.
  It runs the canonical beam pipeline internally. `governing_utilization` remains a
  demand/capacity ratio; `safety_score` is the remaining-capacity margin
  `max(0, 1 - governing_utilization)`; and flexure/shear check identity comes from
  that pipeline. Normalized advisory scores remain on a `0..1` scale in data and
  are multiplied by 100 only when rendered as text `/100`. Failed canonical
  designs are reported as `FAIL`, not reclassified as invalid input.
  The S0/S1 candidate replays sensitivity from the original `design_inputs`,
  including the compression-steel depth, stirrup area and serviceability basis.
  If baseline or perturbed utilization is unavailable, sensitivity is `null`
  with an explicit `metadata.unavailable_analyses.sensitivity` code/reason;
  it does not emit NaN derivatives. A supplied engineering HOLD remains HOLD.
  The affected retained smart HTTP response exposes a nullable
  `design_summary.governing_utilization` with typed `unavailable_utilizations`.
  An unavailable `code_checks[].calculated_value` has a typed `unavailable`
  code/reason. Operational success is independent of engineering FAIL/HOLD.

---

### 1A.6 Cost & Multi-Objective Optimization

### `api.CostProfile`

Frozen dataclass for cost estimation: `currency`, `concrete_costs`, `steel_cost_per_kg`, `formwork_cost_per_m2`, `congestion_threshold_pt`, `congestion_multiplier`, `location_factor`, `wastage_factor`.

### `api.OptimizationConstraints`

Frozen dataclass defining the inclusive rectangular-section search grid:
minimum/maximum width and depth, width/depth steps, and minimum flexural
utilization.

### `api.OptimizationInfeasibleError`

Raised when no candidate satisfies the explicit flexure, maximum-shear,
supplied-stirrup-capacity, geometry, and utilization basis.

### `optimize_pareto_front(span_mm, mu_knm, vu_kn, objectives=None, cost_profile=None, cover_mm=40, max_candidates=50, random_seed=None, asv_mm2=100.53, *, side_axis_mm=40, aggregate_mm=20) → ParetoOptimizationResult`

The fixed-action screen minimizes `cost` and `steel_weight` and maximizes
`utilization` when requested. Each section and grade gets one minimum-area
row. `cover_mm` is the offset D − d. The two outer centres are `side_axis_mm`
from the sides. The gap check uses the existing minimum spacing rule with
`aggregate_mm`. A different bar layout requires a fresh section check.

Flexure uses the supplied tension area, the 0.36/0.42 concrete block and
strain-compatible steel stress. No opposite layer is credited. See
[IS 456 section 38.1](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=82).
The same provided area governs shear percentage, weight, congestion and
span cost. `asv_mm2` supplies leg area for the shear screen. Span cost
excludes links, anchorage, waste and laps. Serviceability, torsion, clear
cover, connections and analysis changes require separate evidence.

```python
result = api.optimize_pareto_front(
    span_mm=6000, mu_knm=200, vu_kn=120,
    objectives=["cost", "steel_weight"], max_candidates=100,
    asv_mm2=100.53,
)
print(result.best_by_cost)
```

### `api.ParetoOptimizationResult`

The budget counts `tested_candidates` after sizing and shear. A rejected
row consumes its slot. `all_candidates` contains the survivors.
`rejected_candidates` contains excluded rows with their reasons.
`grid_size - untested_sections - tested_candidates` counts earlier eliminations.
When every tested row fails, `pareto_front` is empty and `best_by_cost`,
`best_by_weight` and `best_by_utilization` are all `None`. If sizing and
shear produce no proposal, the existing `ValueError` is retained.
Winners are best observed. The first proposal wins an exact tie.

### `api.ParetoCandidate`

The one-based `candidate_id` identifies a proposal within its search inputs.
The result gives gap, neutral axis, strain limit, resistance and shear
evidence. `resistance_knm` is absent on a strain failure. In that case
the equilibrium ratio is diagnostic only. `is_safe` describes this screen.
For connected material quantities see the [two-span example](../../Python/examples/g1_reference/beam_takeoff.py).

---

### Library-First Wrappers (v0.12)

**Available now:**
- `api.validate_job_spec(path)`
- `api.validate_design_results(path)`
- `api.compute_detailing(design_results, config=None)`
- `api.compute_bbs(detailing_list, project_name="Beam BBS")`
- `api.export_bbs(bbs_doc, path, fmt="csv")`
- `api.compute_dxf(detailing_list, output, multi=False)`
- `api.compute_report(source, format="html")`
- `api.compute_critical(job_out, top=10, format="csv")`

**ValidationReport fields:**
- `ok` (bool)
- `errors` (list[str])
- `warnings` (list[str])
- `details` (dict)

**Planned (not implemented yet, v0.17+; subject to change):**
- `compute_beam_geometry(...) -> BeamGeometry`
- `compute_rebar_layout(...) -> RebarLayout`
- `compute_section_properties(...) -> SectionProperties`
- `build_preview_payload(...) -> PreviewPayload`
- `generate_design_variants(...) -> list[DesignVariant]`
- `evaluate_variants(...) -> list[VariantScore]`
- `sensitivity_analysis(...) -> SensitivityResult`
- `compare_designs(...) -> ComparisonResult`
- `list_clause_checks(...) -> list[ClauseCheck]`
- `explain_design(...) -> ExplanationResult`
- `get_clause_reference(...) -> ClauseReference`
- `validate_inputs_quick(...) -> ValidationSummary`
- `estimate_cost_quick(...) -> CostEstimate`
- `derive_default_inputs(...) -> BeamInput`


### 1A.7 Project beam batches

Import the batch functions from `structural_lib.services.batch`. Each
takes the required `beams` iterable and optional keyword-only
`units="IS456"`. The versioned operations accept mappings matching the
`project-beam-design/v1` schema or `ProjectBeamDesignInputV1` objects.
The legacy operations also accept rows with recognized aliases and
preserve conflicts as blocked input.

| Function | Return value |
|---|---|
| `validate_project_beam_batch_v1` | Tuple of input validation records. It checks all identities and records blocked inputs before any design work. |
| `design_project_beams_v1` | `ProjectBeamBatchResultV1` with ordered member outcomes and the batch summary. Call `to_dict()` for transport. |
| `design_project_beams_iter_v1` | Ordered member outcomes. The call validates the whole batch, then each iteration evaluates the next accepted member. |
| `design_beams` | Legacy `results`, `errors` and `summary` dictionary. The two legacy functions also remain available from `structural_lib.batch`. |
| `design_beams_iter` | Legacy per-member dictionaries. `success=True` reports completed calculation and the `engineering_status` field carries the engineering disposition. |

Required member keys are `schema_version`, `member_id`, `b_mm`, `D_mm`,
`mu_knm`, `vu_kn`, `fck_nmm2` and `fy_nmm2`. Use a unique member ID and
one effective-depth source. Provide `d_mm` in mm or
`effective_depth_basis` with `clear_cover_mm`, `stirrup_diameter_mm` and
`tension_bar_diameter_mm`. Optional `source_metadata` is a mapping. The
versioned operations retain blocked rows in order with their issue codes.
A completed member calculation can carry engineering `PASS` or `FAIL`.
A blocked input can leave other accepted rows ready to calculate.

```python
from structural_lib.services.batch import (
    design_beams,
    design_beams_iter,
    design_project_beams_iter_v1,
    design_project_beams_v1,
    validate_project_beam_batch_v1,
)

row = {
    "schema_version": "project-beam-design/v1", "member_id": "B1",
    "b_mm": 300, "D_mm": 500, "d_mm": 442,
    "mu_knm": 100, "vu_kn": 50, "fck_nmm2": 25, "fy_nmm2": 500,
}
rows = [row, {**row, "member_id": "B2", "d_mm": 600}]
validations = validate_project_beam_batch_v1(rows, units="IS456")
assert [item.is_valid for item in validations] == [True, False]
batch = design_project_beams_v1(rows).to_dict()
assert [r["overall_status"] for r in batch["members"]] == ["PASS", "BLOCKED"]
stream = [member.to_dict() for member in design_project_beams_iter_v1(rows)]
assert [r["member_id"] for r in stream] == ["B1", "B2"]
assert [r["overall_status"] for r in stream] == ["PASS", "BLOCKED"]
assert stream[0]["calculation"]["flexure"] == batch["members"][0]["calculation"]["flexure"]
assert design_beams(rows)["summary"]["status"] == "BLOCKED"
assert [item["success"] for item in design_beams_iter(rows)] == [True, False]
```


### 1A.8 In-process beam review workflow

Import these operations from `structural_lib.services.workflow_runner`.
This runner executes the fixed, single-beam template `is456.beam.review`
at workflow version `1.1.0`. Use the separate CLI `job` command for an
output directory and a multi-case design report.

| Operation | Arguments and defaults | Result |
|---|---|---|
| `get_beam_workflow_template_document()` | None | Fresh template mapping with the five ordered steps. |
| `serialize_beam_workflow_template()` | None | Deterministic template JSON string. |
| `validate_workflow_definition(definition)` | Required template mapping | Canonical template or `WorkflowDefinitionError` for unsupported identity, order, bindings or limits. |
| `WorkflowRunner(max_concurrency=1, clock=time.monotonic)` | Keyword-only options. The concurrency limit is fixed at one; `clock` supplies monotonic seconds. | A runner with an in-memory cache for up to 128 results. |
| `runner.run(definition=…, inputs=…, run_id=…, review_acknowledged=False, timeout_ms=1500)` | `definition`, `inputs` and `run_id` are required keyword-only arguments. Use 1–64 letters, digits, underscores or hyphens for `run_id`. Set a boolean acknowledgment and use an integer timeout from 0 to 2,000 ms. | Status, step results, result envelope, hashes and optional export payload. A cached repeat sets `idempotent_replay=True`. A different request under a cached run ID raises `WorkflowIdempotencyError`. |
| `runner.cancel(run_id)` | Required active run ID | True when cancellation was requested for that run. The runner observes the request at step boundaries. |

| Input | Units and accepted values |
|---|---|
| `width`, `depth` | Required overall dimensions in mm. Width 150–2,000 and depth 250–3,000. |
| `clear_cover`, `stirrup_dia_mm`, `main_bar_dia_mm` | Required in mm. Cover 20–75, stirrup diameter 6–16, main bar diameter 8–36. |
| `effective_depth` | Optional explicit depth in mm. Must be positive and below the overall depth. If omitted, the runner derives it from cover and bar diameters. |
| `moment`, `shear` | Required factored moment 0–2,000 kN·m and shear 0–1,000 kN. |
| `fck`, `fy` | Required strengths in N/mm². Concrete 15, 20, 25, 30, 35 or 40; steel 415, 500 or 550. |

A passing calculation stops at `REVIEW_REQUIRED` unless the request
acknowledges review. Acknowledging review changes the request fingerprint,
so use a new run ID for the acknowledged run. `UNSAFE`, `CANCELLED`
and `TIMED_OUT` withhold export. Timeout or cancellation after the design
step retains that step's actual calculation evidence. A failed check with
unavailable utilization reports it as `None` in Python and `null` in
JSON. The export payload keeps the qualified-review requirement.

Invalid calculation inputs, timeout values or run identifiers raise
`WorkflowInputError` before an export can be produced. An active run may
cause another request to raise `WorkflowBusyError`. Run state and replay
history live for the lifetime of the runner.

```python
from structural_lib.services.workflow_runner import (
    WorkflowRunner,
    get_beam_workflow_template_document,
)

runner = WorkflowRunner()
template = get_beam_workflow_template_document()
beam = {
    "width": 300, "depth": 500, "clear_cover": 40,
    "stirrup_dia_mm": 8, "main_bar_dia_mm": 16,
    "moment": 150, "shear": 75, "fck": 25, "fy": 500,
}
held = runner.run(definition=template, inputs=beam, run_id="B1-review")
assert held["status"] == "REVIEW_REQUIRED"
assert held["export"] is None
accepted = runner.run(
    definition=template, inputs=beam, run_id="B1-acknowledged",
    review_acknowledged=True, timeout_ms=1500,
)
assert accepted["status"] == "COMPLETED"
assert accepted["export"]["qualified_review_required"]
```


### 1A.9 Persisted beam jobs

The Python job runner and `python -m structural_lib job JOB -o OUTPUT`
check one rectangular IS 456 beam against the load cases in a schema-1
job. The job requires `schema_version=1`, a nonempty `job_id`,
`code="IS456"`, `units="IS456"`, a `beam` object and a `cases` array.

| Object | Required fields | Optional fields and defaults |
|---|---|---|
| `beam` | `b_mm`, `D_mm`, `d_mm`, `fck_nmm2`, `fy_nmm2` | `d_dash_mm=50.0` is compression steel depth in mm. `asv_mm2=100.0` is the shear-reinforcement area. `pt_percent=None` uses the design's longitudinal reinforcement percentage. `deflection_defaults=None` and `crack_width_defaults=None` accept the matching serviceability parameter mappings. |
| each entry in `cases` | Unique `case_id`, factored `mu_knm` in kN·m and `vu_kn` in kN | See the case-specific serviceability fields under [Check beam compliance](#1a2-multi-case-compliance-check_beam_is456) when the job needs those checks. |

Import the first four operations from `structural_lib.services.job_runner`
and the paired reader from `structural_lib.services.report`.

| Operation | Arguments and defaults | Return value |
|---|---|---|
| `load_job_json(path)` | Required JSON path | Original job mapping. |
| `load_job_spec(path)` | Required JSON path | Job envelope with normalized schema and units. Beam design validation happens when the job runs. |
| `run_job(job_path=…, out_dir=…)` | Required keyword-only path to the JSON job and output directory | Run summary including the job ID, governing case, utilization and case count. |
| `run_job_is456(job=…, out_dir=…, copy_inputs=True)` | Required keyword-only job mapping and output directory. `copy_inputs` controls retention of a copy at `inputs/job.json`. | Same run summary. With `copy_inputs=False`, a pre-existing input snapshot can be reused when it matches the job's input fingerprint. A different snapshot raises `ValueError`. |
| `load_report_data(output_dir, *, job_path=None, results_path=None)` | Required output directory. Optional override paths default to `inputs/job.json` and `design/design_results.json` under that directory. | Paired report data. The saved job ID and input fingerprint bind the job to the results when present. |

A successful job writes `parsed/beam.json`, `parsed/cases.json`,
`design/design_results.json` and `design/compliance_summary.csv`, plus
`inputs/job.json` when copying is enabled. It stages the new files before
replacing them. The writer restores the previous generated files if a
replacement fails and rollback completes. A publication that is active
or needs recovery blocks other job writers and paired report readers.
An incomplete rollback retains recovery files and reports their location.

```python
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from structural_lib.services.job_runner import run_job, run_job_is456
from structural_lib.services.report import load_report_data

job = {
    "schema_version": 1, "job_id": "B1-check", "code": "IS456", "units": "IS456",
    "beam": {"b_mm": 300, "D_mm": 500, "d_mm": 450, "fck_nmm2": 25, "fy_nmm2": 500},
    "cases": [{"case_id": "ULS", "mu_knm": 100, "vu_kn": 50}],
}
with TemporaryDirectory() as folder:
    root = Path(folder)
    job_path = root / "job.json"
    job_path.write_text(json.dumps(job), encoding="utf-8")
    summary = run_job(job_path=job_path, out_dir=root / "with-input")
    assert summary["governing_case_id"] == "ULS"
    assert load_report_data(root / "with-input").job_id == "B1-check"

    out = root / "no-copy"
    run_job_is456(job=job, out_dir=out, copy_inputs=False)
    assert load_report_data(out, job_path=job_path).governing_case_id == "ULS"
```

When using a job folder without a copied input, pass the original job
with `report OUTPUT --job JOB` or `critical OUTPUT --job JOB`. The
reader verifies that the original input matches the results.


### 1A.10 Lossless CSV intake and prepared floors

The CSV operations are in `structural_lib.services.imports`. Use one
combined geometry-and-actions source or two files with separate roles.
Keep the source ledger alongside the returned batch. The overall
status is `ACCEPTED` only when there is a calculable batch, otherwise it
is `BLOCKED` and the result has issues and no batch.

| Operation | Required arguments | Optional arguments and defaults |
|---|---|---|
| `build_import_design_defaults` | Keyword-only `fck_mpa`, `fy_mpa`, `cover_mm`, `stirrup_dia_mm` | None. Cover and stirrup diameter are in mm. Material values are in N/mm². |
| `parse_single_csv_lossless` | `combined_csv` path | Keyword-only `format_hint=None`, `defaults=None`, `artifact_name=None`. |
| `parse_dual_csv_lossless` | `geometry_csv` and `forces_csv` paths | Keyword-only `format_hint=None`, `defaults=None`, `geometry_artifact_name=None`, `forces_artifact_name=None`. |
| `parse_dual_csv` | `geometry_csv` and `forces_csv` paths | Keyword-only `format_hint=None`, `defaults=None`. Returns a batch and compatibility warnings on acceptance. A refused batch raises `LosslessImportBlockedError` with the full result. |
| `merge_geometry_forces` | `geometry_list` and `forces_list` iterables | None. Matches records in geometry order and rejects duplicate member IDs. |
| `validate_import` | `batch` | None. Returns `ValidationReport` with errors and counts for matched and unmatched records. |

`format_hint` accepts `"generic"`, `"etabs"`, `"safe"`, `"staad"` or
`"auto"`. The default detects the adapter only when the match is unique.
Supply an explicit project material, cover and stirrup basis to specialised
adapters using `defaults`. A generic input explicitly supplies its
materials and geometry in its rows. Source names default to the path
names, with overrides available for the ledger. Ledger SHA-256 values
fingerprint the captured file bytes. The source rows retain signed
values, while generic design force records carry design magnitudes.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

from structural_lib.services.imports import (
    parse_dual_csv_lossless,
    parse_single_csv_lossless,
    validate_import,
)

with TemporaryDirectory() as folder:
    root = Path(folder)
    geometry = root / "geometry.csv"
    forces = root / "forces.csv"
    combined = root / "combined.csv"
    header = "beam_id,b_mm,D_mm,span_mm,fck,fy,cover_mm"
    row = "B1,300,500,6000,25,500,40"
    geometry.write_text(f"{header}\n{row}\n", encoding="utf-8")
    forces.write_text("beam_id,mu_knm,vu_kn,Load Case\nB1,-150,80,ULS\n", encoding="utf-8")
    combined.write_text(f"{header},mu_knm,vu_kn\n{row},-150,80\n", encoding="utf-8")

    paired = parse_dual_csv_lossless(geometry, forces, format_hint="generic")
    assert paired.status == "ACCEPTED" and paired.batch is not None
    assert validate_import(paired.batch).details["matched"] == 1
    single = parse_single_csv_lossless(combined, format_hint="generic")
    assert single.status == "ACCEPTED" and single.ledger.totals.source_rows == 1

    forces.write_text("beam_id,mu_knm,vu_kn,Load Case\nB2,-150,80,ULS\n", encoding="utf-8")
    refusal = parse_dual_csv_lossless(geometry, forces, format_hint="generic")
    assert refusal.status == "BLOCKED" and refusal.batch is None
```

`load_prepared_floor_v1(path, *, source_format)` in
`structural_lib.services.floor_prepared` takes a file with
`source_format="csv"`, `"json"` or `"xlsx"` and matching extension. It
returns `CLIDesignIntakeV1` with the source hash, source row count, and
records for supplied design actions. XLSX uses the `xlsx` extra and
requires the literal values and exact columns specified for the
`Beams` worksheet. Prepared floors retain a supplied moment and shear
pair without filling in an analysis station or load combination.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

from structural_lib.services.floor_prepared import (
    PREPARED_WORKSHEET_HEADERS,
    load_prepared_floor_v1,
)

with TemporaryDirectory() as folder:
    source = Path(folder) / "beams.csv"
    header = ",".join(PREPARED_WORKSHEET_HEADERS)
    source.write_text(
        f"{header}\nB1,L1,300,500,20,6000,40,25,500,-150,80,8,150\n",
        encoding="utf-8",
    )
    intake = load_prepared_floor_v1(source, source_format="csv")
    assert intake.source_rows == 1
    assert (intake.records[0].Mu, intake.records[0].Vu) == (-150.0, 80.0)
```

---

## 1B. Load Analysis (BMD/SFD)

Compute Bending Moment Diagrams (BMD) and Shear Force Diagrams (SFD) for beams.
Supports simply supported and cantilever beams with UDL and point loads.

### 1B.1 Core Function

```python
from structural_lib.api import (
    compute_bmd_sfd,
    LoadType,
    LoadDefinition,
    LoadDiagramResult,
)

# Define loads
loads = [
    LoadDefinition(LoadType.UDL, magnitude=20.0),  # 20 kN/m
    LoadDefinition(LoadType.POINT, magnitude=50.0, position_mm=3000.0),  # 50 kN at 3m
]

# Compute diagrams
result = compute_bmd_sfd(
    span_mm=6000,
    support_condition="simply_supported",  # or "cantilever"
    loads=loads,
    num_points=101,  # optional, default 101
)

# Access results
print(f"Max moment: {result.max_bm_knm:.1f} kN·m")
print(f"Max shear: {result.max_sf_kn:.1f} kN")
print(f"Critical points: {len(result.critical_points)}")
```

### 1B.2 Function Signature

```python
def compute_bmd_sfd(
    span_mm: float,
    support_condition: Literal["simply_supported", "cantilever"],
    loads: list[LoadDefinition],
    num_points: int = 101,
) -> LoadDiagramResult:
    """Compute BMD and SFD for a beam with specified loads.

    Uses principle of superposition to combine multiple load effects.

    Args:
        span_mm: Span length (mm)
        support_condition: "simply_supported" or "cantilever"
        loads: List of LoadDefinition objects
        num_points: Number of discretization points (default 101)

    Returns:
        LoadDiagramResult with positions, BMD, SFD, and critical points

    Raises:
        ValueError: If any input is non-finite, the span/load geometry is invalid,
            num_points is not an integer >= 2, or the support/load combination is
            unsupported
    """
```

### 1B.3 Data Types

**LoadType** (Enum):
```python
class LoadType(Enum):
    UDL = auto()        # Uniformly distributed load (kN/m)
    POINT = auto()      # Concentrated load (kN)
    TRIANGULAR = auto() # Simply supported only
    MOMENT = auto()     # Applied concentrated moment, simply supported only
```

**LoadDefinition** (Dataclass):
```python
@dataclass
class LoadDefinition:
    load_type: LoadType
    magnitude: float        # kN/m for UDL, kN for POINT
    position_mm: float = 0.0  # Position from left support
    end_position_mm: float | None = None  # For partial loads
```

All magnitudes and locations must be finite. Magnitudes are positive, point and
moment locations lie inside the span, and a UDL end must be greater than its
start and no greater than the span. Partial UDL bounds are calculated exactly;
they are never retained and ignored.

**CriticalPoint** (Dataclass):
```python
@dataclass
class CriticalPoint:
    position_mm: float      # Position from left support
    point_type: str         # "max_bm", "min_bm", "max_sf", "min_sf", "zero_sf"
    bm_knm: float          # Bending moment at this point
    sf_kn: float           # Shear force at this point
```

**LoadDiagramResult** (Dataclass):
```python
@dataclass
class LoadDiagramResult:
    positions_mm: list[float]       # Positions along span (mm)
    bmd_knm: list[float]           # Bending moments (kN·m)
    sfd_kn: list[float]            # Shear forces (kN)
    critical_points: list[CriticalPoint]
    span_mm: float
    support_condition: str
    loads: list[LoadDefinition]
    max_bm_knm: float
    min_bm_knm: float
    max_sf_kn: float
    min_sf_kn: float
```

### 1B.4 Standard Formulas

| Support | Load | Max Moment | Location | Max Shear |
|---------|------|------------|----------|-----------|
| Simply Supported | UDL (w) | wL²/8 | Midspan | wL/2 |
| Simply Supported | Point (P) at midspan | PL/4 | Load point | P/2 |
| Simply Supported | Point (P) at a from left | Pab/L | Load point | Pb/L or Pa/L |
| Cantilever | UDL (w) | wL²/2 | Fixed end | wL |
| Cantilever | Point (P) at tip | PL | Fixed end | P |

The returned plot grid includes every load discontinuity and every detected
zero-shear extremum in addition to the requested display points. Therefore
`num_points` controls display density but cannot understate an off-grid
engineering extremum; the returned arrays may contain extra points.

### 1B.5 Sign Conventions

- **Bending Moment**: Positive = sagging (tension at bottom fiber)
- **Shear Force**: Positive = upward force on left face of section

### 1B.6 API Module Exports

These types are also available as `api.*` exports:

```python
from structural_lib import api

api.LoadType           # Enum: UDL, POINT
api.LoadDefinition     # Dataclass: load_type, magnitude, position_mm
api.CriticalPoint      # Dataclass: position_mm, moment_knm, shear_kn
api.LoadDiagramResult  # Dataclass: positions, bmd, sfd, critical_points
```

---

## 1C. Beam Pipeline (`beam_pipeline.py`)

These helpers power the CLI/job runner and return the canonical output schema
(`BeamDesignOutput`, `MultiBeamOutput`). Use them when you want a full, structured
pipeline without building it yourself.

---

## Appendix: Data Model Glossary (Planned Types)

These models are **drafts** to support planned v0.17+ APIs. Field names and shapes
may evolve before implementation.

### BeamGeometry
- `span_mm: float`
- `b_mm: float`
- `D_mm: float`
- `cover_mm: float`
- `d_mm: float`
- `effective_span_mm: float`

### RebarLayout
- `bars: list[BarSpec]`
- `positions_mm: list[tuple[float, float]]`
- `clear_spacing_mm: float`
- `cover_mm: float`

### LoadDiagramResult ✅ IMPLEMENTED (v0.17.5+)

See [Section 1B](#1b-load-analysis-bmdsfd) for full documentation.

- `positions_mm: list[float]` - Positions along span (mm)
- `bmd_knm: list[float]` - Bending moments (kN·m)
- `sfd_kn: list[float]` - Shear forces (kN)
- `critical_points: list[CriticalPoint]` - Max/min/zero points
- `span_mm: float` - Span length (mm)
- `support_condition: str` - "simply_supported" or "cantilever"
- `loads: list[LoadDefinition]` - Applied loads
- `max_bm_knm: float` - Maximum bending moment
- `min_bm_knm: float` - Minimum bending moment
- `max_sf_kn: float` - Maximum shear force
- `min_sf_kn: float` - Minimum shear force

### SectionProperties
- `area_mm2: float`
- `ixx_mm4: float`
- `zxx_mm3: float`
- `neutral_axis_mm: float`

### PreviewPayload
- `geometry: BeamGeometry`
- `rebar: RebarLayout | None`
- `bmd: LoadDiagramResult | None`
- `checks: list[ClauseCheck]`
- `status: str`

### ValidationSummary
- `is_valid: bool`
- `issues: list[ValidationIssue]`

### CostEstimate
- `material_cost: float`
- `labor_cost: float`
- `total_cost: float`

### SensitivityResult
- `parameter: str`
- `delta_inputs: dict[str, float]`
- `delta_outputs: dict[str, float]`

### ComparisonResult
- `summary: str`
- `deltas: dict[str, float]`
- `winner: str`

### `FrameType` (StrEnum)

Type of structural frame element.

| Value | Description |
|-------|-------------|
| `BEAM` | Beam element |
| `COLUMN` | Column element |
| `BRACE` | Brace element |

---

### `BeamGeometry` (BaseModel)

Canonical beam geometry model with complete geometric definition including identification (id, label, story), 3D coordinates (point1, point2), section properties, and computed properties (length_m, is_vertical).

---

### `DesignDefaults` (BaseModel)

Default design parameters for batch processing. Applied when individual beams don't specify their own section properties.

| Field | Type | Description |
|-------|------|-------------|
| `fck_mpa` | `float` | Concrete strength (MPa) |
| `fy_mpa` | `float` | Steel yield strength (MPa) |
| `cover_mm` | `float` | Clear cover (mm) |
| `min_bar_dia_mm` | `float` | Minimum bar diameter (mm) |
| `max_bar_dia_mm` | `float` | Maximum bar diameter (mm) |
| `stirrup_dia_mm` | `float` | Stirrup diameter (mm) |

**Access via API:**
```python
from structural_lib import api
frame = api.FrameType.BEAM
geom = api.BeamGeometry(...)
defaults = api.DesignDefaults(fck_mpa=25, fy_mpa=415)
```

### 1B.1 Units Validation

```python
def validate_units(units: str) -> str
```

Returns canonical `"IS456"` or raises `UnitsValidationError`.

### 1B.2 Single Beam Pipeline

```python
def design_single_beam(
    *,
    units: str,
    beam_id: str,
    story: str,
    b_mm: float,
    D_mm: float,
    d_mm: float,
    span_mm: float,
    cover_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    mu_knm: float,
    vu_kn: float,
    case_id: str = "CASE-1",
    d_dash_mm: float = 50.0,
    asv_mm2: float = 100.0,
    pt_percent: float | None = None,
    include_detailing: bool = True,
    stirrup_dia_mm: float = 8.0,
    stirrup_spacing_start_mm: float = 150.0,
    stirrup_spacing_mid_mm: float = 200.0,
    stirrup_spacing_end_mm: float = 150.0,
    deflection_params: dict | None = None,
    crack_width_params: dict | None = None,
) -> BeamDesignOutput
```

### 1B.3 Multi-Beam Pipeline

```python
def design_multiple_beams(
    *,
    units: str,
    beams: Sequence[dict],
    include_detailing: bool = True,
) -> MultiBeamOutput
```

Each beam dictionary accepts the single-beam options, including
`include_serviceability`, `support_condition`, explicit deflection/crack-width
parameters, `pt_percent`, and the three stirrup-zone spacings. Requested checks
contribute to that beam's status and the batch pass/fail summary. Supply either
`d_mm` or a complete `EffectiveDepthBasisV1`; omit `d_mm` (or set it to `None`)
when deriving depth. `include_detailing` is selected once for the whole batch.

When detailing is requested, all joint beam producers verify that the final
bar centroids match the strength calculation depths. Mismatched or unverified
multiple-layer geometry raises `InputContractError` before an accepted combined
result is returned. To request only strength checks, use `include_detailing=False`;
`design_from_input` returns a `ComplianceReport` for either one or multiple cases.

Joint results also require generated stirrup area to cover the assumed `asv_mm2`
and each zone spacing to stay within the calculated shear limit. Smaller area
raises `DETAILING_SHEAR_AREA_MISMATCH`; excessive zone spacing raises
`DETAILING_SHEAR_SPACING_EXCEEDED`. Resubmit strength design with the actual area
and select compatible spacing; caller choices are not silently changed.

---

## 2. Flexure Module (`M06_Flexure` / `flexure.py`)

### Rectangular strength inputs

For the rectangular helpers in sections 2.1–2.4, `b` is the section width,
`d` the effective depth, `d_total` the overall depth, and `d_dash` the
compression steel depth. These dimensions use mm. `fck` and `fy` use N/mm².
`mu_knm` is the factored bending moment in kN·m. The rectangular calculations
use its magnitude. The sign and the tension face belong to the caller's
section model.

Use `calculate_mu_lim` for the singly reinforced limit and
`calculate_ast_required` for raw tension steel below that limit. The latter
leaves minimum and maximum steel checks to the caller. The design helpers
apply the steel limits and return `FlexureResult.is_safe` and structured
`errors`. In a doubly reinforced design, the compression steel has to lie
inside the limiting compression zone. See the
[runnable strength benchmarks](../cookbook/python/beam-design.md#rectangular-strength-benchmarks).

### 2.1 Calculate Limiting Moment (`Mu_Lim`)
Calculates the maximum moment a singly reinforced section can resist.

**Python:**
```python
def calculate_mu_lim(
    b: float,
    d: float,
    fck: float,
    fy: float
) -> float
```

### 2.2 Calculate Required Steel (`Ast_Required`)
Calculates tension steel area for a given moment. Returns `-1` if `Mu > Mu_Lim`.

**Python:**
```python
def calculate_ast_required(
    b: float,
    d: float,
    mu_knm: float,
    fck: float,
    fy: float
) -> float
```

### 2.3 Design Singly Reinforced Beam
Performs full design check including under/over-reinforced status and min/max steel checks; flags when Mu exceeds Mu_lim.

**Python:**
```python
def design_singly_reinforced(
    b: float,
    d: float,
    d_total: float,
    mu_knm: float,
    fck: float,
    fy: float
) -> FlexureResult
```

### 2.4 Design Doubly Reinforced Beam
Designs a beam that can be singly or doubly reinforced. If `Mu > Mu_lim`, calculates compression steel (`Asc`) and additional tension steel.

**Python:**
```python
def design_doubly_reinforced(
    b: float,
    d: float,
    d_dash: float,
    d_total: float,
    mu_knm: float,
    fck: float,
    fy: float
) -> FlexureResult
```

**Return Type (`FlexureResult`):**
| Field | Type | Description |
|-------|------|-------------|
| `Mu_lim` | float | Limiting moment for singly reinforced design (kN·m) |
| `Ast_required` | float | Required tension steel area (mm²) |
| `Asc_required` | float | Required compression steel area (mm²) |
| `pt_provided` | float | Percentage corresponding to the calculated tension steel area |
| `section_type` | Enum | Classification. The doubly reinforced result retains the legacy `OVER_REINFORCED` label. Read `is_safe` for the design outcome. |
| `xu` | float | Actual neutral axis depth (mm) |
| `xu_max` | float | Max neutral axis depth (mm) |
| `is_safe` | bool | True if design is valid |
| `errors` | list | Structured validation and design issues |

---

### 2.5 Calculate Limiting Moment (Flanged)
Calculates the limiting moment of resistance for a T-beam section.

**Python:**
```python
def calculate_mu_lim_flanged(
    bw: float,
    bf: float,
    d: float,
    Df: float,
    fck: float,
    fy: float
) -> float
```

### 2.6 Design Flanged Beam
Designs a flanged beam (T-beam). Handles neutral axis in flange (rectangular behavior), neutral axis in web (singly reinforced T), and doubly reinforced T-beams.

**Python:**
```python
def design_flanged_beam(
    bw: float,
    bf: float,
    d: float,
    Df: float,
    d_total: float,
    mu_knm: float,
    fck: float,
    fy: float,
    d_dash: float = 50.0
) -> FlexureResult
```

### 2.7 Effective Flange Width Helper
Calculates effective flange width per IS 456 Cl 23.1.2 using explicit geometry.

**Python:**
```python
def calculate_effective_flange_width(
    *,
    bw_mm: float,
    span_mm: float,
    df_mm: float,
    flange_overhang_left_mm: float,
    flange_overhang_right_mm: float,
    beam_type: BeamType | str,
) -> float
```

---

## 3. Shear Module (`M07_Shear` / `shear.py`)

### 3.1 Calculate Nominal Shear Stress (`Tv`)
Returns `1000 * abs(vu_kn) / (b * d)` in N/mm². The factored shear is in kN
and both dimensions are in mm. The dimensions must be positive. An input
that is a boolean, non-finite or non-numeric raises `ValueError`.

**Python:**
```python
def calculate_tv(
    vu_kn: float,
    b: float,
    d: float
) -> float
```

### 3.2 Design Shear Reinforcement
The rectangular vertical-stirrup check evaluates the concrete stress limit,
required stirrup contribution, and practical spacing. `vu_kn` is the
factored shear in kN. `b` and `d` are the width and effective depth in mm.
`fck` is the concrete strength and `fy` is the stirrup yield strength in
N/mm². `asv` is the total area of active stirrup legs in mm². `pt` is the
continuing longitudinal tension steel percentage for Table 19.

- The supported Table 19 domain is 15–40 N/mm² and 0.15–3.0% steel. The
  public check rejects values outside that domain and interpolates steel
  percentages in the nearest lower concrete grade column.
- The link strength used in the calculation is capped at 415 N/mm².
  A nominal stress above the Table 20 limit returns an unsafe result.
- `av_mm` defaults to `None`. Supply a positive distance in mm from the
  support face to the nearest edge of a concentrated load when the
  near-support enhancement applies.

**Python:**
```python
def design_shear(
    vu_kn: float,
    b: float,
    d: float,
    fck: float,
    fy: float,
    asv: float,
    pt: float,
    av_mm: float | None = None
) -> ShearResult
```

**Return Type (`ShearResult`):**
| Field | Type | Description |
|-------|------|-------------|
| `tau_v` | float | Nominal shear stress (N/mm²) |
| `tau_c` | float | Design shear strength of concrete (N/mm²) |
| `tau_c_max` | float | Maximum shear stress limit (N/mm²) |
| `Vus` | float | Required shear contribution from stirrups (kN) |
| `spacing` | float | Governing stirrup spacing (mm) |
| `is_safe` | bool | Outcome of the evaluated shear and spacing checks |
| `errors` | tuple | Structured issues. Inspect the severity and code. |

---

### `enhanced_shear_strength_is456(fck_nmm2, pt_percent, d_mm, av_mm) → float`

Enhanced design shear strength for sections close to supports.

| Param | Type | Description |
|-------|------|-------------|
| `fck_nmm2` | `float` | Concrete strength (N/mm²) |
| `pt_percent` | `float` | Tension steel percentage |
| `d_mm` | `float` | Effective depth (mm) |
| `av_mm` | `float` | Distance from face of support to load point (mm) |

**Returns:** `float` — Enhanced shear strength τc' (N/mm²)

The helper uses IS 456 Cl 40.5.1 and caps the enhanced stress at the Table 20
limit. The caller checks the support-face stress and anchorage conditions
before applying the enhancement. [IS 456 near-support provisions](https://wriddodoti.gov.np/uploads/blog/20230331071217_IS-456-with-all-ammendments.pdf#page=75)

**Usage:**
```python
tc_enhanced = api.enhanced_shear_strength_is456(fck_nmm2=25, pt_percent=1.0, d_mm=450, av_mm=200)
```

---

## 3A. Torsion Module (`torsion.py`) — IS 456 Clause 41

Design for combined torsion, shear, and flexure per IS 456:2000 Clause 41.

### 3A.1 Calculate Equivalent Shear (Cl. 41.3.1)
Uses nonnegative factored action magnitudes. For the units in the signature,
$V_e = V_u + 1.6 \times 1000 T_u / b$ gives kN.

**Python:**
```python
def calculate_equivalent_shear(
    vu_kn: float,  # Applied shear (kN)
    tu_knm: float, # Applied torsion (kN·m)
    b: float       # Beam width (mm)
) -> float        # Equivalent shear Ve (kN)
```

### 3A.2 Calculate Equivalent Moment (Cl. 41.4.2)
Computes equivalent bending moment accounting for torsion: $M_e = M_u + M_t$ where $M_t = \frac{T_u \times (1 + D/b)}{1.7}$

**Python:**
```python
def calculate_equivalent_moment(
    mu_knm: float, # Applied moment (kN·m)
    tu_knm: float, # Applied torsion (kN·m)
    d: float,      # Effective depth (mm)
    b: float,      # Beam width (mm)
    D_mm: float | None = None,
) -> float        # Equivalent moment Me (kN·m)
```

Supply the actual overall depth `D_mm` for the equivalent moment.
Omitting it uses the deprecated assumption `d + 50` mm.

### 3A.3 Calculate Torsion Shear Stress (Cl. 41.3)
Converts equivalent shear from kN to N before dividing by `b * d` in mm².

**Python:**
```python
def calculate_torsion_shear_stress(
    ve_kn: float,  # Equivalent shear (kN)
    b: float,      # Beam width (mm)
    d: float       # Effective depth (mm)
) -> float        # Equivalent shear stress (N/mm²)
```

### 3A.4 Calculate Torsion Stirrup Area (Cl. 41.4.3)
Returns the torsion component, shear component and governing total in
mm²/mm. The sum uses $10^6T_u/[b_1d_1(0.87f_y)]$ and
$1000V_u/[2.5d_1(0.87f_y)]$. The total also meets the equivalent-shear
minimum $\max(0, (\tau_{ve}-\tau_c)b/(0.87f_y))$.

**Python:**
```python
def calculate_torsion_stirrup_area(
    tu_knm: float, # Applied torsion (kN·m)
    vu_kn: float,  # Applied shear (kN)
    b: float,      # Beam width (mm)
    d: float,      # Effective depth (mm)
    b1: float,     # Width between longitudinal corner-bar centres (mm)
    d1: float,     # Depth between longitudinal corner-bar centres (mm)
    fy: float,     # Stirrup yield strength (N/mm²)
    tc: float      # Design shear strength of concrete (N/mm²)
) -> tuple[float, float, float]  # Torsion, shear and governing total (mm²/mm)
```

### 3A.5 Calculate Longitudinal Torsion Steel (Cl. 41.4.2.1)
The retained scalar helper returns zero at zero torsion. Nonzero torsion
raises `TORSION_LONGITUDINAL_BASIS_REQUIRED`. Use `design_torsion` with
the actual equivalent-moment section inputs to evaluate longitudinal steel.

**Python:**
```python
def calculate_longitudinal_torsion_steel(
    tu_knm: float, # Applied torsion (kN·m)
    vu_kn: float,  # Applied shear (kN)
    b1: float,     # Width between longitudinal corner-bar centres (mm)
    d1: float,     # Depth between longitudinal corner-bar centres (mm)
    fy: float,     # Steel yield strength (N/mm²)
    sv: float      # Stirrup spacing (mm)
) -> float        # Longitudinal steel Al (mm²)
```

### 3A.6 Bounded Torsion Utility

Uses explicit factored magnitudes, solid rectangular section dimensions and
reinforcement geometry. Supply the longitudinal
`corner_bar_centres_mm=(b1, d1)` and `d_opposite_mm`. Their null signature
defaults report a missing geometry basis when omitted. The transverse
grade defaults to `fy` when omitted. Use the [physical member check](../cookbook/python/physical-torsion-member.md)
to qualify actual links, bar placement and signed load transfer.

**Python:**
```python
def design_torsion(
    tu_knm: float,       # Applied torsion (kN·m)
    vu_kn: float,        # Applied shear (kN)
    mu_knm: float,       # Applied moment (kN·m)
    b: float,            # Beam width (mm)
    D: float,            # Overall depth (mm)
    d: float,            # Effective depth (mm)
    fck: float,          # Concrete strength (N/mm²)
    fy: float,           # Steel yield strength (N/mm²)
    cover: float,        # Clear cover (mm)
    stirrup_dia: float = 8, # Stirrup diameter (mm)
    pt: float = 1.0,     # Tension steel percentage
    *,
    fy_transverse_nmm2: float | None = None,
    corner_bar_centres_mm: tuple[float, float] | None = None,
    d_opposite_mm: float | None = None,
) -> TorsionResult
```

**Return Type (`TorsionResult`):**
| Field | Type | Description |
|-------|------|-------------|
| `Tu_knm`, `Vu_kn`, `Mu_knm` | float | Applied torsion and bending (kN·m) and shear (kN) |
| `Ve_kn` | float | Equivalent shear force (kN) |
| `Me_knm`, `Me_opposite_knm` | float | Primary and opposite-face equivalent bending magnitudes (kN·m) |
| `tau_ve`, `tau_c`, `tau_c_max` | float | Equivalent shear stress, concrete shear resistance and maximum shear limit (N/mm²) |
| `Asv_torsion`, `Asv_shear`, `Asv_total` | float | Torsion, shear and governing link area per spacing (mm²/mm) |
| `stirrup_spacing` | float | Designed stirrup spacing (mm) |
| `Al_torsion`, `Ast_opposite_mm2` | float | Longitudinal demand including torsion and the opposite-face steel requirement (mm²) |
| `is_safe` | bool | True when the bounded required-reinforcement calculation passes |
| `requires_closed_stirrups` | bool | Closed-link requirement reported by this calculation |
| `fy_transverse_nmm2`, `corner_bar_centres_mm` | optional | Actual transverse steel grade and longitudinal corner-centre dimensions |
| `clause_refs` | mapping | Source clause references for the reported calculation |
| `errors` | list | List of structured errors/warnings |

**Example:**
```python
from math import isclose
from structural_lib.codes.is456.beam.torsion import design_torsion

result = design_torsion(
    tu_knm=10, vu_kn=75, mu_knm=150,
    b=300, D=500, d=457, fck=25, fy=500, cover=25,
    corner_bar_centres_mm=(214, 414), d_opposite_mm=457,
)

assert result.is_safe
assert isclose(result.Ve_kn, 128.33333333333334, abs_tol=1e-9)
assert result.stirrup_spacing == 150
```

The result type is also available as `api.TorsionResult`.

---

## 4. Ductile Detailing Module (`M10_Ductile` / `ductile.py`)

### 4.1 Check Beam Ductility
Checks section geometry and returns IS 13920:2016 reinforcement requirements.
This helper receives no installed reinforcement and cannot verify compliance.

**Python:**
```python
def check_beam_ductility(
    b: float,
    D: float,
    d: float,
    fck: float,
    fy: float,
    min_long_bar_dia: float
) -> DuctileBeamResult
```

**Return Type (`DuctileBeamResult`):**
| Field | Type | Description |
|-------|------|-------------|
| `is_geometry_valid` | bool | The supported geometry requires b >= 200 mm and b/D > 0.3 |
| `min_pt` | float | Minimum steel per face as a percentage of bD (Cl 6.2.1) |
| `max_pt` | float | Maximum steel per face as a percentage of bD (2.5%) |
| `confinement_spacing` | float | Max hoop spacing in plastic hinge zone (mm) |
| `remarks` | str | Compliance status or error details |

### 4.2 Helper Functions
- `check_geometry(b, D)`
- `get_min_tension_steel_percentage(fck, fy)`
- `calculate_confinement_spacing(d, min_long_bar_dia)`

---

## 5. Serviceability Module (`serviceability.py`) (v0.8 Level A + v0.9.7 Level B)

**Status:** Level A (span/depth ratio) in v0.8, Level B (curvature-based deflection) in v0.9.7.

### 5.1 Deflection Check (Span/Depth Method) — Level A

**Units:**
- `span_mm`, `d_mm`: **mm**

**Python:**
```python
def check_deflection_span_depth(
        *,
        span_mm: float,
        d_mm: float,
        support_condition: SupportCondition | str = SupportCondition.SIMPLY_SUPPORTED,
        base_allowable_ld: float | None = None,
        mf_tension_steel: float | None = None,
        mf_compression_steel: float | None = None,
        mf_flanged: float | None = None,
) -> DeflectionResult
```

**Behavior (Level A):**
- Computes `L/d` and compares to `allowable L/d`.
- `allowable L/d` is computed as:
    $$\text{allowable} = \text{base} \times mf_{tension} \times mf_{compression} \times mf_{flanged}$$
- If base/modifiers are not provided, the result records explicit assumptions.
- Above 10 m, the default simple and continuous limits scale by
  `10000 / span_mm`. A caller-supplied base remains explicit. Long
  cantilevers require a calculated deflection check.
- The screening inputs and modification factors must be finite and positive.

### 5.2 Crack Width Check (Annex-F-style Estimate)

**Units:**
- Geometry inputs: **mm**
- `fs_service_nmm2`: **N/mm²**
- Result crack width: **mm**

**Python:**
```python
def check_crack_width(
        exposure_class: str = "moderate",
        limit_mm: float | None = None,
        acr_mm: float | None = None,
        cmin_mm: float | None = None,
        h_mm: float | None = None,
        x_mm: float | None = None,
        epsilon_m: float | None = None,
        fs_service_nmm2: float | None = None,
        es_nmm2: float = 200000.0,
        *,
        fy_nmm2: float | None = None,
        d_mm: float | None = None,
        cracking_harmful: bool = False,
) -> CrackWidthResult
```

**Behavior (Level A):**
- Computes an Annex-F-style crack width estimate using the configured inputs.
- For acceptance supply mean surface strain `epsilon_m`, service stress
  `fs_service_nmm2`, steel grade `fy_nmm2` and effective depth `d_mm`.
  An estimate from stress alone remains diagnostic. Check
  `computed["applicable"]` before using a numerical width.
- The library profile uses 0.3 mm for mild exposure, 0.2 mm for moderate
  or severe exposure or harmful cracking, and 0.1 mm for very severe
  or extreme exposure. Stricter limits govern. Service stress above
  0.8 fy, inconsistent geometry and excessive mean strain block acceptance.
- If required parameters are missing, returns `is_ok=False` with a clear remark (no guessing).
- `acr_mm` is the distance from the point considered to the nearest bar surface (mm).

**Return Types:**
- `DeflectionResult`: contains `is_ok`, `remarks`, `support_condition`, and `inputs/computed/assumptions` payloads.
- `CrackWidthResult`: contains `is_ok`, `remarks`, `exposure_class`, and `inputs/computed/assumptions` payloads.
### 5.3 Deflection Check (Curvature-Based) — Level B (v0.9.7+)

Computes immediate Annex C deflection where the supplied geometry and
service-load basis are supported. The long-term disposition stays
`HOLD_UNSUPPORTED` because a single moment and duration do not define
separate sustained action and shrinkage evidence.

**Units:**
- Dimensions: **mm**
- Moments: **kN·m**
- Areas: **mm²**
- Stresses: **N/mm²**

**Python:**
```python
def check_deflection_level_b(
    *,
    b_mm: float,
    D_mm: float,
    d_mm: float,
    span_mm: float,
    ma_service_knm: float,
    ast_mm2: float,
    fck_nmm2: float,
    support_condition: SupportCondition | str = SupportCondition.SIMPLY_SUPPORTED,
    asc_mm2: float = 0.0,
    duration_months: int = 60,
    deflection_limit_ratio: float = 250.0,
    es_nmm2: float = 200000.0,
) -> DeflectionLevelBResult
```

**Behavior (Level B):**
- Computes cracking moment $M_{cr}$ per IS 456 Annex C
- Calculates gross moment of inertia $I_{gross} = bD^3/12$
- Calculates cracked moment of inertia $I_{cr}$ using transformed section analysis
- Uses the bounded Annex C-2.1 effective inertia with the cracked neutral
  axis and lever arm of a singly reinforced rectangular section.
- Resolves immediate elastic deflection for simply supported UDL or a
  cantilever end load. The result records the specified displacement limit.
- Retains `duration_months` for compatibility. Read the immediate output
  and `computed["status"]` before using the result.

**Return Type:**
- `DeflectionLevelBResult`: dataclass containing:
  - `mcr_knm`: Cracking moment (kN·m)
  - `igross_mm4`: Gross moment of inertia (mm⁴)
  - `icr_mm4`: Cracked moment of inertia (mm⁴)
  - `ieff_mm4`: Effective moment of inertia (mm⁴)
  - `delta_short_mm`: Short-term deflection (mm)
  - `delta_long_mm`, `delta_total_mm`: Infinity sentinels for the held terms
  - `delta_limit_mm`: Allowable deflection (mm)
  - `long_term_factor`: Retained compatibility field
  - `is_ok`: False because the final deflection is held
  - `remarks`: Status description

### 5.4 Level B Helper Functions

```python
def calculate_cracking_moment(
    *,
    b_mm: float,
    D_mm: float,
    fck_nmm2: float,
    yt_mm: float | None = None,  # Distance to tension fiber; defaults to D/2
) -> float  # Returns Mcr in kN·m

def calculate_gross_moment_of_inertia(
    *,
    b_mm: float,
    D_mm: float,
) -> float  # Returns Igross in mm⁴

def calculate_cracked_moment_of_inertia(
    *,
    b_mm: float,
    d_mm: float,
    ast_mm2: float,
    fck_nmm2: float,
    es_nmm2: float = 200000.0,
) -> float  # Returns Icr in mm⁴

def calculate_effective_moment_of_inertia(
    *,
    mcr_knm: float,
    ma_knm: float,  # Service moment
    igross_mm4: float,
    icr_mm4: float,
    d_mm: float | None = None,
    x_mm: float | None = None,
) -> float  # Returns Ieff in mm⁴

def get_long_term_deflection_factor(
    *,
    duration_months: int = 60,
    asc_mm2: float = 0.0,
    b_mm: float = 0.0,
    d_mm: float = 0.0,
) -> float  # Legacy empirical multiplier; outside the Annex C method

def calculate_short_term_deflection(
    *,
    ma_knm: float,  # Service moment
    span_mm: float,
    ieff_mm4: float,
    fck_nmm2: float,  # Used to compute Ec internally
    support_condition: SupportCondition | str = SupportCondition.SIMPLY_SUPPORTED,
) -> float  # Returns delta_short in mm
```

### 5.5 Deflection Check (Separate Creep/Shrinkage) — Level C (v0.17.6+)

Level C estimates ultimate Annex C deflection for a singly reinforced
rectangular section with same-direction service actions. It supports a
simply supported UDL and a cantilever end load. Use the
[finite-age history workflow](../cookbook/python/beam-finite-service-history.md)
when supplying dated material history and a separate after-finishes check.

**Units:**
- Dimensions: **mm**
- Moments: **kN·m**
- Areas: **mm²**
- Stresses: **N/mm²**
- Curvatures: **1/mm**

**Python:**
```python
def check_deflection_level_c(
    *,
    b_mm: float,
    D_mm: float,
    d_mm: float,
    span_mm: float,
    ma_sustained_knm: float,
    ma_live_knm: float = 0.0,
    ast_mm2: float,
    fck_nmm2: float,
    support_condition: SupportCondition | str = SupportCondition.SIMPLY_SUPPORTED,
    asc_mm2: float = 0.0,
    age_at_loading_days: int = 28,
    relative_humidity_percent: float = 50.0,
    shrinkage_strain: float = 0.0003,  # εcs, typical 0.0003
    deflection_limit_ratio: float = 250.0,
    es_nmm2: float = 200000.0,
) -> DeflectionLevelCResult
```

**Behavior (Level C):**
- Selects a source default ultimate creep coefficient at loading ages 7,
  28 or 365 days. Humidity is recorded as context.
- Calculates shrinkage curvature φsh from εcs and steel ratios
- Computes separate deflection components:
  - **Immediate:** From total service moment using Ieff
  - **Creep:** From the difference between permanent-load deflections
    computed at the effective long-term and initial concrete moduli
  - **Shrinkage:** From curvature × K × L² (K depends on support condition)
- Total deflection: δtotal = δimmediate + δcreep + δshrinkage
- Checks against limit L/250 (configurable)

**Return Type:**
- `DeflectionLevelCResult`: dataclass containing:
  - `mcr_knm`: Cracking moment (kN·m)
  - `igross_mm4`: Gross moment of inertia (mm⁴)
  - `icr_mm4`: Cracked moment of inertia (mm⁴)
  - `ieff_mm4`: Effective moment of inertia (mm⁴)
  - `delta_immediate_mm`: Immediate deflection (mm)
  - `delta_creep_mm`: Creep deflection component (mm)
  - `delta_shrinkage_mm`: Shrinkage deflection component (mm)
  - `delta_total_mm`: Total deflection (mm)
  - `delta_limit_mm`: Allowable deflection (mm)
  - `creep_coefficient`: θ value used
  - `shrinkage_curvature`: φsh value used (1/mm)
  - `is_ok`: Whether total deflection is within limit
  - `remarks`: Status description

**Example:**
```python
from structural_lib.codes.is456 import serviceability

result = serviceability.check_deflection_level_c(
    b_mm=300,
    D_mm=500,
    d_mm=450,
    span_mm=6000,
    ma_sustained_knm=14.0,
    ma_live_knm=21.0,
    ast_mm2=1200,
    fck_nmm2=25,
    age_at_loading_days=7,
    relative_humidity_percent=50.0,
    shrinkage_strain=0.0003,
)

print(f"Immediate: {result.delta_immediate_mm:.1f} mm")
print(f"Creep: {result.delta_creep_mm:.1f} mm")
print(f"Shrinkage: {result.delta_shrinkage_mm:.1f} mm")
print(f"Total: {result.delta_total_mm:.1f} mm (limit: {result.delta_limit_mm:.1f} mm)")
assert result.is_ok
assert abs(result.delta_total_mm - 4.991220776835531) < 1e-9
```

### 5.6 Level C Helper Functions

```python
def get_creep_coefficient(
    *,
    age_at_loading_days: int = 28,
    relative_humidity_percent: float = 50.0,
    notional_size_mm: float = 150.0,
) -> float  # Returns the default ultimate θ for 7, 28 or 365 days

def calculate_shrinkage_curvature(
    *,
    eps_cs: float = 0.0003,
    d_mm: float,
    ast_mm2: float,
    asc_mm2: float = 0.0,
    b_mm: float,
    es_nmm2: float = 200000.0,
    fck_nmm2: float = 25.0,
    D_mm: float | None = None,
) -> float  # Returns φsh in 1/mm

def calculate_creep_deflection(
    *,
    delta_sustained_mm: float,
    creep_coefficient: float,
    delta_long_term_mm: float | None = None,
) -> float  # Returns δcreep in mm

def calculate_shrinkage_deflection(
    *,
    phi_sh: float,
    span_mm: float,
    support_condition: SupportCondition | str = SupportCondition.SIMPLY_SUPPORTED,
) -> float  # Returns δshrinkage in mm (uses K×L² formula)
```

For cracked effective inertia, supply `0 < x_mm < d_mm`. The shrinkage
curvature helper requires overall `D_mm` and a qualified tension-minus-
compression steel percentage of at least 0.25. Pass the recomputed
permanent-load `delta_long_term_mm` to obtain the additional creep
deflection. The shrinkage deflection helper supports simply supported and
cantilever restraints.

---
## 6. Compliance Checker (`compliance.py`) (v0.8+)
**Goal:** One-click verdict across checks with clear “why fail” remarks.

### 6.1 Multi-Case Compliance Report

**Inputs:** already-factored per-case actions.

**Units:**
- `mu_knm`: **kN·m**
- `vu_kn`: **kN**
- `b_mm`, `D_mm`, `d_mm`, `d_dash_mm`: **mm**
- `fck_nmm2`, `fy_nmm2`: **N/mm²**

**Python:**
```python
def check_compliance_report(
        *,
        cases: Sequence[dict],
        b_mm: float,
        D_mm: float,
        d_mm: float,
        fck_nmm2: float,
        fy_nmm2: float,
        d_dash_mm: float = 50.0,
        asv_mm2: float = 100.0,
        pt_percent: float | None = None,
        deflection_defaults: dict | None = None,
        crack_width_defaults: dict | None = None,
) -> ComplianceReport
```

**Behavior (MVP):**
- Runs flexure + shear for each case.
- Optionally runs deflection/crack checks when the corresponding defaults/params are provided.
- Determines a deterministic governing case using utilization ratios (demand/limit):
    - flexure: $|Mu|/Mu_{lim}$
    - shear: $\tau_v/\tau_{c,max}$
    - deflection: $(L/d)/(allowable\ L/d)$
    - crack width: $w_{cr}/w_{lim}$
- Governing case is the case with the highest utilization vector (sorted descending). Exact ties are broken by input order.

**Outputs:**
- `ComplianceReport.summary`: compact, Excel-friendly dict containing `num_cases`, `num_failed_cases`, governing identifiers, and per-check max utilizations.

---

## 4. Excel User Defined Functions (UDFs)
Implemented in `M09_UDFs.bas` for direct worksheet use.

| Function | Description | Returns |
|----------|-------------|---------|
| `IS456_MuLim(b, d, fck, fy)` | Limiting Moment of Resistance | kN·m |
| `IS456_AstRequired(b, d, Mu, fck, fy)` | Required Tension Steel | mm² or "Over-Reinforced" |
| `IS456_ShearSpacing(Vu, b, d, fck, fy, Asv, pt)` | Stirrup Spacing | mm or "Unsafe..." |
| `IS456_MuLim_Flanged(bw, bf, d, Df, fck, fy)` | Limiting Moment (T-Beam) | kN·m |
| `IS456_Design_Rectangular(...)` | Full Design (Singly/Doubly) | Array [Ast, Asc, Xu, Status] |
| `IS456_Design_Flanged(...)` | Full Design (T-Beam) | Array [Ast, Asc, Xu, Status] |
| `IS456_Check_Ductility(b, D, d, fck, fy, db)` | IS 13920 Compliance Check | "Compliant" or Error Msg |
| `IS456_Tc(fck, pt)` | Table 19 Shear Strength | N/mm² |
| `IS456_TcMax(fck)` | Table 20 Max Shear Stress | N/mm² |

---

## 5. Integration Module (`M13_Integration.bas`)

This module handles data import from external analysis software (ETABS) into the BEAM_INPUT table.

### 5.1 Import ETABS Data
**VBA:**
```vba
Public Sub Import_ETABS_Data()
```
- Opens file picker (Mac/Windows compatible) or falls back to InputBox.
- Parses CSV with robust handling of quoted values and header aliases.
- Groups data by beam (Story|Label) and aggregates forces into Start/Mid/End buckets.
- Falls back to sample data if no file is selected.

### 5.2 Generate Sample ETABS CSV
**VBA:**
```vba
Public Sub Generate_Sample_ETABS_CSV()
```
- Creates a sample ETABS-style CSV file for testing.
- Outputs: Story, Label, Station, M3, V2, Output Case columns.

### 5.3 Header Normalization
The module recognizes these header aliases:
| Standard | Aliases Recognized |
|----------|-------------------|
| `Story` | `Story`, `Story Name` |
| `Label` | `Label`, `Beam` |
| `Station` | `Station`, `Dist` |
| `M3` | `M3`, `Moment` |
| `V2` | `V2`, `Shear` |
| `Output Case` | `Case`, `Combo` |

### 5.4 Bucket Aggregation Logic
Forces are aggregated into three zones based on station position:
| Zone | Station Range | Use Case |
|------|--------------|----------|
| Start | 0% – 20% of span | Support hogging moment |
| Mid | 20% – 80% of span | Midspan sagging moment |
| End | 80% – 100% of span | Support hogging moment |

Within each bucket, the value with maximum absolute magnitude is selected (preserving sign).

---

## 6. Reporting Module (`M14_Reporting.bas`)

This module generates the Beam Schedule from design output.

### 6.1 Generate Beam Schedule
**VBA:**
```vba
Public Sub Generate_Beam_Schedule()
```
- Reads from `tbl_BeamDesign` on BEAM_DESIGN sheet.
- Writes to `tbl_BeamSchedule` on BEAM_SCHEDULE sheet.
- Auto-sorts input by Story/ID before grouping.
- Uses dynamic column lookup for robustness.

### 6.2 Schedule Output Format
| Column | Description |
|--------|-------------|
| Story | Story identifier |
| ID | Beam identifier |
| Size | `bxD` (e.g., "230x450") |
| Bot-Start, Bot-Mid, Bot-End | Bottom steel pattern |
| Top-Start, Top-Mid, Top-End | Top steel pattern |
| Stir-Start, Stir-Mid, Stir-End | Stirrup specification |

### 6.3 Bar Pattern Conversion
`Get_Bar_Pattern(area)` converts steel area to practical notation:
| Area Range | Bar Diameter | Example Output |
|------------|--------------|----------------|
| < 300 mm² | 12 mm | "3-12 (#280)" |
| 300–800 mm² | 16 mm | "3-16 (#600)" |
| 800–1500 mm² | 20 mm | "3-20 (#942)" |
| > 1500 mm² | 25 mm | "4-25 (#1963)" |

### 6.4 Steel Placement Logic
Based on moment sign:
- **Negative Mu (Hogging):** Tension at top → `Ast` placed in Top row.
- **Positive Mu (Sagging):** Tension at bottom → `Ast` placed in Bottom row.

---

## 7. Usage Examples

### 7.1 Python Example
```python
from structural_lib.flexure import design_singly_reinforced

# Evaluate required steel at a factored moment of 100 kN·m
result = design_singly_reinforced(
    b=230,
    d=450,
    d_total=500,
    mu_knm=100.0,
    fck=25,
    fy=500
)

assert result.is_safe
print(f"Required tension steel {result.Ast_required:.2f} mm²")
```

---

## 8. Ductile Detailing (IS 13920:2016) — `ductile.py` / `M10_Ductile.bas`

### 8.1 Geometry Check
**Python:**
```python
check_geometry(b: float, D: float) -> tuple[bool, str, list[DesignError]]
```
- The Python profile requires b ≥ 200 mm and b/D > 0.3.

**VBA:**
```vba
Public Function Check_Geometry(b As Double, D As Double, ByRef ErrorMsg As String) As Boolean
```

### 8.2 Minimum/Maximum Tension Steel
**Python:**
```python
get_min_tension_steel_percentage(fck: float, fy: float) -> float  # returns %
get_max_tension_steel_percentage() -> float  # 2.5%
```

**VBA:**
```vba
Public Function Get_Min_Tension_Steel_Percentage(fck As Double, fy As Double) As Double
Public Function Get_Max_Tension_Steel_Percentage() As Double
```

### 8.3 Confinement Spacing (Plastic Hinge Zones)
**Python:**
```python
calculate_confinement_spacing(d: float, min_long_bar_dia: float) -> float  # mm
```
The Python end limit is `min(d/4, 6 × db_min, 100 mm)` under IS 13920:2016
Cl. 6.3.5 with Amendment 1. Use the smallest actual longitudinal diameter.
The first link is within 50 mm of the joint face. The middle pitch is
limited to d/2. Cl. 6.3.1 with Amendment 1 requires a straight hook tail
of at least the larger of 8 link diameters and 75 mm.

**VBA:**
```vba
Public Function Calculate_Confinement_Spacing(d As Double, min_long_bar_dia As Double) As Double
```

### 8.4 Aggregate Check
**Python:**
```python
check_beam_ductility(
    b: float, D: float, d: float,
    fck: float, fy: float,
    min_long_bar_dia: float
) -> DuctileBeamResult
```

**VBA:**
```vba
Public Function Check_Beam_Ductility( _
    b As Double, D As Double, d As Double, _
    fck As Double, fy As Double, _
    min_long_bar_dia As Double _
) As DuctileBeamResult
```

**DuctileBeamResult Fields:**
| Field | Type | Description |
|-------|------|-------------|
| `is_geometry_valid` | bool | Geometry check result |
| `min_pt` | float | Minimum tension steel (%) |
| `max_pt` | float | Maximum tension steel (%) |
| `confinement_spacing` | float | Max hoop spacing in hinge zone (mm) |
| `remarks` | str | "Compliant" or reason for failure |

### 7.2 VBA Example
```vba
Sub TestBeam()
    Dim res As FlexureResult
    ' Design for 150 kNm
    res = Design_Singly_Reinforced(230, 450, 500, 150, 25, 500)

    If res.IsSafe Then
        Debug.Print "Ast Required: " & res.Ast_Required
    Else
        Debug.Print "Design Failed: " & res.ErrorMessage
    End If
End Sub
```

### 7.3 Worked Examples (Reference Values)

Use these to sanity-check outputs (within typical rounding tolerance: ±0.5 kN·m for moments, ±1% for areas/stresses, spacing capped to code limits).

1) **Flexure — singly reinforced**
- Inputs: b=230 mm, d=450 mm, D=500 mm, Mu=150 kN·m, fck=25, fy=500.
- Expected: Mu_lim ≈ 163 kN·m; Ast_required ≈ 1040–1100 mm²; Pt ≈ 1.0–1.1%; xu_max = 0.46d.

2) **Shear — stirrups required**
- Inputs: b=230 mm, d=450 mm, Vu=100 kN, fck=20, fy_stirrup=415, pt=1.0%, 2-legged 8 mm stirrups (Asv≈100.5 mm²).
- Expected: τv ≈ 0.97 N/mm²; τc (M20, pt=1.0%) = 0.62 N/mm²; τv < τc,max=2.8; Vus ≈ 35–36 kN; spacing governed by max limits → 300 mm.

3) **Shear — unsafe section**
- Inputs: b=230 mm, d=450 mm, Vu=300 kN, fck=20, fy_stirrup=415, pt=1.0%, Asv=100.5 mm².
- Expected: τv ≈ 2.9 N/mm² > τc,max=2.8 → DesignStatus/remarks indicate section inadequate (increase b or d).

4) **Flexure — minimum steel governed**
- Inputs: b=230 mm, d=450 mm, D=500 mm, Mu=5 kN·m, fck=20, fy=415.
- Expected: Ast_min = 0.85*b*d/fy ≈ 212 mm²; result should return Ast = Ast_min with a “Minimum steel” note.
---

## 9. Detailing Module (`detailing.py`) — v0.7+

Calculates reinforcement detailing parameters per IS 456:2000 and SP 34:1987.

### 9.1 Development Length
**Python:**
```python
def calculate_development_length(
    bar_dia: float,
    fck: float,
    fy: float,
    bar_type: str = "deformed",
    stress_ratio: float = 0.87,
) -> float
```

Pass a positive bar diameter in mm and concrete and steel strengths in N/mm².
`bar_type` selects plain or deformed bars. `stress_ratio` supplies σs/fy.
The result uses `φ × σs / (4 × τbd)` on the tension bond-stress basis and
rounds to the nearest mm for display. Use the unrounded primitive in
[Anchorage Functions](#921-anchorage-functions-v0175) for an exact tension
requirement. The explicit `beam.development_length` operation accepts
`StressState.COMPRESSION` and applies the compression bond basis.

### 9.2 Lap Length
**Python:**
```python
def calculate_lap_length(
    bar_dia: float,
    fck: float,
    fy: float,
    bar_type: str = "deformed",
    splice_percent: float = 50.0,
    is_seismic: bool = False,
    in_tension: bool = True,
) -> float
```

Use the same diameter, material units and bar types as for development
length. The routine rounds the lap up to a whole mm. A tension lap uses
`Ld`, `1.3 × Ld` above 50% spliced, or `1.5 × Ld` with `is_seismic=True`,
with a minimum of 30 diameters. With `in_tension=False`, the routine uses
the compression development length and a minimum of 24 diameters.

### 9.2.1 Anchorage Functions (v0.17.5+)

**Hook Dimensions:**
```python
@dataclass
class HookDimensions:
    hook_type: str            # "90", "135", "180"
    bar_dia: float            # mm
    internal_radius: float    # mm
    extension: float          # mm (straight after bend)
    equivalent_length: float  # mm (anchorage credit)
    total_length: float       # mm (bar consumed)

def get_min_bend_radius(
    bar_dia: float,
    bar_type: str = "deformed"
) -> float  # Returns minimum internal radius (mm)

def calculate_standard_hook(
    bar_dia: float,
    hook_type: str = "180",   # "90", "135", "180"
    bar_type: str = "deformed"
) -> HookDimensions
```

**Existing geometry convention:**
- 180° hook: 4φ (min 65mm)
- 135° hook: 6φ (seismic requirement)
- 90° hook: 12φ

**Normalized anchorage value per Cl. 26.2.2.1:** 4φ per 45-degree bend,
capped at 16φ. A standard 180-degree U-hook receives 16φ. This anchorage
value is independent of the design-bond-stress bar type.

**Exact Compliance Primitive:**
```python
def calculate_development_length_unrounded(
    bar_dia: float,
    fck: float,
    fy: float,
    bar_type: str = "deformed",
    stress_ratio: float = 0.87,
    *,
    in_compression: bool = False,
) -> float

def evaluate_tension_bar_anchorage_v1(
    *,
    bar_dia: float,
    fck: float,
    fy: float,
    available_straight_length_mm: float,
    arrangement: Literal[
        "straight", "bend_45", "bend_90", "bend_135", "bend_180", "u_hook_180"
    ],
    bar_type: str = "deformed",
    stress_ratio: float = 0.87,
) -> TensionBarAnchorageResultV1
```

The unrounded function uses the same diameter, material, bar-type and stress
inputs as `calculate_development_length`. Set the keyword-only
`in_compression=True` to apply the 1.25 compression bond factor at the
specified stress ratio.

`api.TensionBarAnchorageResultV1` retains the exact required length, straight
length, bend/hook anchorage value, total available length, shortfall,
utilization, outcome, and clause references. It does not claim that a bend
physically fits; member-specific callers must evaluate geometry separately.

**Anchorage Calculation:**
```python
def calculate_anchorage_length(
    bar_dia: float,
    fck: float,
    fy: float,
    available_length: float,  # Straight length available (mm)
    bar_type: str = "deformed",
    use_hook: bool = True,
    hook_type: str = "180",
    stress_ratio: float = 0.87
) -> dict
# Returns: {required_ld, available_straight, shortfall,
#           hook, total_provided, is_adequate, utilization}
```

**Stirrup Anchorage:**
```python
def calculate_stirrup_anchorage(
    stirrup_dia: float,
    is_seismic: bool = False
) -> dict
# Returns: {hook_type, internal_radius, extension, remarks}
```

**IS 13920 Seismic:** 135° hooks with 6d ≥ 75mm extension.

### 9.3 Bar Spacing Check
**Python:**
```python
def calculate_bar_spacing(
    b: float,                 # Beam width (mm)
    cover: float,             # Clear cover (mm)
    stirrup_dia: float,       # Stirrup diameter (mm)
    bar_dia: float,           # Main bar diameter (mm)
    bar_count: int            # Number of bars
) -> float  # Returns c/c spacing (mm)

def check_min_spacing(
    spacing: float,             # Centre-to-centre spacing (mm)
    bar_dia: float,
    agg_size: float = 20.0
) -> Tuple[bool, str]  # (is_valid, message)

def check_side_face_reinforcement(
    D: float,             # Overall beam depth (mm)
    b: float,             # Beam width (mm)
    cover: float          # Clear cover (mm)
) -> Tuple[bool, float, float]  # (is_required, area_per_face_mm2, max_spacing_mm)
```

**Minimum Clear Spacing:** `check_min_spacing` subtracts the bar diameter from
the supplied centre-to-centre spacing, then checks
max(bar_dia, agg_size + 5mm, 25mm) per IS 456 Cl 26.3.2.

**Side-Face Reinforcement (IS 456 Cl 26.5.1.3):**
- Required when D > 750 mm
- Area: 0.1% of web area per face
- Maximum spacing: 300 mm

### 9.4 Bar Arrangement Selection
**Python:**
```python
def select_bar_arrangement(
    ast_required: float,      # Required area (mm²)
    b: float,                 # Beam width (mm)
    cover: float,             # Clear cover (mm)
    stirrup_dia: float = 8.0, # Stirrup diameter (mm)
    preferred_dia: float = None,
    max_layers: int = 2
) -> BarArrangement
```

**BarArrangement Fields:**
| Field | Type | Description |
|-------|------|-------------|
| `count` | int | Number of bars |
| `diameter` | float | Bar diameter (mm) |
| `area_provided` | float | Total area (mm²) |
| `spacing` | float | C/C spacing (mm) |
| `layers` | int | Number of layers |
| `callout()` | method | Returns "3-16φ" format |

### 9.5 Complete Beam Detailing
**Python:**
```python
def create_beam_detailing(
    beam_id: str,
    story: str,
    b: float, D: float, span: float, cover: float,
    fck: float, fy: float,
    ast_start: float, ast_mid: float, ast_end: float,
    asc_start: float = 0, asc_mid: float = 0, asc_end: float = 0,
    stirrup_dia: float = 8,
    stirrup_spacing_start: float = 150,
    stirrup_spacing_mid: float = 200,
    stirrup_spacing_end: float = 150,
    is_seismic: bool = False,
    preferred_tension_bar_dia: float | None = None,
    preferred_compression_bar_dia: float | None = None,
    nominal_top_steel_ratio: float = 0.25,
    stirrup_legs: int | None = None,
    torsion_primary_required: float | None = None,
    torsion_opposite_required: float = 0.0,
    torsion_max_stirrup_spacing: float | None = None,
    side_face_bar_dia: float | None = None,
    primary_tension_face: Literal["TOP", "BOTTOM"] = "BOTTOM",
) -> BeamDetailingResult
```

The short argument names above use the units and roles in the
[public detailing wrapper](#1a3-detailing-output-detail_beam_is456).

**BeamDetailingResult Fields:**
| Field | Type | Description |
|-------|------|-------------|
| `beam_id` | str | Beam identifier |
| `story` | str | Story identifier |
| `b`, `D`, `span`, `cover` | float | Geometry (mm) |
| `top_bars` | List[BarArrangement] | [start, mid, end] |
| `bottom_bars` | List[BarArrangement] | [start, mid, end] |
| `stirrups` | List[StirrupArrangement] | [start, mid, end] |
| `ld_tension` | float | Tension development length based on the largest selected longitudinal diameter, rounded to the nearest mm. |
| `ld_compression` | float | Compression development length for the same diameter, using the 1.25 compression bond-stress factor and rounded up to a whole mm. |
| `lap_length` | float | Lap splice length (mm) |
| `is_valid` | bool | Validity status |
| `remarks` | str | Notes/warnings |
| `torsion` | TorsionDetailingResult or None | Selected corner and side reinforcement for the supported torsion route. |

---

## 10. DXF Export Module (`dxf_export.py`) — v0.7+

Exports DXF drawings for detailing review. Install the optional dependency
with `pip install "structural-lib-is456[dxf]"`. For drawings that retain the
calculation's physical paths and schedule, use the [worked beam example](../guides/worked-beam-review.md).

### 10.1 Generate Beam DXF
**Python:**
```python
def generate_beam_dxf(
    detailing: BeamDetailingResult,
    output_path: str,
    include_dimensions: bool = True,
    include_annotations: bool = True,
    include_section_cuts: bool = True,
    include_title_block: bool = False,
    title_block: dict | None = None,
    sheet_margin_mm: float = 200.0,
    title_block_width_mm: float = 900.0,
    title_block_height_mm: float = 250.0,
    *,
    review_notice: tuple[str, str] | None = None,
) -> str
```

Pass a completed compatibility detailing and a destination path. The three
`include_dimensions`, `include_annotations`, and `include_section_cuts` switches
control dimension lines, text callouts, and the support and midspan cuts.
`include_title_block` adds the sheet border and title. `title_block` overrides
the `title`, `beam_id`, `story`, `span_line`, `units`, `scale`, `project`,
`date`, `drawn_by`, or `version` labels. The margin, width and height are
millimetres for the title-block layout. `review_notice` carries the caller's
purpose and approval labels. The return value is the saved file path.
Unresolved multilayer details raise `ValueError`.

For a source-bound physical drawing, use
`generate_physical_beam_dxf(path_result, package_result, output_path, *, section_station_mm=None, max_arc_sagitta_mm=0.02)`.
Pass the current physical-path result and the package that binds those same
paths and BBS. `section_station_mm` defaults to the centre of the resolved
member extent. `max_arc_sagitta_mm` limits the 3D chord deviation in mm.
The function returns the saved path and raises `ValueError` for incompatible
bindings or invalid cut geometry.

For batch sheets, `generate_multi_beam_dxf(detailings, output_path, ...)`
accepts a non-empty list and returns the saved path. It shares the drawing,
annotation, section and title-block options and defaults above. Its grid
options are `columns=2` (at least one), `row_spacing=200.0` mm and
`col_spacing=500.0` mm. `include_beam_schedule=False` controls the table
below the views. `group_similar_beams_opt=False` controls drawing one
representative per group. Enable annotations and keep grouping off if
comparing the sheet with a schedule of individual member marks.

`quick_dxf(detailing, output_path=None, include_title_block=True, project_name="", *, review_notice=None)`
enables dimensions, callouts and cuts. It saves to
`{beam_id}_{story}_detail.dxf` in the working directory if no path is supplied.
`project_name` labels the title block. `quick_dxf_bytes(detailing, include_title_block=True, project_name="", *, review_notice=None)`
uses the same drawing options and returns the file contents as bytes.

### 10.2 DXF Layers
| Layer Name | Color | Content |
|------------|-------|---------|
| `BEAM_OUTLINE` | White (7) | Beam perimeter |
| `REBAR_MAIN` | Red (1) | Main bars (top/bottom) |
| `REBAR_STIRRUP` | Green (3) | Stirrup outlines |
| `DIMENSIONS` | Cyan (4) | Dimension lines |
| `TEXT` | Yellow (2) | Callouts, labels |
| `CENTERLINE` | Magenta (6) | Center lines |

### 10.3 Output Format
- **DXF Version:** R2010 (AC1024) for wide compatibility
- **Units:** mm (1:1 scale)
- **Views:** Elevation + Cross-section
- **Origin:** Bottom-left of beam at first support

### 10.4 BBS/DXF Consistency Utilities
**Python:**
```python
def extract_bar_marks_from_dxf(path: str | Path) -> dict[str, set[str]]

def compare_bbs_dxf_marks(
    bbs_csv_path: str | Path,
    dxf_path: str | Path,
) -> dict[str, object]
```

The comparison returns `ok`, per-beam missing and extra marks, and summary
counts. The [BBS/DXF contract](bbs-dxf-contract.md) specifies input agreement,
the duplicate-mark error and the equivalent CLI command.

### 10.5 DXF Render Script (PNG/PDF)
**CLI:**
```bash
.venv/bin/python scripts/dxf_render.py drawings.dxf -o drawings.png
.venv/bin/python scripts/dxf_render.py drawings.dxf -o drawings.pdf --dpi 200
```
Requires: `pip install "structural-lib-is456[render]"`

---

## 11. Excel Integration Module (`excel_integration.py`) — v0.7+

Bridges Excel/CSV data with detailing and DXF generation.

### 11.1 Load Beam Data
**Python:**
```python
def load_beam_data_from_csv(filepath: str) -> List[BeamDesignData]
def load_beam_data_from_json(filepath: str) -> List[BeamDesignData]
```

**BeamDesignData Fields:**
| Field | Type | Description |
|-------|------|-------------|
| `beam_id` | str | Beam identifier |
| `story` | str | Story level |
| `b`, `D`, `d`, `span`, `cover` | float | Geometry (mm) |
| `fck`, `fy` | float | Material grades |
| `Mu`, `Vu` | float | Design forces |
| `Ast_req`, `Asc_req` | float | Steel areas (mm²) |
| `stirrup_dia`, `stirrup_spacing` | float | Stirrup details |

### 11.2 Batch Processing
**Python:**
```python
def batch_generate_dxf(
    input_file: str,          # CSV or JSON file path
    output_folder: str,       # DXF output directory
    is_seismic: bool = False  # Apply IS 13920
) -> List[ProcessingResult]

def generate_summary_report(
    results: List[ProcessingResult]
) -> str  # Text summary

def generate_detailing_schedule(
    results: List[ProcessingResult]
) -> List[Dict]  # Schedule rows for CSV export
```

### 11.3 CLI usage

Use the `dxf` extra for drawing generation. The legacy import path delegates
to the maintained service and has the same arguments. The schedule describes
the detailing generated from the supplied steel areas and link spacing.

```bash
# Basic usage
python -m structural_lib.services.excel_integration beam_design.csv -o ./dxf_output

# With seismic detailing and schedule export
python -m structural_lib.services.excel_integration beam_design.csv \
    -o ./dxf_output \
    --seismic \
    --schedule detailing_schedule.csv
```

| Argument | Meaning | Default |
|---|---|---|
| `input_file` | CSV or JSON member data | Required |
| `-o`, `--output` | Folder for generated drawings | `./dxf_output` |
| `--seismic` | Apply the available IS 13920 detailing rules | Off |
| `--schedule` | Write the detailing schedule CSV to this path | Omitted |

Use the [Excel Routine Workbench V1](../specs/excel-routine-workbench-v1.md)
for an explicit calculation and review bundle from workbook inputs.

### 11.4 CSV Input Format
```csv
BeamID,Story,b,D,Span,Cover,fck,fy,Mu,Vu,Ast_req,Asc_req,Stirrup_Dia,Stirrup_Spacing,Status
B1,Story1,300,500,4000,40,25,500,150,100,942.5,0,8,150,OK
B2,Story1,300,450,3000,40,25,500,100,80,628.3,0,8,175,OK
```

---

## 12. Bar Bending Schedule Module (`bbs.py`) — v0.10+

Generates Bar Bending Schedules (BBS) and Bill of Materials (BOM) from detailing results.

### 12.1 Data Types

**BBSLineItem:**
| Field | Type | Description |
|-------|------|-------------|
| `bar_mark` | str | Project-unique mark (e.g., "B1-B-S-D16-01") |
| `member_id` | str | Beam/element ID |
| `location` | str | "bottom", "top", "stirrup" |
| `zone` | str | "start", "mid", "end", "full" |
| `shape_code` | str | Shape per IS 2502 (A, B, E, etc.) |
| `diameter_mm` | float | Bar diameter |
| `no_of_bars` | int | Quantity |
| `cut_length_mm` | float | Length per bar (incl. hooks) |
| `total_length_mm` | float | no_of_bars × cut_length |
| `unit_weight_kg` | float | Weight per bar |
| `total_weight_kg` | float | Total weight |

**BBSummary:**
| Field | Type | Description |
|-------|------|-------------|
| `member_id` | str | Member or "PROJECT" for aggregate |
| `total_items` | int | Number of line items |
| `total_bars` | int | Total bar count |
| `total_length_m` | float | Total length in meters |
| `total_weight_kg` | float | Total weight |
| `weight_by_diameter` | Dict[float, float] | Breakdown by dia |

### 12.2 Weight Calculation
**Python:**
```python
def calculate_bar_weight(
    diameter_mm: float, length_mm: float, round_weight: bool = True
) -> float
```
Pass the bar diameter and cut length in mm. The function returns kg, rounded
to 0.01 kg by default. Set `round_weight=False` when summing unrounded masses.

### 12.3 Cut Length Calculations
**Python:**
```python
def calculate_straight_bar_length(
    span_mm: float,
    cover_mm: float,
    ld_mm: float,
    location: str = "bottom",
    zone: str = "full",
) -> float

def calculate_stirrup_cut_length(
    b_mm: float,
    D_mm: float,
    cover_mm: float,
    stirrup_dia_mm: float,
    hook_length_mm: float = 0,
) -> float
```

### 12.4 BBS Generation
**Python:**
```python
def generate_bbs_from_detailing(
    detailing: BeamDetailingResult,
) -> List[BBSLineItem]

def calculate_bbs_summary(
    items: List[BBSLineItem],
    member_id: str = "",
) -> BBSummary

def generate_bbs_document(
    detailing_list: List[BeamDetailingResult],
    project_name: str = "Beam BBS",
) -> BBSDocument
```

These compatibility functions consume existing detailing. The optional
`member_id` labels a summary. `project_name` labels the combined document,
whose schedule uses story-qualified member IDs when member labels repeat.
The estimated schedule uses the tension development allowance for
longitudinal bars. For ordinary top bars the allowance also retains any
larger caller-supplied compression length. Torsion side bars contribute
to the governing diameter and use the tension allowance.
For accepted canonical results, call `beam.bbs(result)` with one accepted
detailing or design-and-detail result, or a non-empty list of accepted
detailings. The returned `BeamBBSResultV1` includes qualified member IDs and
source result schema versions. Unaccepted results raise `InputContractError`.

### 12.5 Export Functions
**Python:**
```python
def export_bbs_to_csv(
    items: List[BBSLineItem],
    output_path: str,
    include_summary: bool = True,
) -> str

def export_bbs_to_json(
    document: BBSDocument,
    output_path: str,
) -> str

def export_bom_summary_csv(
    summary: BBSummary,
    output_path: str,
) -> str
```

### 12.6 Bar Mark Utilities
**Python:**
```python
def parse_bar_mark(mark: str) -> Optional[Dict[str, Any]]

def extract_bar_marks_from_text(text: str) -> List[str]

def extract_bar_marks_from_items(
    items: List[BBSLineItem],
) -> Dict[str, Set[str]]

def extract_bar_marks_from_bbs_csv(path: str | Path) -> dict[str, set[str]]
```

### 12.7 Example Usage

Install the `dxf` extra before running this example.

```python
from structural_lib.detailing import create_beam_detailing
from structural_lib.services.bbs import (
    export_bbs_to_csv,
    export_bbs_to_json,
    export_bom_summary_csv,
    generate_bbs_document,
)
from structural_lib.services.dxf_export import compare_bbs_dxf_marks, generate_beam_dxf

detailing = create_beam_detailing(
    beam_id="B1", story="S1", b=230, D=450, span=5000, cover=25,
    fck=25, fy=415, ast_start=700, ast_mid=500, ast_end=700,
    asc_start=0, asc_mid=0, asc_end=0, stirrup_dia=8,
    stirrup_spacing_start=100, stirrup_spacing_mid=150, stirrup_spacing_end=100,
    is_seismic=False,
)
document = generate_bbs_document([detailing], project_name="Review example")
export_bbs_to_csv(document.items, "schedule.csv", include_summary=False)
export_bbs_to_json(document, "schedule.json")
export_bom_summary_csv(document.summary, "bom.csv")
generate_beam_dxf(detailing, "drawing.dxf")
assert compare_bbs_dxf_marks("schedule.csv", "drawing.dxf")["ok"]
```

### 12.8 CSV Output Format
```csv
bar_mark,member_id,location,zone,shape_code,diameter_mm,no_of_bars,cut_length_mm,total_length_mm,unit_weight_kg,total_weight_kg,remarks
B1-B-S-D16-01,B1,bottom,start,A,16,3,2600,7800,4.11,12.33,Bottom start - 3-16φ
B1-B-M-D16-02,B1,bottom,mid,A,16,4,3400,13600,5.38,21.52,Bottom mid - 4-16φ
B1-S-S-D8-03,B1,stirrup,start,E,8,11,1440,15840,0.57,6.27,Stirrup start - 2L-8φ@100

TOTAL,,,,,,18,,37240,,40.12,3 line items
```

---

## 13. Advisory Insights Module (`insights/`) — v0.13.0+ (Preview)

> **Status:** Experimental - API may change before v1.0

Advisory insights provide quick heuristic assessments to help engineers make informed decisions early in the design process.

**See [insights-api.md](insights-api.md) for complete documentation.**

### 13.1 Quick Precheck

Fast heuristic validation before detailed design.

```python
from structural_lib.insights import quick_precheck

result = quick_precheck(
    span_mm=5000,
    b_mm=300,
    d_mm=450,
    D_mm=500,
    mu_knm=140,
    fck_nmm2=25,
    fy_nmm2=500,
)

if result.risk_level == "HIGH":
    print(f"Warning: {result.warnings[0].message}")
```

### 13.2 Sensitivity Analysis

Identify critical design parameters using normalized sensitivity coefficients.

```python
from structural_lib.api import design_beam_is456
from structural_lib.insights import sensitivity_analysis

params = {
    "units": "IS456",
    "mu_knm": 140,
    "vu_kn": 85,
    "b_mm": 300,
    "D_mm": 500,
    "d_mm": 450,
    "fck_nmm2": 25,
    "fy_nmm2": 500,
}

sensitivities, robustness = sensitivity_analysis(
    design_beam_is456,
    params,
    ["d_mm", "b_mm", "fck_nmm2"],
)

# Most critical parameter
print(f"{sensitivities[0].parameter}: S={sensitivities[0].sensitivity:.2f}")
print(f"Robustness: {robustness.score:.2f} ({robustness.rating})")
```

### 13.3 Constructability Scoring

Assess ease of construction on 0-100 scale.

```python
from structural_lib.insights import calculate_constructability_score

score = calculate_constructability_score(design, detailing)

print(f"Constructability: {score.score:.0f}/100 ({score.rating})")
for factor in score.factors:
    if factor.penalty < 0:
        print(f"❌ {factor.factor}: {factor.message}")
```

### 13.4 JSON Serialization

All insights types provide `.to_dict()` methods for JSON export:

```python
import json

precheck_json = json.dumps(precheck.to_dict(), indent=2)
sens_json = json.dumps([s.to_dict() for s in sensitivities], indent=2)
robust_json = json.dumps(robustness.to_dict(), indent=2)
construct_json = json.dumps(constructability.to_dict(), indent=2)
```

### 13.5 CLI Integration

```bash
# Run design with insights
python -m structural_lib design beams.csv -o results.json --insights

# Creates two files:
# - results.json (design results)
# - results_insights.json (advisory insights)
```

**Further Reading:**
- [Insights User Guide](../getting-started/insights-guide.md)
- [Insights API Reference](insights-api.md)
- [Sensitivity Analysis Blog Post](../publications/blog-posts/03-sensitivity-analysis/)

---

## 14. ETABS Integration Module (`etabs_import.py`) — v0.17.6+

**Status:** New in v0.17.6. CSV-first workflow for ETABS beam force import.

This module provides utilities for importing ETABS beam force exports and converting them to the structural_engineering_lib job format. The workflow is CSV-first (no COM/API dependencies), making it portable across Windows, Mac, and Linux.

**Typical Workflow:**
1. Export from ETABS: Display → Show Tables → Element Forces - Beams
2. Save as CSV
3. Use this module to normalize and convert to job.json format

### 14.1 Data Classes

**ETABSForceRow:**
```python
@dataclass
class ETABSForceRow:
    """Parsed row from ETABS beam forces export."""
    story: str        # Floor/level name (e.g., "Story1", "Level 2")
    beam_id: str      # Beam label (e.g., "B1", "B2")
    case_id: str      # Load combination name (e.g., "1.5(DL+LL)")
    station: float    # Location along beam (mm or m)
    m3: float         # Bending moment M3 about local 3 axis (kN·m)
    v2: float         # Shear force V2 in local 2 plane (kN)
    unique_name: str = ""  # Internal ETABS ID (optional)
    p: float = 0.0   # Axial force (kN), usually 0 for beams
```

**ETABSEnvelopeResult:**
```python
@dataclass
class ETABSEnvelopeResult:
    """Envelope result for a beam across all stations."""
    story: str         # Floor/level name
    beam_id: str       # Beam label
    case_id: str       # Load combination name
    mu_knm: float      # Maximum absolute moment (kN·m)
    vu_kn: float       # Maximum absolute shear (kN)
    station_count: int = 1  # Number of output stations processed
    moment_signed_knm: float | None = None
    moment_station: float | None = None
    shear_signed_kn: float | None = None
    shear_station: float | None = None
    shear_at_moment_station_kn: float | None = None
    moment_at_shear_station_knm: float | None = None
    envelope_basis: str = "independent_absolute_extrema_with_concurrent_values"
```

### 14.2 CSV Validation

```python
def validate_etabs_csv(
    csv_path: str | Path,
) -> tuple[bool, list[str], dict[str, str]]
```

Validates a non-empty ETABS CSV file structure and returns:
- `is_valid`: True if all required columns found
- `issues`: List of issue messages
- `column_map`: Mapping of internal names to actual column names

**Supported Column Names (flexible matching):**
- Story: `Story`, `Level`, `Floor`
- Beam ID: `Label`, `Frame`, `Element`, `Beam`, `Name`
- Case: `Output Case`, `Load Case/Combo`, `Load Case`, `Combo`, `Case`
- Station: `Station`, `Distance`, `Location`, `Loc`
- M3: `M3`, `Moment3`, `Mz`, `BendingMoment`
- V2: `V2`, `Shear2`, `Vy`, `ShearForce`

### 14.3 CSV Loading

```python
def load_etabs_csv(
    csv_path: str | Path,
    *,
    station_multiplier: float = 1.0,
) -> list[ETABSForceRow]
```

Loads and parses ETABS beam forces CSV file. Use `station_multiplier=1000` if
stations are in meters. `Story`, member, case, station, M3, and V2 are required;
malformed, missing, or non-finite calculation cells block with a source row
number. They are never converted to zero or silently skipped.

### 14.4 Force Normalization (Envelope)

```python
def normalize_etabs_forces(
    csv_path: str | Path,
    output_path: str | Path | None = None,
    *,
    station_multiplier: float = 1.0,
) -> list[ETABSEnvelopeResult]
```

Groups by `(story, beam_id, case_id)` and selects maximum absolute M3 and V2
independently. The result preserves each signed extremum, its source station,
and the concurrent companion action. This CSV workflow is read-only and
beam-scoped; it does not prove ETABS model completeness, unit correctness,
load-combination approval, analysis validity, or professional review.
Supply `output_path` to write the normalized envelope CSV.

### 14.5 Job Creation

**Single Beam:**
```python
def create_job_from_etabs(
    envelope_data: ETABSEnvelopeResult | Sequence[ETABSEnvelopeResult],
    *,
    b_mm: float,
    D_mm: float,
    fck_nmm2: float,
    fy_nmm2: float = 500.0,
    d_mm: float | None = None,
    d_dash_mm: float = 50.0,
    cover_mm: float = 40.0,
    stirrup_dia_mm: float = 8.0,
    bar_dia_mm: float = 20.0,
    asv_mm2: float = 100.0,
    job_id: str | None = None,
) -> dict[str, Any]  # Returns JobSpec-compatible dict
```

**Batch Processing:**
```python
def create_jobs_from_etabs_csv(
    csv_path: str | Path,
    geometry: dict[str, dict[str, float]],
    *,
    output_dir: str | Path | None = None,
    default_fck: float = 25.0,
    default_fy: float = 500.0,
    station_multiplier: float = 1.0,
) -> list[dict[str, Any]]  # Returns list of JobSpecs
```

Supply envelopes for one exact story and beam to the single-job helper. The
batch helper prefers a geometry entry keyed by `<story>_<beam label>` and
falls back to the beam label. It rejects two different source pairs that
would produce the same joined job ID. Geometry requires `b_mm` and `D_mm`.
Optional per-beam keys are `fck_nmm2`, `fy_nmm2`, `d_mm` and `cover_mm`.
Only beams with matching geometry are included. Omit `output_dir` to build
the job dictionaries in memory.

### 14.6 Complete Example

```python
from pathlib import Path
from tempfile import TemporaryDirectory

from structural_lib.etabs_import import (
    create_job_from_etabs,
    create_jobs_from_etabs_csv,
    normalize_etabs_forces,
    validate_etabs_csv,
)

with TemporaryDirectory() as folder:
    source = Path(folder) / "forces.csv"
    source.write_text(
        "Story,Label,Output Case,Station,M3,V2\n"
        "LEVEL_01,B1,ULS,0,-120,75\n"
        "LEVEL_01,B1,ULS,5,150,-60\n",
        encoding="utf-8",
    )
    valid, issues, _ = validate_etabs_csv(source)
    assert valid, issues
    (envelope,) = normalize_etabs_forces(source, station_multiplier=1000)
    assert envelope.moment_station == 5000
    assert envelope.shear_at_moment_station_kn == -60
    job = create_job_from_etabs(envelope, b_mm=350, D_mm=600, fck_nmm2=25)
    jobs = create_jobs_from_etabs_csv(
        source,
        {
            "B1": {"b_mm": 300.0, "D_mm": 500.0},
            "LEVEL_01_B1": {"b_mm": 350.0, "D_mm": 600.0},
        },
        station_multiplier=1000,
    )
    assert jobs == [job]
```

### 14.7 API Access

The main `structural_lib.api` facade exposes `validate_etabs_csv`,
`load_etabs_csv`, `normalize_etabs_forces`, `create_job_from_etabs` and
`create_jobs_from_etabs_csv`. Geometry and CSV export helpers are available
from `structural_lib.etabs_import`.

| Compatibility helper | Arguments and defaults |
| --- | --- |
| `export_normalized_csv` | Required `envelopes` and `output_path`. Writes the normalized rows. |
| `load_frames_geometry` | Required `csv_path`, optional `validate=True`. |
| `merge_forces_and_geometry` | Required `envelopes` and `frames`. Select one case per story and beam. The joined key retains the exact story/label pair and returns `None` for missing geometry. Colliding keys or duplicate geometry raise `ValueError`. |
| `to_beam_geometry` | Required `frame`. Optional `width_mm=300.0`, `depth_mm=500.0`, `fck_mpa=25.0`, `fy_mpa=500.0` and `cover_mm=40.0`. |
| `to_beam_forces` | Required `envelope`. |
| `frames_to_beam_geometries` | Required `frames`, optional `section_map=None`, `default_fck_mpa=25.0`, `default_fy_mpa=500.0`, `default_cover_mm=40.0` and `beam_only=True`. |
| `envelopes_to_beam_forces` | Required `envelopes`. |

**Further Reading:**

- [ETABS exported snapshot and source verification](../guides/etabs-exported-snapshot-v1.md)
- [ETABS floor review profiles](../guides/review-one-floor.md)

The data types are also available as `api.ETABSForceRow` and `api.ETABSEnvelopeResult`.

---

## 15. 3D Visualization Module (`visualization/geometry_3d.py`) — v0.18+

The visualization module provides 3D coordinate computation for rendering
reinforced concrete beams in Three.js, PyVista, or similar 3D engines.


### 15.1 Core Concept

Use `beam_to_3d_geometry` for a rectangular beam detailing preview and
`building_to_3d_geometry` for a building-level line view. The beam preview
draws straight longitudinal bars and closed two-leg hoops. Use the checked
detailing and bar bending schedule for anchorage, hooks, bar cutoffs and
fabrication lengths.

### 15.2 Coordinate System

Beam-local X starts at the left support and follows the span. Y is across
the width, positive toward the front. Z starts at the soffit and points up.
The building view uses the original model axes with Z as elevation. Output
coordinates, centreline lengths, diameters, cover and spacing are in mm.

### 15.3 Core Data Classes

Use `from structural_lib import api` for the beam types and functions below.

| Type | Required arguments | Optional arguments and defaults | Useful results |
|---|---|---|---|
| `api.Point3D` | `x`, `y`, `z` in mm | None | Vector addition and subtraction, `scale(factor)`, `distance_to(other)`, `to_tuple()` and `to_dict()` with coordinates rounded to 0.01 mm. |
| `api.RebarSegment` | `start` and `end` points, `diameter` in mm | `segment_type="straight"` | `length` is the distance between endpoints, including when the segment carries a bend or hook label. |
| `api.RebarPath` | `bar_id`, `segments`, `diameter` in mm | `bar_type="bottom"`, `zone="full"` | `total_length` sums the segment lengths. `start_point` and `end_point` give the first and last endpoints or the origin for an empty path. |
| `api.StirrupLoop` | `position_x` in mm, `path` of corner points, `diameter` in mm | `legs=2`, `hook_type="90"` | `perimeter` sums the polygon edges, including the closing edge. |
| `api.Beam3DGeometry` | `beam_id`, `story`, `dimensions` with `b`, `D`, `span`, `concrete_outline`, `rebars`, `stirrups` | `metadata` defaults to an empty dictionary | `to_dict()` produces the beam JSON contract. |
| `BuildingBeam3D` | `beam_id`, `story`, `frame_type`, `start`, `end` | None | `to_dict()` produces one named line. |
| `Building3DGeometry` | `beams`, `bounding_box`, `center` | `metadata` defaults to an empty dictionary | `to_dict()` produces the building JSON contract. |

```python
from structural_lib.api import Point3D, RebarPath, RebarSegment, StirrupLoop
from structural_lib.api import compute_stirrup_path

start = Point3D(0, 50, 56)
end = Point3D(4000, 50, 56)
segment = RebarSegment(start=start, end=end, diameter=16)
bar = RebarPath(bar_id="B1", segments=[segment], diameter=16)
loop = StirrupLoop(
    position_x=150,
    path=compute_stirrup_path(300, 450, 40, 8, 150),
    diameter=8,
)
assert start.distance_to(end) == bar.total_length == 4000
assert loop.perimeter == 1148
assert bar.to_dict()["barType"] == "bottom"
```

### 15.4 Coordinate Computation Functions

| Operation | Required arguments | Optional arguments and defaults | Result and validation |
|---|---|---|---|
| `api.compute_rebar_positions` | `beam_width`, `beam_depth`, `cover`, `bar_count`, `bar_dia`, `stirrup_dia` | `is_top=False` measures from the soffit. Use `True` for the top face. `layers=1` is the number of available layers. | Returns centres at `x=0`. Nonpositive counts return an empty list. With bars present, invalid geometry, overlap or insufficient space raises `ValueError`. The drawn vertical gap between adjacent layers is 25 mm. |
| `api.compute_stirrup_path` | `beam_width`, `beam_depth`, `cover`, `stirrup_dia`, `position_x` | `legs=2` | Returns four centreline corners in order from bottom left. Invalid dimensions or a different leg count raise `ValueError`. |
| `api.compute_stirrup_positions` | `span`, `stirrup_spacing_start`, `stirrup_spacing_mid`, `stirrup_spacing_end` | `zone_length=None` uses one quarter of the span at each end. Supplied lengths are capped at half of the span. | Returns schematic X coordinates rounded to 0.1 mm. The first candidate station is half of the start spacing. Nonpositive or nonfinite dimensions and spacings raise `ValueError`. |
| `api.compute_beam_outline` | `beam_width`, `beam_depth`, `span` | None | Returns four bottom corners followed by four top corners. Dimensions must be positive and finite. |

```python
from structural_lib.api import (
    Point3D,
    compute_beam_outline,
    compute_rebar_positions,
    compute_stirrup_path,
    compute_stirrup_positions,
)

bars = compute_rebar_positions(
    beam_width=300, beam_depth=450, cover=40, bar_count=4,
    bar_dia=16, stirrup_dia=8, is_top=True, layers=2,
)
loop = compute_stirrup_path(
    beam_width=300, beam_depth=450, cover=40, stirrup_dia=8,
    position_x=150, legs=2,
)
stations = compute_stirrup_positions(
    span=4000, stirrup_spacing_start=100, stirrup_spacing_mid=150,
    stirrup_spacing_end=100, zone_length=800,
)
outline = compute_beam_outline(beam_width=300, beam_depth=450, span=4000)
assert bars[0] == Point3D(0, -94, 394)
assert bars[-1].z == 353
assert loop[0] == Point3D(150, -106, 44)
assert stations[:3] == [50, 150, 250]
assert len(outline) == 8
```

### 15.5 Integration with Detailing

`api.beam_to_3d_geometry(detailing, is_seismic=False)` takes a
`BeamDetailingResult` with three zones and returns `Beam3DGeometry`. Use
`is_seismic=True` to label the hoops with 135° hooks. The default label
is 90°. Explicit checked stirrup stations are copied when supplied by the
detailing result. Ordinary preview stations use the start-zone length at
both ends and draw each hoop using its zone's diameter. Longitudinal bars
are drawn along the full span for the preview.

```python
import json

from structural_lib.api import beam_to_3d_geometry
from structural_lib.codes.is456.beam.detailing import create_beam_detailing

detail = create_beam_detailing(
    beam_id="B1", story="GF", b=300, D=450, span=4000,
    cover=40, fck=25, fy=500, ast_start=904, ast_mid=904, ast_end=904,
)
geometry = beam_to_3d_geometry(detail, is_seismic=True)
payload = json.loads(json.dumps(geometry.to_dict(), allow_nan=False))
assert payload["beamId"] == "B1"
assert payload["dimensions"] == {"b": 300, "D": 450, "span": 4000}
assert payload["stirrups"][0]["hookType"] == "135"
assert payload["version"] == "1.0.0"
```

### 15.6 JSON Schema

See [3D JSON contract](3d-json-contract.md) for TypeScript types and field
definitions. The Python visualization converters return dataclasses.
Call `to_dict()` before using `json.dumps()`.

### 15.7 Building line geometry

`building_to_3d_geometry(beams, *, unit_scale=1000.0, include_frame_types=None)`
takes an iterable of canonical `core.models.BeamGeometry` instances.
`unit_scale` is the positive finite number of millimetres per source
coordinate unit. The default converts metres to mm. A nonempty filter
selects frame types such as `("beam", "column")`. `None` or an empty
tuple includes all members. An invalid row raises `TypeError`, and a
filter with no matching members raises `ValueError`.

```python
from structural_lib.core.models import BeamGeometry, Point3D, SectionProperties
from structural_lib.visualization.geometry_3d import building_to_3d_geometry

line = BeamGeometry(
    id="B1", label="B1", story="L1",
    point1=Point3D(x=0, y=0, z=3), point2=Point3D(x=5, y=0, z=3),
    section=SectionProperties(width_mm=300, depth_mm=500, fck_mpa=25, fy_mpa=500),
)
building = building_to_3d_geometry(
    [line], unit_scale=1000, include_frame_types=("beam",),
)
assert building.center.to_tuple() == (2500, 0, 3000)
assert building.to_dict()["beams"][0]["end"]["x"] == 5000
```

### 15.8 API Module Exports

The beam geometry types and converters are available on `structural_lib.api`.
Import the building types and converter from
`structural_lib.visualization.geometry_3d`. Core model points supplied to
the building converter represent source coordinates in metres. Visualization
points represent output coordinates in mm.

### 15.9 Rebar configuration preview

`validate_rebar_config(beam, config)` returns a `ValidationReport`.
`apply_rebar_config(beam, config)` returns a dictionary with `success`,
`message`, `validation` and `geometry`. A successful response also includes
`ast_provided_mm2`. Both calls take a beam mapping or a model with a matching
field layout, plus a configuration mapping.

| Mapping | Required fields | Optional fields and defaults |
|---|---|---|
| `beam` | `b_mm` and overall `D_mm` | `cover_mm=40`, `span_mm=5000` (used by apply) |
| `config` | `bar_count` (positive integer), `bar_dia_mm` | `stirrup_dia_mm=8`, `layers=1`, `is_top=False`, `agg_size_mm=20`, `stirrup_spacing_start=150`, `stirrup_spacing_mid=200`, and `stirrup_spacing_end` defaults to the selected start spacing. |

Beam geometry and spacings use mm. Impossible bar placements produce a
validation error. The preview omits geometry when the configuration fails.
Spacing warnings accompany the preview for review.

```python
from structural_lib.services.rebar import apply_rebar_config, validate_rebar_config

beam = {"b_mm": 300, "D_mm": 500, "cover_mm": 40, "span_mm": 4000}
config = {"bar_count": 2, "bar_dia_mm": 16, "is_top": True}
assert validate_rebar_config(beam, config).ok
preview = apply_rebar_config(beam, config)
assert preview["success"] and len(preview["geometry"]["rebars"]) == 2
assert preview["geometry"]["rebars"][0]["segments"][0]["start"]["z"] == 444
```

---

## 16. Column Design Module

These are bounded calculation/checking utilities. Interaction functions assume
rectangular/square compression members with symmetric equal reinforcement on
two faces and a two-layer centroid idealization. The direct biaxial route is for
short columns and fails closed if either axis is slender; use the long-column
workflow with an explicit unsupported length in that case. Circular/helical
support is not complete circular-column design.

### `classify_column_is456(le_mm, D_mm) → str`

Classify column as **SHORT** or **SLENDER** based on slenderness ratio.

| Param | Type | Description |
|-------|------|-------------|
| `le_mm` | `float` | Effective length of column (mm) |
| `D_mm` | `float` | Lateral dimension in plane of bending (mm) |

**Returns:** `str` — `"SHORT"` or `"SLENDER"`

**Reference:** IS 456 Cl 25.1.2

---

### `min_eccentricity_is456(l_unsupported_mm, D_mm) → float`

Calculate minimum design eccentricity for a column.

| Param | Type | Description |
|-------|------|-------------|
| `l_unsupported_mm` | `float` | Unsupported length of column (mm) |
| `D_mm` | `float` | Lateral dimension in plane of bending (mm) |

**Returns:** `float` — Minimum eccentricity in mm (≥ 20 mm per IS 456)

**Reference:** IS 456 Cl 25.4 — `e_min = max(l/500 + D/30, 20)`

---

### `design_column_axial_is456(fck_nmm2=None, fy_nmm2=None, Ag_mm2=0.0, Asc_mm2=0.0, *, fck=None, fy=None) → ColumnAxialResult`

Calculate the short-column axial capacity. Establish short-column and
minimum-eccentricity applicability from the member geometry first. This
helper returns a capacity in kN without an applied-load comparison.

| Param | Default | Description |
|-------|---------|-------------|
| `fck_nmm2` | `None` | Positive finite concrete strength in N/mm². Supply this argument or `fck`. |
| `fy_nmm2` | `None` | Positive finite steel yield strength in N/mm². Supply this argument or `fy`. |
| `Ag_mm2` | `0.0` | Gross area in mm². Supply a positive finite value. |
| `Asc_mm2` | `0.0` | Longitudinal steel area in mm². Supply 0.8–4.0% of the gross area. |
| `fck`, `fy` | `None` | Deprecated keyword-only aliases. Use one spelling for each material. |

`ColumnAxialResult` provides `Pu_kN`, net `Ac_mm2`, fractional `steel_ratio`,
classification, and warnings. Use `result.to_dict()` for serialization.
Invalid materials raise `MaterialError`. Invalid areas raise `DimensionError`.

**Reference:** IS 456 Cl 39.3 — `Pu = 0.4·fck·Ac + 0.67·fy·Asc`

**Usage:**
```python
from structural_lib import api

assert api.classify_column_is456(le_mm=3000, D_mm=400) == "SHORT"
e_min = api.min_eccentricity_is456(l_unsupported_mm=3000, D_mm=400)
assert e_min <= 0.05 * 400
result = api.design_column_axial_is456(
    fck_nmm2=25, fy_nmm2=415, Ag_mm2=160000, Asc_mm2=3200,
)
assert abs(result.Pu_kN - 2457.76) < 0.01
assert result.steel_ratio == 0.02
```

---

### `design_short_column_uniaxial_is456(Pu_kN, Mu_kNm, b_mm, D_mm, le_mm, fck_nmm2=None, fy_nmm2=None, Asc_mm2=0.0, d_prime_mm=0.0, l_unsupported_mm=None, *, fck=None, fy=None) → ColumnUniaxialResult`

Check compression and bending about one axis for a short rectangular column
with equal steel areas on opposite faces. The returned capacity is the
intersection of the demand ray and the section's interaction envelope.

| Param | Default | Description |
|-------|---------|-------------|
| `Pu_kN`, `Mu_kNm` | Required | Non-negative factored axial compression in kN and moment about the checked axis in kN·m. |
| `b_mm`, `D_mm` | Required | Width and bending depth in mm, each from 100 to 2000. |
| `le_mm` | Required | Positive effective length in mm. This check classifies the member in the bending plane using `le_mm / D_mm`. |
| `fck_nmm2`, `fy_nmm2` | `None` | Concrete strength in 15–80 N/mm² and steel yield strength in 250–550 N/mm². Supply one spelling per material. |
| `Asc_mm2` | `0.0` | Supply total longitudinal steel in mm² from 0.8–4.0% of the gross section. |
| `d_prime_mm` | `0.0` | Face-to-steel-centroid distance in mm. Supply a positive value less than half the bending depth. |
| `l_unsupported_mm` | `None` | Positive unsupported length in mm for the minimum eccentricity check. The default skips that check. |
| `fck`, `fy` | `None` | Deprecated keyword-only material aliases. |

The result includes `is_safe`, `utilization_ratio`, demand-ray capacities
`Pu_cap_kN` and `Mu_cap_kNm`, eccentricity, `e_min_mm`, governing check,
classification, and warnings. Use `result.to_dict()` to serialize a pure
bending case with the reason for its unavailable eccentricity.

**Reference:** IS 456 Cl 39.5 (P-M interaction), Cl 25.4 (minimum eccentricity)

**Usage:**
```python
from structural_lib import api

section = dict(
    b_mm=300.0, D_mm=450.0, le_mm=3000.0, fck_nmm2=25.0, fy_nmm2=415.0,
    Asc_mm2=2700.0, d_prime_mm=50.0, l_unsupported_mm=3000.0,
)
check = api.design_short_column_uniaxial_is456(
    Pu_kN=1200.0, Mu_kNm=150.0, **section,
)
assert check.is_safe and abs(check.utilization_ratio - 0.8834) < 0.0001
assert check.e_min_mm == 21.0

overload = api.design_short_column_uniaxial_is456(
    Pu_kN=1200.0, Mu_kNm=250.0, **section,
)
assert not overload.is_safe and overload.utilization_ratio > 1
```

**FastAPI Endpoint:** `POST /api/v1/design/column/uniaxial`

---

### `pm_interaction_curve_is456(b_mm, D_mm, fck_nmm2=None, fy_nmm2=None, Asc_mm2=0.0, d_prime_mm=0.0, n_points=50, *, fck=None, fy=None) → PMInteractionResult`

Generate a compression-focused section envelope for a solid rectangle with
the same steel area on opposite faces. Samples can extend past zero axial
force during the neutral-axis sweep. Use the curve for section diagnostics.

| Param | Default | Description |
|-------|---------|-------------|
| `b_mm`, `D_mm` | Required | Positive width and bending depth in mm. |
| `fck_nmm2`, `fy_nmm2` | `None` | Positive concrete and steel strengths in N/mm². The Python result warns above 80 or 550 N/mm² respectively. |
| `Asc_mm2` | `0.0` | Supply total longitudinal steel area from 0.8–4.0% of the gross area, equally split between the two faces. |
| `d_prime_mm` | `0.0` | Positive face-to-steel-centroid distance in mm, less than half the bending depth. |
| `n_points` | `50` | Integer number of sweep intervals, at least 10. The sweep includes both bounds and adds the pure axial endpoint when needed. The HTTP endpoint admits 10–500 intervals. |
| `fck`, `fy` | `None` | Deprecated keyword-only material aliases. Use one spelling per material. |

`PMInteractionResult.points` is a tuple of `(Pu_kN, Mu_kNm)` pairs.
Use `.to_dict()` for named JSON points. The result provides the axial
intercept `Pu_0_kN`, interpolated moment intercept `Mu_0_kNm`, balanced
point `Pu_bal_kN` and `Mu_bal_kNm`, method and warnings. Use the separate
uniaxial check for a demand-specific verdict.

**Reference:** IS 456 Cl 39.5 (P-M interaction), Fig. 21 and Cl. 39.1

**Usage:**
```python
from structural_lib import api

curve = api.pm_interaction_curve_is456(
    b_mm=300, D_mm=450, fck_nmm2=25, fy_nmm2=415,
    Asc_mm2=2700, d_prime_mm=50, n_points=50,
)
assert len(curve.points) == 51
assert abs(curve.Pu_0_kN - 2073.735) < 0.001
assert abs(curve.Mu_0_kNm - 174.1386) < 0.001
```

**FastAPI Endpoint:** `POST /api/v1/design/column/interaction-curve`

---

### `calculate_effective_length_is456(l_mm, end_condition, use_theoretical=False) → dict`

Calculate effective length per IS 456 Cl 25.2, Table 28. Computes the effective length le = ratio × l for a column based on end restraint conditions. IS 456 Table 28 provides both theoretical (Euler) and recommended design values for seven standard cases.

| Param | Type | Description |
|-------|------|-------------|
| `l_mm` | `float` | Unsupported length of column (mm). Must be between 100 and 50000 mm |
| `end_condition` | `str` | End condition string — one of: `'FIXED_FIXED'`, `'FIXED_HINGED'`, `'FIXED_FIXED_SWAY'`, `'FIXED_FREE'`, `'HINGED_HINGED'`, `'FIXED_PARTIAL'`, `'HINGED_PARTIAL'` |
| `use_theoretical` | `bool` | If True, use theoretical (Euler) values; default: recommended. Cases 6 and 7 have no theoretical values; recommended is used |

**Returns:** `dict` with keys: `le_mm`, `ratio`, `end_condition`, `method`

The returned `method` identifies the table column used. It reports
`"recommended"` when theoretical values are unavailable.

**Raises:** `ValueError` if `l_mm` is out of range, `end_condition` is invalid,
or `use_theoretical` is not a Boolean.

**Reference:** IS 456 Cl 25.2, Table 28

**Usage:**
```python
from structural_lib import api

result = api.calculate_effective_length_is456(
    l_mm=3000.0, end_condition='FIXED_FIXED'
)
print(f"le = {result['le_mm']:.0f} mm, ratio = {result['ratio']:.2f}")

# Theoretical values
result_theo = api.calculate_effective_length_is456(
    l_mm=4000.0, end_condition='HINGED_HINGED', use_theoretical=True
)
print(f"le = {result_theo['le_mm']:.0f} mm, method = {result_theo['method']}")

fallback = api.calculate_effective_length_is456(
    l_mm=3000, end_condition="FIXED_PARTIAL", use_theoretical=True,
)
assert fallback["le_mm"] == 4500 and fallback["method"] == "recommended"
```

**FastAPI Endpoint:** `POST /api/v1/design/column/effective-length`

---

### `biaxial_bending_check_is456(Pu_kN, Mux_kNm, Muy_kNm, b_mm, D_mm, le_mm, fck_nmm2=None, fy_nmm2=None, Asc_mm2=0.0, d_prime_mm=0.0, l_unsupported_mm=None, *, fck=None, fy=None) → ColumnBiaxialResult`

Check one concurrent axial load and two bending magnitudes in a short
rectangular column with symmetric reinforcement. The dimensions and
effective length must indicate a short column about both axes. For
section capacities at actual bar coordinates and signed directions, use
the [column interaction slice](../cookbook/python/column-interaction-slice.md).

The Bresler formula is `(Mux / Mux1)^αn + (Muy / Muy1)^αn ≤ 1.0`.
The moment capacities Mux1 and Muy1 are evaluated at the supplied axial
load. The exponent αn varies with Pu/Puz.

| Param | Default | Description |
|-------|---------|-------------|
| `Pu_kN` | Required | Non-negative factored compression in kN. |
| `Mux_kNm`, `Muy_kNm` | Required | Non-negative factored moments about x and y in kN·m. |
| `b_mm`, `D_mm` | Required | Width and depth in mm, 100–2000 each. Use `D_mm` as the bending depth about x and `b_mm` about y. |
| `le_mm` | Required | Positive effective length in mm, checked about both axes. |
| `fck_nmm2`, `fy_nmm2` | `None` | Concrete strength from 15–80 N/mm² and steel yield strength from 250–550 N/mm². Supply one spelling for each material. |
| `Asc_mm2` | `0.0` | Symmetrically placed longitudinal steel area in mm², 0.8–4.0% of the gross area. |
| `d_prime_mm` | `0.0` | Face-to-steel-centroid distance in mm. Supply a positive value less than half the smaller section dimension. |
| `l_unsupported_mm` | `None` | Positive unsupported length in mm to apply the minimum eccentricity check about both axes. |
| `fck`, `fy` | `None` | Deprecated keyword-only material aliases. |

`ColumnBiaxialResult` provides the applied actions, moment capacities at the
applied axial force, `Puz_kN`, exponent, interaction ratio, status, and
warnings. Finite real numbers are required for all supplied quantities.
Use `result.to_dict()` to retain the unavailable-ratio reason when the
interaction ratio has no finite value.

**Raises:** `DimensionError`, `MaterialError`, `CalculationError`, `ValueError`

**Reference:** IS 456 Cl 39.6 (Bresler formula), Cl 39.6a (Puz formula)

**Usage:**
```python
from structural_lib import api

result = api.biaxial_bending_check_is456(
    Pu_kN=800.0, Mux_kNm=60.0, Muy_kNm=40.0,
    b_mm=300.0, D_mm=450.0, le_mm=2100.0,
    fck_nmm2=25.0, fy_nmm2=415.0, Asc_mm2=2700.0, d_prime_mm=50.0,
)
assert result.is_safe
assert abs(result.interaction_ratio - 0.4018) < 0.0001
```

**FastAPI Endpoint:** `POST /api/v1/design/column/biaxial-check`

---

### `calculate_additional_moment_is456(Pu_kN, b_mm, D_mm, lex_mm, ley_mm, fck, fy, Asc_mm2, d_prime_mm) → dict`

Calculate additional moment for slender columns per IS 456 Cl 39.7.1. For columns with le/D ≥ 12, an additional moment Ma = Pu × e_add accounts for P-delta effects.

| Param | Type | Description |
|-------|------|-------------|
| `Pu_kN` | `float` | Factored axial load (kN). Must be ≥ 0 |
| `b_mm` | `float` | Column width (mm). Must be > 0 |
| `D_mm` | `float` | Column depth (mm). Must be > 0 |
| `lex_mm` | `float` | Effective length about x-axis (mm). Must be > 0 |
| `ley_mm` | `float` | Effective length about y-axis (mm). Must be > 0 |
| `fck` | `float` | Concrete strength (N/mm²). IS 456 range: 15–80 |
| `fy` | `float` | Steel yield strength (N/mm²). IS 456 range: 250–550 |
| `Asc_mm2` | `float` | Total longitudinal steel area (mm²) |
| `d_prime_mm` | `float` | Cover to centroid of reinforcement (mm) |

**Returns:** `dict` with keys: `Ma_x_kNm`, `Ma_y_kNm`, `eadd_x_mm`, `eadd_y_mm`, `k_factor`, `slenderness_x`, `slenderness_y`, `is_slender_x`, `is_slender_y`

**Reference:** IS 456 Cl 39.7.1, 39.7.1.1

**Usage:**
```python
from structural_lib import api

result = api.calculate_additional_moment_is456(
    Pu_kN=1200.0, b_mm=300.0, D_mm=450.0,
    lex_mm=5400.0, ley_mm=3600.0,
    fck=25.0, fy=415.0, Asc_mm2=2700.0, d_prime_mm=50.0,
)
print(f"Ma_x: {result['Ma_x_kNm']:.2f} kN·m, Ma_y: {result['Ma_y_kNm']:.2f} kN·m")
```

**FastAPI Endpoint:** `POST /api/v1/design/column/additional-moment`

---

### `design_long_column_is456(Pu_kN, M1x_kNm, M2x_kNm, M1y_kNm, M2y_kNm, b_mm, D_mm, lex_mm, ley_mm, fck_nmm2=None, fy_nmm2=None, Asc_mm2=0.0, d_prime_mm=0.0, braced=True, *, l_unsupported_mm, fck=None, fy=None) → LongColumnResult`

Check a rectangular column with opposite-face symmetric steel using
signed end moments and separately supplied axis effective lengths. The
calculation checks each axis for slenderness, combines the applicable
additional moments, and checks the augmented actions.

| Param | Default | Description |
|-------|---------|-------------|
| `Pu_kN` | Required | Non-negative factored compression in kN. |
| `M1x_kNm`, `M2x_kNm`, `M1y_kNm`, `M2y_kNm` | Required | Signed end moments for one concurrent combination in kN·m. Use `abs(M1) <= abs(M2)` on each axis. Same signs indicate single curvature and opposite signs indicate double curvature. |
| `b_mm`, `D_mm` | Required | Width and depth in mm, 100–2000 each. |
| `lex_mm`, `ley_mm` | Required | Positive effective lengths in mm about x and y, respectively. The effective slenderness ratio is limited to 60 about each axis. |
| `fck_nmm2`, `fy_nmm2` | `None` | Concrete strength in 15–80 N/mm² and steel yield strength in 250–550 N/mm². Supply one spelling for each material. |
| `Asc_mm2` | `0.0` | Supply total longitudinal steel from 0.8–4.0% of the gross area, in mm². |
| `d_prime_mm` | `0.0` | Supply a positive face-to-steel-centroid distance in mm below half the smaller section dimension. |
| `braced` | `True` | Boolean that selects the braced curvature expression. Use `False` for the unbraced calculation. |
| `l_unsupported_mm` | Required keyword | Positive unsupported member length in mm for the minimum eccentricity on both axes. |
| `fck`, `fy` | `None` | Deprecated keyword-only aliases. |

`LongColumnResult` contains `Mux_design_kNm` and `Muy_design_kNm`,
per-axis classifications and reduction factors, the governing check, and
`interaction_ratio` and `is_safe`. The compatibility fields `k` and
`Pb_kN` give the x-axis values. Use `result.to_dict()` for serialization.
An end-moment order violation raises `InputContractError` with the
affected moment field.

**Reference:** IS 456 Cl 39.7 (slender column design), Cl 39.7.1 (additional moment)

**Usage:**
```python
from structural_lib import api

result = api.design_long_column_is456(
    Pu_kN=1000,
    M1x_kNm=-170, M2x_kNm=170, M1y_kNm=0, M2y_kNm=0,
    b_mm=300, D_mm=450, lex_mm=6000, ley_mm=2400,
    fck_nmm2=25, fy_nmm2=415, Asc_mm2=2700, d_prime_mm=50,
    braced=False, l_unsupported_mm=6000,
)
assert abs(result.Mux_design_kNm - 202.81) < 0.005
assert not result.is_safe
```

**FastAPI Endpoint:** `POST /api/v1/design/column/long-column`

---

### `check_helical_reinforcement_is456(D_mm, D_core_mm, fck, fy, d_helix_mm, pitch_mm, Pu_axial_kN) → dict`

Check a supplied circular helix and apply the 1.05 multiplier to a caller-supplied
short-axial capacity. This function does not calculate circular-column capacity
from longitudinal reinforcement and does not compare an applied axial demand.

| Param | Type | Description |
|-------|------|-------------|
| `D_mm` | `float` | Overall column diameter (mm). Typical: 200–2000 |
| `D_core_mm` | `float` | Core diameter to centerline of helix (mm). Must be < D_mm |
| `fck` | `float` | Concrete strength (N/mm²). IS 456 range: 15–80 |
| `fy` | `float` | Steel yield strength (N/mm²). IS 456 range: 250–550 |
| `d_helix_mm` | `float` | Diameter of helical bar (mm). Typical: 8–20 |
| `pitch_mm` | `float` | Pitch of helix (mm). Must satisfy: 25mm ≤ pitch ≤ 75mm per Cl 26.5.3.2(c) |
| `Pu_axial_kN` | `float` | Caller-supplied short-column axial capacity (kN); legacy parameter name |

**Returns:** `HelicalReinforcementResult` with helix adequacy, provided/required
helical ratios, pitch limits, and `Pu_enhanced_kN`. It has no demand utilization
or overall circular-column design result.

**Reference:** IS 456 Cl 39.4, Cl 26.5.3.2(c)

**Usage:**
```python
from structural_lib import api

result = api.check_helical_reinforcement_is456(
    D_mm=500.0, D_core_mm=440.0,
    fck=25.0, fy=415.0,
    d_helix_mm=10.0, pitch_mm=50.0, Pu_axial_kN=2000.0,
)
print(f"Safe: {result['is_safe']}, Capacity: {result['Pu_capacity_kN']:.1f} kN")
```

**FastAPI Endpoint:** `POST /api/v1/design/column/helical-check`

---

### `detail_column_is456(*, b_mm, D_mm, cover_mm=40.0, fck_nmm2=None, fy_nmm2=None, num_bars, bar_dia_mm, tie_dia_mm=None, is_circular=False, at_lap_section=False, fck=None, fy=None) → ColumnDetailingResult`

Run the count-based numerical precheck for longitudinal steel and transverse
reinforcement sizing. It keeps physical transverse restraint on HOLD.
Use an [explicit cage workflow](../cookbook/python/column-member-detailing.md)
when checking actual ties, bar paths or splice geometry.

| Param | Default | Description |
|-------|---------|-------------|
| `b_mm`, `D_mm` | Required | Section dimensions from 100 to 5,000 mm. For a circle supply its diameter in both fields. |
| `cover_mm` | `40.0` | Clear cover from 15 to 100 mm for the numerical spacing estimate. |
| `fck_nmm2`, `fy_nmm2` | `None` | Optional material inputs. Omission uses 25 and 415 N/mm². Accepted ranges are 15–80 and 250–600 N/mm². |
| `num_bars` | Required | Integer count from 3 to 60. The numerical result includes the minimum count check for the declared shape. |
| `bar_dia_mm` | Required | Uniform longitudinal bar diameter from 8 to 50 mm. The numerical result includes the minimum diameter check. |
| `tie_dia_mm` | `None` | Supplied tie diameter in mm. Omission selects the numerical minimum available standard size. |
| `is_circular` | `False` | Boolean. Use `True` for a circle and `False` for a rectangle. |
| `at_lap_section` | `False` | Boolean. Selects the numerical upper steel ratio of 4% for an ordinary section or 6% for the declared lap section. |
| `fck`, `fy` | `None` | Deprecated keyword-only aliases. Use one spelling per material. |

`ColumnDetailingResult` exposes `numeric_precheck_passed`, the individual
checks, the estimated spacing and transverse reinforcement limits, and
`physical_restraint_status`. `steel_ratio` is a fraction. The numerical
check returns `is_valid=False` while physical restraint remains HOLD.

**Reference:** IS 456 Cl 26.5.3

**Usage:**
```python
from structural_lib import api

precheck = api.detail_column_is456(
    b_mm=300, D_mm=450, num_bars=6, bar_dia_mm=16,
)
assert precheck.numeric_precheck_passed
assert precheck.physical_restraint_status == "HOLD"
assert precheck.is_valid is False
```

**FastAPI Endpoint:** `POST /api/v1/design/column/detailing`

---

### `check_column_ductility_is13920(*, b_mm, D_mm, clear_height_mm, bar_dia_mm, Ag_mm2, Ak_mm2, h_mm, provided_confining_spacing_mm, provided_confining_length_mm, provided_ash_mm2, is_is13920_applicable, applicability_basis, is_rectangular_section, fck_nmm2=None, fy_nmm2=None, fck=None, fy=None) → dict`

Check one rectangular-column geometry and explicitly provided special-confinement detail after the caller has established IS 13920 applicability. No cover, gross area, or confined-core geometry is inferred. Provided longitudinal reinforcement is not an input and is explicitly reported as not evaluated.

| Param | Type | Description |
|-------|------|-------------|
| `b_mm` | `float` | One rectangular column dimension (mm). Range: 200–5000 |
| `D_mm` | `float` | Other rectangular column dimension (mm). Range: 200–5000 |
| `clear_height_mm` | `float` | Clear height between floors (mm) |
| `bar_dia_mm` | `float` | Smallest longitudinal bar diameter (mm). Range: 8–50 |
| `Ag_mm2` | `float` | Actual gross rectangular area (mm²); must equal b×D |
| `Ak_mm2` | `float` | Actual confined-core area to hoop centerline (mm²) |
| `h_mm` | `float` | Longer hoop dimension measured to its outer face (mm) |
| `provided_confining_spacing_mm` | `float` | Provided special-confinement hoop spacing (mm) |
| `provided_confining_length_mm` | `float` | Provided special-confinement zone length (mm) |
| `provided_ash_mm2` | `float` | Provided hoop area within the spacing (mm²) |
| `is_is13920_applicable` | `bool` | Caller-confirmed applicability decision; must be a real boolean |
| `applicability_basis` | `str` | Non-empty basis for the applicability decision |
| `is_rectangular_section` | `bool` | Must be true; other section topologies are unsupported |
| `fck_nmm2` / `fck` | `float` | Concrete strength (N/mm²). Range: 15–80; `fck` is deprecated |
| `fy_nmm2` / `fy` | `float` | Hoop steel yield strength (N/mm²). Range: 250–600; `fy` is deprecated |

**Returns:** `dict` with the geometry verdict; maximum spacing; minimum confinement length; both rectangular `Ash` expression results and the governing requirement; provided-value verdicts; bounded `is_compliant`; applicability, standard, amendment-chain, clause, companion-standard, and not-evaluated-longitudinal provenance; and structured errors.

**Reference:** IS 13920:2016 with Amendments 1 and 2, Cl 7.1.1, 7.1.2, 7.6.1, and 7.6.1(c)(2). The separately reported 0.8% and 4.0% longitudinal limits reference IS 456:2000 Cl 26.5.3.1(a) and do not constitute a provided-steel check.

**Usage:**
```python
from structural_lib import api

result = api.check_column_ductility_is13920(
    b_mm=400, D_mm=500, clear_height_mm=3000,
    bar_dia_mm=20, fck=25, fy=415,
    Ag_mm2=200000, Ak_mm2=134400, h_mm=420,
    provided_confining_spacing_mm=100,
    provided_confining_length_mm=500,
    provided_ash_mm2=223,
    is_is13920_applicable=True,
    applicability_basis="Project seismic design basis",
    is_rectangular_section=True,
)
print(f"Compliant: {result['is_compliant']}")
```

**FastAPI Endpoint:** `POST /api/v1/design/column/ductile-detailing`

---

### `design_column_is456(Pu_kN, Mux_kNm=0.0, Muy_kNm=0.0, b_mm=0.0, D_mm=0.0, l_mm=0.0, end_condition='FIXED_FIXED', fck_nmm2=None, fy_nmm2=None, Asc_mm2=None, d_prime_mm=50.0, l_unsupported_mm=None, braced=True, M1x_kNm=None, M2x_kNm=None, M1y_kNm=None, M2y_kNm=None, *, fck=None, fy=None) → ColumnDesignResult`

Master entry point for column design per IS 456:2000. Automatically routes to the appropriate design checks based on column classification:
1. Effective length from end conditions (Cl 25.2, Table 28)
2. Column classification as SHORT or SLENDER (Cl 25.1.2)
3. Minimum eccentricity enforcement (Cl 25.4)
4. Short column: uniaxial or biaxial checks (Cl 39.5, 39.6)
5. Slender column: additional moments + biaxial (Cl 39.7)

**Supported decision boundary:** solid rectangular tied columns only. The
stable route represents total longitudinal steel as `Asc_mm2 / 2` on each of
two opposite faces at one `d_prime_mm`. Circular-section design, asymmetric or
perimeter-resolved layouts, arbitrary multilayer layouts, load-envelope/frame
analysis, and automatic reinforcement sizing are excluded. The separate
supplied-helix check is not a circular-column design workflow. The experimental
rectangular P-M-M fiber module remains an internal calculation experiment and
is not a stable design-decision API.

**Slender action contract:** signed end moments describe curvature, with
`abs(M1) <= abs(M2)` in each direction. The larger absolute end moment must
cover the independently declared applied magnitude (`Mux`/`Muy`), with an
absolute tolerance of 1e-9 kNm. A larger explicit end moment governs even
when the applied magnitude is smaller. An applied peak outside that end
envelope is rejected with `COLUMN_ACTION_CONFLICT`; the workflow does not
infer its location or second-order history. Each omitted legacy end value
retains its existing default `max(applied magnitude, minimum-eccentricity
moment)`. Explicit zero remains different from omission. Short-column
checks use the applied magnitudes; their signed-end fields are unused.

| Param | Type | Description |
|-------|------|-------------|
| `Pu_kN` | `float` | Factored axial load (kN). Must be ≥ 0 |
| `Mux_kNm` | `float` | Moment about x-axis (kNm). Default: 0.0 |
| `Muy_kNm` | `float` | Moment about y-axis (kNm). Default: 0.0 |
| `b_mm` | `float` | Column width (mm). Typical: 100–2000 |
| `D_mm` | `float` | Column depth (mm). Typical: 100–2000 |
| `l_mm` | `float` | Unsupported length (mm) |
| `end_condition` | `str` | End restraint: `'FIXED_FIXED'`, `'FIXED_HINGED'`, etc. |
| `fck_nmm2` | `float` | Required concrete strength (N/mm²); deprecated `fck` alias remains |
| `fy_nmm2` | `float` | Required steel yield strength (N/mm²); deprecated `fy` alias remains |
| `Asc_mm2` | `float` | Total longitudinal steel area (mm²) |
| `d_prime_mm` | `float` | Cover to centroid of reinforcement (mm). Default: 50.0 |
| `l_unsupported_mm` | `float \| None` | Unsupported length for min eccentricity. If None, uses l_mm |
| `braced` | `bool` | If True, braced frame. Default: True |
| `M1x_kNm` | `float \| None` | End moment 1 x-axis (slender columns). If None, uses max(Mux, minimum x moment) |
| `M2x_kNm` | `float \| None` | End moment 2 x-axis (slender columns). If None, uses max(Mux, minimum x moment) |
| `M1y_kNm` | `float \| None` | End moment 1 y-axis (slender columns). If None, uses max(Muy, minimum y moment) |
| `M2y_kNm` | `float \| None` | End moment 2 y-axis (slender columns). If None, uses max(Muy, minimum y moment) |

**Returns:** `dict` with keys: `is_safe`, `classification`, `le_x_mm`, `le_y_mm`, `slenderness_x`, `slenderness_y`, `emin_x_mm`, `emin_y_mm`, `Mux_design_kNm`, `Muy_design_kNm`, `governing_check`, `checks`, `clause_refs`, `warnings`

**Reference:** IS 456 Cl 25.1.2, 25.2, 25.4, 39.3, 39.5, 39.6, 39.7

**Usage:**
```python
from structural_lib import api

# Short column, uniaxial
result = api.design_column_is456(
    Pu_kN=800.0, Mux_kNm=120.0,
    b_mm=300.0, D_mm=450.0, l_mm=3000.0,
    fck=25.0, fy=415.0, Asc_mm2=2400.0,
)
print(f"Safe: {result['is_safe']}, Classification: {result['classification']}")
print(f"Governing: {result['governing_check']}")
```

**FastAPI Endpoint:** `POST /api/v1/design/column`

---

## 17. Footing Design Module (`codes/is456/footing/`) — v0.21+

IS 456 isolated-footing calculation functions live in the **IS 456 codes layer**
(`codes/is456/footing/`). The bounded concentric workflow described in Section
17.0 composes them through the canonical services API. The low-level functions
remain available for callers that need individual checks.

**Import path:**
```python
from structural_lib.codes.is456.footing import (
    size_footing,
    footing_flexure,
    footing_one_way_shear,
    footing_punching_shear,
)
```

### 17.0 Composed Concentric Isolated-Footing Workflow

```python
from structural_lib import (
    ConcentricIsolatedFootingInput,
    design_concentric_isolated_footing_is456,
)

result = design_concentric_isolated_footing_is456(
    ConcentricIsolatedFootingInput(...)
)
```

```python
def design_concentric_isolated_footing_is456(
    request: ConcentricIsolatedFootingInput,
) -> ConcentricIsolatedFootingResult
```

This development-preview route composes service-load plan sizing, factored-load
flexure, deterministic thickness search, one-way and punching shear, column-to-
footing load transfer, and optional provided-bar detailing. The final one-way
shear result uses the actual reinforcement selected by the detailing step; a
required-steel screening result is retained separately as evidence.

The request keeps service and factored actions independent and requires their
load-combination identifiers. Service axial load must already include footing
self-weight and overburden. Allowable soil pressure and the effective supporting
area basis are externally approved inputs with explicit source/provenance fields.
Every result retains the supported-case identity, exclusions, clause/source
bases, depth candidates, aggregate `PASS`/`FAIL`/`HOLD` statuses, and a qualified-
review requirement.

Supported geometry is a centred, concentrically loaded square or rectangular
isolated footing with uniform trial thickness. Eccentric or partial-contact
loading, moment transfer, combined/strap/raft/pile foundations, settlement and
soil-structure interaction, lateral/sliding/uplift/global-overturning checks,
and edge/corner punching or arbitrary geometry remain held.

Public support types are `api.ConcentricIsolatedFootingInput`,
`api.ConcentricIsolatedFootingResult`, `api.FootingDepthCandidate`,
`api.FootingDirectionalReinforcementDemand`, and `api.FootingProvenance`.

---

### 17.1 Footing Sizing (`size_footing`)

Size an isolated footing for safe bearing capacity per IS 456 Cl 34.1. Uses **service (unfactored)** loads for sizing as required by IS 456.

```python
def size_footing(
    P_service_kN: float,
    q_safe_kPa: float,
    a_mm: float,
    b_mm: float,
    M_service_kNm: float = 0.0,
    footing_type: FootingType = FootingType.ISOLATED_SQUARE,
) -> FootingBearingResult
```

| Param | Type | Description |
|-------|------|-------------|
| `P_service_kN` | `float` | Service (unfactored) axial load (kN). Must be > 0 |
| `q_safe_kPa` | `float` | Safe bearing capacity of soil (kPa = kN/m²). Must be > 0 |
| `a_mm` | `float` | Column dimension parallel to footing length (mm) |
| `b_mm` | `float` | Column dimension parallel to footing width (mm) |
| `M_service_kNm` | `float` | Service moment (kN·m). Default: 0.0 (concentric) |
| `footing_type` | `FootingType` | `ISOLATED_SQUARE` or `ISOLATED_RECTANGULAR` |

**Returns:** `FootingBearingResult` with sized footing dimensions and bearing check.

**Reference:** IS 456:2000, Cl. 34.1

**File:** `codes/is456/footing/bearing.py`

---

### 17.2 Footing Flexure (`footing_flexure`)

Calculate bending moment and required steel at column face per IS 456 Cl 34.2.3.1. Designs steel in **both directions** independently. For rectangular footings, applies Cl 34.3.1 steel distribution (central band). Uses **factored** loads.

```python
def footing_flexure(
    Pu_kN: float,
    L_mm: float,
    B_mm: float,
    d_mm: float,
    a_mm: float,
    b_mm: float,
    fck: float,
    fy: float,
) -> FootingFlexureResult
```

| Param | Type | Description |
|-------|------|-------------|
| `Pu_kN` | `float` | Factored axial load (kN) |
| `L_mm` | `float` | Footing length (mm) |
| `B_mm` | `float` | Footing width (mm) |
| `d_mm` | `float` | Effective depth (mm) |
| `a_mm` | `float` | Column dimension parallel to L (mm) |
| `b_mm` | `float` | Column dimension parallel to B (mm) |
| `fck` | `float` | Characteristic concrete strength (N/mm²) |
| `fy` | `float` | Steel yield strength (N/mm²) |

**Returns:** `FootingFlexureResult` with moment and steel area for both directions.

**Reference:** IS 456:2000, Cl. 34.2.3.1, 34.3.1, 26.5.2.1

**File:** `codes/is456/footing/flexure.py`

---

### 17.3 One-Way Shear (`footing_one_way_shear`)

Check one-way shear at distance d from column face per IS 456 Cl 34.2.4.1(a). Checks **both directions** independently and reports the governing (worse utilization) direction. Uses **factored** loads.

```python
def footing_one_way_shear(
    Pu_kN: float,
    L_mm: float,
    B_mm: float,
    d_mm: float,
    a_mm: float,
    b_mm: float,
    fck: float,
    pt: float = 0.15,
) -> FootingOneWayShearResult
```

| Param | Type | Description |
|-------|------|-------------|
| `Pu_kN` | `float` | Factored axial load (kN) |
| `L_mm` | `float` | Footing length (mm) |
| `B_mm` | `float` | Footing width (mm) |
| `d_mm` | `float` | Effective depth (mm) |
| `a_mm` | `float` | Column dimension parallel to L (mm) |
| `b_mm` | `float` | Column dimension parallel to B (mm) |
| `fck` | `float` | Characteristic concrete strength (N/mm²) |
| `pt` | `float` | Steel percentage for Table 19 lookup. Default: 0.15% |

> **Note:** No `fy` or `direction` parameter. Takes `pt` (steel percentage) directly and checks **both directions** internally.

**Returns:** `FootingOneWayShearResult` with governing direction info.

**Reference:** IS 456:2000, Cl. 34.2.4.1(a)

**File:** `codes/is456/footing/one_way_shear.py`

---

### 17.4 Punching Shear (`footing_punching_shear`)

Check punching (two-way) shear per IS 456 Cl 31.6.1. Critical perimeter at d/2 from column face. Permissible stress: ks × 0.25 × √fck where ks = min(1.0, 0.5 + βc). Uses **factored** loads.

```python
def footing_punching_shear(
    Pu_kN: float,
    L_mm: float,
    B_mm: float,
    d_mm: float,
    a_mm: float,
    b_mm: float,
    fck: float,
) -> FootingPunchingResult
```

| Param | Type | Description |
|-------|------|-------------|
| `Pu_kN` | `float` | Factored axial load (kN) |
| `L_mm` | `float` | Footing length (mm) |
| `B_mm` | `float` | Footing width (mm) |
| `d_mm` | `float` | Effective depth (mm) |
| `a_mm` | `float` | Column dimension parallel to L (mm) |
| `b_mm` | `float` | Column dimension parallel to B (mm) |
| `fck` | `float` | Characteristic concrete strength (N/mm²) |

> **Note:** No `fy` parameter — punching shear capacity depends only on concrete strength per Cl 31.6.3.

**Returns:** `FootingPunchingResult` with punching shear check.

**Reference:** IS 456:2000, Cl. 31.6.1, 31.6.3

**File:** `codes/is456/footing/punching_shear.py`

---

### 17.5 Usage Example

```python
from structural_lib.codes.is456.footing import (
    size_footing, footing_flexure, footing_one_way_shear, footing_punching_shear,
)

# Step 1: Size footing using SERVICE loads (Cl 34.1)
bearing = size_footing(P_service_kN=600, q_safe_kPa=150, a_mm=400, b_mm=400)
L, B = bearing.L_mm, bearing.B_mm

# Step 2: Design for flexure using FACTORED loads
flex = footing_flexure(Pu_kN=900, L_mm=L, B_mm=B, d_mm=450, a_mm=400, b_mm=400, fck=25, fy=415)

# Step 3: Check one-way shear
ows = footing_one_way_shear(Pu_kN=900, L_mm=L, B_mm=B, d_mm=450, a_mm=400, b_mm=400, fck=25)

# Step 4: Check punching shear
punch = footing_punching_shear(Pu_kN=900, L_mm=L, B_mm=B, d_mm=450, a_mm=400, b_mm=400, fck=25)
```

---

### 17.6 Bearing Stress & Pressure Checks

### `bearing_stress_enhancement(fck, A1_mm2, A2_mm2) → BearingStressEnhancementResult`

IS 456 Cl 34.4 — Bearing stress enhancement factor = √(A1/A2), capped at 2.0. Returns `api.BearingStressEnhancementResult`.

```python
result = api.bearing_stress_enhancement(fck=25, A1_mm2=160000, A2_mm2=40000)
print(result.enhancement_factor)  # 2.0 (capped)
```

### `api.BearingStressEnhancementResult`

Frozen dataclass: `basic_stress_mpa`, `enhancement_factor`, `permissible_stress_mpa`, `A1_mm2`, `A2_mm2`, `clause_ref`.

### `check_bearing_pressure(Pu_kN, fck, column_b_mm, column_D_mm, footing_B_mm, footing_L_mm) → BearingPressureCheckResult`

IS 456 Cl 34.4 — Column-footing interface bearing pressure check. Returns `api.BearingPressureCheckResult`.

```python
result = api.check_bearing_pressure(
    Pu_kN=900, fck=25, column_b_mm=400, column_D_mm=400,
    footing_B_mm=2000, footing_L_mm=2000,
)
assert result.is_safe
```

### `api.BearingPressureCheckResult`

Frozen dataclass: `actual_stress_mpa`, `permissible_stress_mpa`, `enhancement_factor`, `utilization_ratio`, `is_safe`, `A1_mm2`, `A2_mm2`, `Pu_kN`, `clause_ref`.

### 17.7 Footing Result Types

### `api.FootingBearingResult`

Frozen dataclass: `L_mm`, `B_mm`, `q_max_kPa`, `q_min_kPa`, `q_safe_kPa`, `pressure_type`, `utilization_ratio`, `is_safe`, `clause_ref`, `warnings`.

### `api.FootingFlexureResult`

Frozen dataclass: `Mu_L_kNm`, `Ast_L_mm2`, `pt_L_percent`, `cantilever_L_mm`, `Mu_B_kNm`, `Ast_B_mm2`, `pt_B_percent`, `cantilever_B_mm`, `d_mm`, `is_safe`. IS 456 Cl 34.5.

### `api.FootingOneWayShearResult`

Frozen dataclass: `tau_v_nmm2`, `tau_c_nmm2`, `Vu_kN`, `d_mm`, `critical_section_mm`, `utilization_ratio`, `is_safe`, `governing_direction`, `clause_ref`, `warnings`. IS 456 Cl 34.2.4.1(a).

### `api.FootingPunchingResult`

Frozen dataclass: `tau_v_nmm2`, `tau_c_nmm2`, `perimeter_mm`, `Vu_punch_kN`, `d_mm`, `beta_c`, `ks`, `utilization_ratio`, `is_safe`, `clause_ref`, `warnings`. IS 456 Cl 31.6.1.

---

## 18. Straight-Flight Staircase Workflow — Supported Case

```python
from structural_lib import StraightFlightStaircaseInput
from structural_lib import design_straight_flight_staircase_is456

result = design_straight_flight_staircase_is456(
    StraightFlightStaircaseInput(
        case_id="STAIR-01",
        lower_landing_effective_length_mm=750,
        going_mm=2700,
        upper_landing_effective_length_mm=1650,
        flight_width_mm=1500,
        riser_mm=160,
        tread_mm=270,
        waist_thickness_mm=250,
        landing_thickness_mm=200,
        lower_landing_superimposed_service_load_kn_per_m2=6,
        flight_superimposed_service_load_kn_per_m2=6,
        upper_landing_superimposed_service_load_kn_per_m2=6,
        lower_landing_load_share=0.5,
        upper_landing_load_share=1.0,
        concrete_unit_weight_kn_per_m3=25,
        ultimate_load_factor=1.5,
        load_basis_reference="reviewed-load-schedule:STAIR-01",
        effective_depth_mm=224,
        fck_n_per_mm2=20,
        fy_n_per_mm2=415,
        main_bar_diameter_mm=12,
        main_bar_spacing_mm=120,
        distribution_bar_diameter_mm=8,
        distribution_bar_spacing_mm=160,
    )
)
```

```python
def design_straight_flight_staircase_is456(
    request: StraightFlightStaircaseInput,
) -> StraightFlightStaircaseResult
```

The service composes horizontal effective-span geometry, explicit concrete
self-weight, caller-supplied superimposed service loads and load shares,
three-segment simply supported actions, singly reinforced flexure, supplied-bar
checks, ordinary one-way shear, and the unmodified basic span/depth boundary.
It returns `PASS`, `REVIEW_REQUIRED`, or `FAIL`; it never converts an unresolved
serviceability boundary into approval.

The only supported case is one cast-in-situ solid longitudinal straight
waist-slab flight with two collinear landing effective segments between outer
beam or wall supports. Alternate stair systems, transverse/stringer action,
IS 875 load generation, project combinations and envelopes, continuity,
modification factors, direct deflection, crack width, landing torsion, and
automatic bar selection remain held. `StraightFlightStaircaseProvenance`
retains workflow, load-basis, benchmark, clause, and source identities.

**FastAPI Endpoint:** `POST /api/v1/design/staircase/straight-flight`

---

## 19. Braced-Wall Workflow — Supported Case

```python
from structural_lib import BracedWallDesignInput
from structural_lib import design_braced_wall_is456

result = design_braced_wall_is456(
    BracedWallDesignInput(
        case_id="WALL-01",
        unsupported_height_mm=3000,
        lateral_restraint_spacing_mm=4000,
        wall_length_mm=4000,
        wall_thickness_mm=150,
        concrete_grade_nmm2=20,
        factored_axial_load_kn=2000,
        supplied_eccentricity_mm=0,
        vertical_bar_diameter_mm=8,
        vertical_bar_spacing_mm=250,
        horizontal_bar_diameter_mm=10,
        horizontal_bar_spacing_mm=250,
        bracing_basis_reference="reviewed-bracing:WALL-01",
        action_basis_reference="factored-actions:WALL-01",
        reinforcement_basis_reference="provided-bars:WALL-01",
    )
)
```

```python
def design_braced_wall_is456(
    request: BracedWallDesignInput,
) -> BracedWallDesignResult
```

The service composes the public IS 456:2000 Clause 32.2 braced-wall effective-
height, slenderness, eccentricity, empirical axial-capacity, demand, and
utilization checks with the Clause 32.5 minimum/provided vertical and
horizontal reinforcement checks. `BracedWallDesignProvenance` retains the
workflow, benchmark, clause, standard-source, bracing, action, and
reinforcement identities.

The only accepted case is one regular 100-200 mm thick one-grid braced wall
under caller-supplied factored in-plane vertical compression. Applied moments,
horizontal actions, shear, openings, two-grid walls, transverse-enclosure
design, seismic detailing, load generation, bar selection, and qualified
approval remain held.

**FastAPI Endpoint:** `POST /api/v1/design/wall/braced-axial`

---

## 20. Simply Supported Deep-Beam Workflow — Supported Case

```python
from structural_lib import SimplySupportedDeepBeamDesignInput
from structural_lib import design_simply_supported_deep_beam_is456

result = design_simply_supported_deep_beam_is456(
    SimplySupportedDeepBeamDesignInput(
        case_id="DEEP-01",
        centre_to_centre_span_mm=3000,
        clear_span_mm=2800,
        overall_depth_mm=2000,
        beam_width_mm=300,
        concrete_grade_nmm2=30,
        steel_grade_nmm2=500,
        factored_positive_moment_knm=900,
        main_bar_count=4,
        main_bar_diameter_mm=22,
        furthest_main_bar_from_tension_face_mm=250,
        main_bars_continuous_between_supports=True,
        main_bars_bundled=False,
        main_bar_splices_present=False,
        left_support_embedment_mm=850,
        right_support_embedment_mm=850,
        face_grid_count=2,
        vertical_side_bar_diameter_mm=10,
        vertical_side_bar_spacing_mm=300,
        horizontal_side_bar_diameter_mm=10,
        horizontal_side_bar_spacing_mm=250,
        geometry_basis_reference="reviewed-geometry:DEEP-01",
        bearing_nodal_zone_reference="qualified-bearing-nodal:DEEP-01",
        action_basis_reference="factored-positive-moment:DEEP-01",
        reinforcement_basis_reference="provided-bars:DEEP-01",
        support_type="simply_supported",
        solid_rectangular_section=True,
        openings_present=False,
        dapped_ends_present=False,
        top_loaded=True,
        hanging_action_required=False,
        bearing_nodal_zone_verified=True,
    )
)
```

```python
def design_simply_supported_deep_beam_is456(
    request: SimplySupportedDeepBeamDesignInput,
) -> SimplySupportedDeepBeamDesignResult
```

The service composes public IS 456:2000 Clause 29 effective-span,
classification, lever-arm, positive tie, placement, continuity and anchorage
checks with Amendment-3-corrected Clause 32.5 side-face reinforcement. It
retains the normalized Clause 26.2.1 development-length calculation and every
geometry, action, reinforcement, clause, amendment, and benchmark reference.

The only accepted case is one simply supported solid rectangular top-loaded
deep beam without openings, dapped ends, hanging action, or negative moment.
The caller supplies the positive factored moment and externally verifies
bearing/compression-nodal regions. Load/reaction generation, bearing or nodal
capacity, automatic sizing, bundles, splices, transverse-enclosure design,
generalized strut-and-tie, seismic design, nonlinear analysis, FEM, and
professional approval remain held.

**FastAPI Endpoint:** `POST /api/v1/design/deep-beam/simply-supported`

---

## 21. Regular Interior Flat-Slab Workflow — Supported Case

```python
def design_regular_interior_flat_slab_is456(
    request: RegularInteriorFlatSlabDesignInput,
) -> RegularInteriorFlatSlabDesignResult
```

The service composes the Clause 31 direct-design geometry and both-direction
moment distribution, rectangular-section flexural steel, caller-provided
straight-bar checks, reviewed span/depth comparison, and one full-perimeter
concrete-only punching check. Its typed provenance retains the geometry,
material, load, detailing, serviceability-acceptance, support-reaction,
punching, clause, amendment, source, and benchmark identities.

The only accepted case is one equal-span square interior solid panel in at
least three continuous spans each way under identical full uniform gravity
loading, with a centred square column, no drop or head, and externally reviewed
load, reaction, detailing, and span/depth bases. Unequal or rectangular panels,
exterior panels, openings, patterned or concentrated loads, unbalanced moment
transfer, punching reinforcement, equivalent-frame or FEM analysis, automatic
depth/bar selection, direct deflection, crack width, and professional approval
remain held.

**FastAPI Endpoint:** `POST /api/v1/design/flat-slab/regular-interior`

---

## 22. Symmetric Combined-Footing Workflow — Supported Case

```python
from structural_lib import (
    SymmetricCombinedFootingDesignInput,
    design_symmetric_combined_footing_is456,
)
from structural_lib.codes.is456.combined_footing import CombinedFootingDesignInput

request = SymmetricCombinedFootingDesignInput(
    case_id="COMBINED-01",
    footing=CombinedFootingDesignInput(...),
    qualified_review_required=True,
)
result = design_symmetric_combined_footing_is456(request)
```

```python
def design_symmetric_combined_footing_is456(
    request: SymmetricCombinedFootingDesignInput,
) -> SymmetricCombinedFootingDesignResult
```

The service composes the existing typed rigid uniform-pressure action kernel
and IS 456 strength/detailing checks without duplicating their structural math.
`SymmetricCombinedFootingDesignProvenance` retains the schema, code edition,
workflow, benchmark, exact clause and controlled-source identities, plus every
caller basis for geometry, rigidity, loads, bearing/settlement, distributed-
carrier cancellation, materials, detailing, supporting area, and dowel
transfer. `SymmetricCombinedFootingDesignStatus` is `PASS` or `FAIL`; a valid
inadequate provision remains a result, while unsupported input fails closed.

The only accepted case is exactly two identical square columns with equal
concentric axial loads on one symmetric rigid rectangular constant-depth
footing on soil under an externally approved uniform pressure model. The
caller supplies approved service/factored loads, soil/bearing/settlement and
rigidity bases, reinforcement, supporting-area, and dowel evidence. Unequal or
eccentric loads, property-line or trapezoidal geometry, flexible or variable
soil pressure, soil capacity and settlement calculation, shear or punching
reinforcement, automatic sizing, strap footings, pile caps, raft foundations,
and professional approval remain held.

Public support types are `api.SymmetricCombinedFootingDesignInput`,
`api.SymmetricCombinedFootingDesignProvenance`,
`api.SymmetricCombinedFootingDesignResult`, and
`api.SymmetricCombinedFootingDesignStatus`. The result always requires
qualified review and never grants complete engineering approval.

**FastAPI Endpoint:** `POST /api/v1/design/combined-footing/symmetric`

The transport uses strict nested request models, delegates all engineering
calculations to the Python service, and returns the same bounded action,
strength, provenance, held-case, review, and false-approval result.

---

## 23. Property-Line Strap-Footing Workflow

```python
from structural_lib import (
    PropertyLineStrapFootingDesignInput,
    design_property_line_strap_footing_is456,
)
from structural_lib.codes.is456.strap_footing import StrapFootingDesignInput

request = PropertyLineStrapFootingDesignInput(
    case_id="STRAP-01",
    footing=StrapFootingDesignInput(...),
    qualified_review_required=True,
)
result = design_property_line_strap_footing_is456(request)
```

```python
def design_property_line_strap_footing_is456(
    request: PropertyLineStrapFootingDesignInput,
) -> PropertyLineStrapFootingDesignResult
```

The service composes the typed equal-pressure analysis and strap strength/
detailing kernels without duplicating structural math. Its provenance retains
the code edition, workflow, benchmark, clause/source identities, and every
caller basis for geometry, rigidity, strap isolation, loads, bearing/
settlement, footing carriers, strap line load, load pattern, both footing
slabs, transfer, construction, materials, detailing, and durability cover.

The only accepted case is two separate rectangular constant-depth footings on
soil with one exterior square column eccentric toward the property line, one
centred interior square column, and one straight prismatic strap isolated from
soil bearing. Equal uniform net pressure and a common service/factored action
multiplier are required. Footing-slab design, transfer regions, connections,
soil capacity, settlement, alternate layouts/actions, automatic sizing or
reinforcement, React, release, and professional approval remain held.

Public support types are `api.PropertyLineStrapFootingDesignInput`,
`api.PropertyLineStrapFootingDesignProvenance`,
`api.PropertyLineStrapFootingDesignResult`, and
`api.PropertyLineStrapFootingDesignStatus`. A valid inadequate provision
returns `FAIL`; unsupported input fails closed. The result always requires
qualified review and never grants complete engineering approval.

**FastAPI Endpoint:** `POST /api/v1/design/strap-footing/property-line`

The transport uses strict nested request models, delegates all engineering
calculations to the Python service, and returns the same bounded action,
strength, provenance, held-case, review, and false-approval result.

---

## API Levels — Which Should I Use?

structural_lib provides three API levels. Choose based on your use case:

### Level 1: High-Level API (`api.*`) — Recommended for most users

```python
from structural_lib.services import api

# Single-case design (flexure + shear + optional serviceability)
result = api.design_beam_is456(
    units="IS456", b_mm=300, D_mm=500, d_mm=450,
    fck_nmm2=25, fy_nmm2=500, mu_knm=150, vu_kn=100,
)

# Bounded sagging T-beam route from supplied factored actions
t_beam = api.design_flanged_beam_is456(
    units="IS456",
    beam_type="T",
    moment_region="sagging",
    load_case_basis="single_factored_case",
    mu_knm=200,
    vu_kn=150,
    bw_mm=300,
    D_mm=550,
    d_mm=500,
    span_mm=6000,
    flange_thickness_mm=150,
    flange_overhang_left_mm=350,
    flange_overhang_right_mm=350,
    fck_nmm2=25,
    fy_nmm2=500,
)

# Design + detailing in one call
full = api.design_and_detail_beam_is456(
    units="IS456", beam_id="B1", story="GF", span_mm=6000,
    b_mm=300, D_mm=500, d_mm=444, mu_knm=150, vu_kn=100,
)
```

**Use when:** You want the documented combined workflow for its stated geometry,
load, and reinforcement assumptions. It is not an all-checks or whole-code route.
**Returns:** Typed dataclasses (`ComplianceCaseResult`, `DesignAndDetailResult`).

### Level 2: Module-Level Functions — For specific calculations

```python
from structural_lib.codes.is456.beam.flexure import design_singly_reinforced
from structural_lib.codes.is456.beam.shear import design_shear

# Just flexure design
flexure = design_singly_reinforced(b=300, d=450, d_total=500, mu_knm=120, fck=25, fy=500)

# Just shear check
shear = design_shear(vu_kn=100, b=300, d=450, fck=25, fy=415, asv=100, pt=1.0)
```

**Use when:** You need a specific IS 456 calculation without the full pipeline.
**Returns:** Individual result dataclasses (`FlexureResult`, `ShearResult`).

### Level 3: Direct Code Functions — For advanced/research use

```python
from structural_lib.codes.is456.materials import get_xu_max_d

ratio = get_xu_max_d(fy=500)  # Returns 0.46 for Fe500
```

**Use when:** You need low-level IS 456 constants or helper functions.
**Returns:** Primitive values (float, dict).

### Decision Tree

| Question | → API Level |
|----------|-------------|
| "I want to design a beam/column" | Level 1: `api.design_beam_is456()` |
| "I want design + detailing + BBS + report" | Level 1: `api.design_and_detail_beam_is456()` + `api.compute_bbs()` |
| "I just need shear capacity" | Level 2: `shear.design_shear()` |
| "I need xu_max/d ratio for Fe500" | Level 3: `materials.get_xu_max_d(500)` |
| "I'm importing from ETABS CSV" | Level 1: `api.create_jobs_from_etabs_csv()` |
| "I want end-to-end with report" | See `Python/examples/end_to_end_workflow.py` |
