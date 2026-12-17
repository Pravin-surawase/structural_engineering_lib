---
owner: Main Agent
status: active
last_updated: 2026-12-17
doc_type: guide
tags: [beam, api, websocket, compatibility]
---

# Supplied-beam check V1 to V2 migration

`POST /api/v1/design/beam/check` keeps its path and OpenAPI operation ID,
`check_beam_api_v1_design_beam_check_post`. Its former flat request was not a
truthful supplied-reinforcement check: accepted compression steel, effective
depth, stirrup area, and stirrup spacing did not all reach the engineering
calculation. The route now rejects that flat shape before calculation and
accepts only `beam-supplied-check/v2`.

## V1 field disposition

`DEPRECATED` means the old spelling is no longer accepted at this route and the
row gives its explicit V2 replacement. `REJECTED` means no compatibility value
is inferred. The route never silently ignores an accepted field.

| V1 field or behavior | Disposition | V2 replacement or reason |
|---|---|---|
| `width` | `DEPRECATED` | `section.b_mm` |
| `depth` | `DEPRECATED` | `section.D_mm` |
| `moment` | `DEPRECATED` | `actions.mu_knm` |
| `shear` | `DEPRECATED` | `actions.vu_kn`; omission is rejected instead of defaulting to zero |
| `ast_provided` | `DEPRECATED` | `reinforcement.tension`, with explicit diameter and bars per layer |
| `asc_provided` | `DEPRECATED` | `reinforcement.compression_or_hanger`, with explicit layers |
| `stirrup_area` | `DEPRECATED` | `reinforcement.stirrup_diameter_mm` plus `reinforcement.stirrup_legs`; area is calculated from those declared dimensions |
| `stirrup_spacing` | `DEPRECATED` | `reinforcement.stirrup_spacing_mm` |
| `fck` | `DEPRECATED` | `materials.fck_nmm2` |
| `fy` | `DEPRECATED` | `materials.fy_nmm2`; also provide `materials.fy_transverse_nmm2` |
| `clear_cover` | `DEPRECATED` | `reinforcement.clear_cover_mm`; a derived depth basis must repeat the same cover explicitly |
| `effective_depth` | `DEPRECATED` | Supply exactly one of `section.d_mm` or `section.effective_depth_basis` |
| Flat V1 object, partial V2 object, unknown fields, numeric strings, booleans as numbers, or non-finite values | `REJECTED` | HTTP returns a typed 422 problem; WebSocket returns terminal `beam-supplied-check-error/v2` with `ERROR` |
| Hidden defaults for identity, tension face, bar layout, selection constraints, support widths, or source references | `REJECTED` | These facts must be supplied explicitly. Omitted support widths produce a typed engineering `HOLD`, not an adequate Boolean |

Every accepted V2 engineering field is consumed by the shared supplied-check
service or carried into its canonical request/result evidence. In particular,
effective depth, compression/hanger layers, actual tension-steel area, stirrup
diameter/legs/spacing, bar type, bend flags, selection constraints, support
basis, source references, identity, tension face, and correlation identity are
not transport-only values.

## Result and transport behavior

### Recheck earlier supplied results

The V2 request and result names are unchanged. Identify the build that
produced a stored result using its archive hash or source revision. A version
or schema name alone cannot establish that the physical calculation ran.

The following synthetic controls reproduced incorrect results on the listed
published wheels. The ranges cover the actual releases tested through
`0.32.1`. They identify calculations to revisit, without predicting the
outcome for any particular project.

| Published wheels tested | Observed result | What to rerun |
| --- | --- | --- |
| `0.25.0` through `0.32.1` (13 wheels) | Four 25 mm tension bars passed the supplied check despite exceeding the limiting neutral-axis depth. A matching reinforcement choice also entered the cost ranking. | Rerun V2 supplied checks and candidate searches. Rebuild shortlists, selections and dependent reports. |
| `0.24.0a1`, `0.24.0` and the same 13 later wheels | Gravity reported PASS on both beams with two layers of five 16 mm bars. The section exceeded the depth limit. | Rerun gravity beam components and rebuild calculation books, including those with an overall HOLD. |
| `0.25.0` through `0.32.1` | Top tension passed without evaluated anchorage. A separate high-link case reported 1,762.35 kN against a 403.62 kN section cap. Both totals passed the 60 kN demand. | Recheck top-tension support evidence and recalculate shear capacity and utilization even when the original verdict was PASS. |

Keep the original report and inputs, then follow these steps with a build
verified against the affected cases.

1. Replay the original action, section, layer spacings, cover, support evidence
   and source revisions. If those inputs cannot be recovered, keep the result
   unresolved. A steel area or a bar recommendation cannot reconstruct them.
2. Read `longitudinal.checks.physical_flexure`. Its `input_hash` must match
   `result_envelope.result_identity.input_hash`. The capacity ID alone can
   recur under different moments. Require completed, applicable physical
   evidence before using a PASS.
3. Inspect both `result_envelope.engineering_status` and `overall_status`.
   A missing support can give overall HOLD alongside engineering FAIL. Keep
   all issues, including `FLEXURE.OVER_REINFORCED`. Use `detailing_status`
   to distinguish detailing from the physical check.
4. Rebuild affected [candidate evaluations and rankings](../library/reference/wp08-beam-optimization.md#project-candidate-search-projections)
   and [gravity calculation books](../specs/building-gravity-v1.md) from their
   inputs. Regenerate derived exports and review them again. Keep old decisions
   as history. Old candidate passes without bound physical evidence cannot
   qualify a new ranking.

The standalone `evaluate_supplied_beam_reinforcement_v1` checks detailing
against supplied steel demands. Its inputs do not include a moment. Use
[`beam.check_supplied`](../cookbook/python/beam-supplied-check.md) for a
physical section decision in this rectangular scope.

### Wire results

REST and WebSocket return the same `beam-supplied-check-result/v2` data object.
The terminal status vocabulary is `PASS`, `FAIL`, `HOLD`, and `ERROR`; normal
engineering results use the first three, while transport/intake failures use
the error contract. `HOLD` must never be converted to an adequate Boolean.

The WebSocket client message is `{"type":"check_beam","params":<V2 request>}`.
It emits exactly one terminal `check_result` or `error` message and preserves
`correlation_id`. The checked-in machine schema is
[`beam-supplied-check-websocket-v2.schema.json`](../reference/beam-supplied-check-websocket-v2.schema.json).
The live HTTP request/response schema remains authoritative in `/openapi.json`.

## Maintained callers

- Python: `StructuralDesignClient.check_supplied_beam_v2(request)`
- TypeScript: `StructuralDesignClient.checkSuppliedBeam(request)`
- React: `checkSuppliedBeam(request)`
- Python facade: `structural_lib.design.is456.beam.check_supplied(request)`

Callers must build the nested V2 request; there is intentionally no automatic
flat-payload adapter because the old area-only inputs cannot reconstruct exact
bar layers, transverse steel, source references, or a complete effective-depth
basis.
