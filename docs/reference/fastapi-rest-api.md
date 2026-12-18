---
owner: Main Agent
status: active
last_updated: 2026-08-17
doc_type: reference
complexity: intermediate
tags: [fastapi, rest, openapi, is456]
---

# FastAPI REST API Reference

**Type:** Reference
**Audience:** Developers
**Status:** Active
**Importance:** High
**Created:** 2026-01-24
**Last Updated:** 2026-08-17

---

## Overview

The FastAPI application exposes the maintained Python calculation services to
the React workbench and external clients. FastAPI and React are current
exact-head application surfaces rather than contents of the 0.24.0 wheel; the
live generated OpenAPI document records the active application contract.

| Environment | Base URL |
|---|---|
| Local development | `http://127.0.0.1:8000` |
| Docker evaluation | `http://localhost:8000` |
| Production | Deployment-specific; do not expose the default open-mode service |

Interactive, generated documentation is available from a running application:

| Endpoint | Purpose |
|---|---|
| `GET /docs` | Swagger UI |
| `GET /redoc` | ReDoc |
| `GET /openapi.json` | Current OpenAPI document |

The checked-in compatibility snapshot is
`fastapi_app/openapi_baseline.json`. Use the live document for request and
response generation, and use the snapshot to detect unintended contract drift.

## Authentication boundary

Local development defaults to open mode. Production-like profiles
(`production`, `prod`, or `staging`) fail during application construction unless
`AUTH_ENABLED=true` and `JWT_SECRET_KEY` is a non-placeholder value of at least
32 characters. The production Compose profile declares both requirements;
direct local development keeps the current open default.

When authentication is enabled, send:

```http
Authorization: Bearer <jwt-token>
```

Do not place the local development configuration directly on the public
internet.

## Response envelope

Maintained JSON calculation endpoints return a common outer envelope:

```json
{
  "success": true,
  "data": {}
}
```

`success: true` means only that the HTTP operation returned its declared payload.
It is not an engineering PASS. Read calculation fields from `data`, and read the
canonical disposition from `data.result_envelope.engineering_status` whenever a
calculation-bearing response exposes it. Compatibility booleans such as
`data.success`, `is_safe`, or `is_adequate` do not replace that envelope.

Validation failures use the same boundary:

```json
{
  "success": false,
  "data": null,
  "error": {
    "schema_version": "structural-problem/v1",
    "code": "REQUEST_VALIDATION_ERROR",
    "message": "Request validation failed",
    "details": []
  }
}
```

The same `ProblemResponse` is declared for every maintained JSON 400, 401, 403,
404, 409, 422, 429, 500, and 503 response.

Health checks, file downloads, server-sent events, and WebSockets use their
endpoint-specific response contracts rather than the JSON calculation envelope.

## Health checks

### `GET /health`

```json
{
  "status": "healthy",
  "version": "0.23.1a2",
  "timestamp": "<ISO-8601 timestamp>",
  "uptime_seconds": 0.0
}
```

### `GET /health/ready`

```json
{
  "ready": true,
  "checks": {
    "compute_engine": true,
    "structural_lib": true
  }
}
```

### `GET /health/info`

```json
{
  "api_version": "0.23.1a2",
  "python_version": "<runtime version>",
  "platform": "<runtime platform>",
  "structural_lib_available": true
}
```

## Executable beam-design example

### `POST /api/v1/design/beam`

Request units are explicit in the model descriptions: section dimensions and
cover are millimetres, moment is kN·m, shear is kN, and material strengths are
N/mm².

```bash
curl -X POST http://127.0.0.1:8000/api/v1/design/beam \
  -H "Content-Type: application/json" \
  -d '{
    "width": 300,
    "depth": 500,
    "moment": 150,
    "shear": 75,
    "fck": 25,
    "fy": 500,
    "clear_cover": 25
  }'
```

A successful response has this maintained shape. Numeric values are deliberately
not frozen in the guide; calculation regression evidence owns exact values.

```json
{
  "success": true,
  "data": {
    "success": true,
    "message": "Design complete: Ast = ... mm²",
    "flexure": {
      "ast_required": 0.0,
      "ast_min": 0.0,
      "ast_max": 0.0,
      "xu": 0.0,
      "xu_max": 0.0,
      "is_under_reinforced": true,
      "moment_capacity": 0.0,
      "asc_required": 0.0
    },
    "shear": {},
    "ast_total": 0.0,
    "asc_total": 0.0,
    "utilization_ratio": 0.0,
    "effective_depth_used": 0.0,
    "effective_depth_basis": {
      "contract_version": "effective-depth-basis/v1",
      "source": "DERIVED",
      "D_mm": 500.0,
      "d_mm": 457.0,
      "effective_depth_basis": {
        "clear_cover_mm": 25.0,
        "stirrup_diameter_mm": 8.0,
        "tension_bar_diameter_mm": 20.0
      }
    },
    "result_envelope": {
      "schema_version": "structural-result-envelope/v2",
      "intake_status": "VALID",
      "calculation_status": "COMPLETED",
      "engineering_status": "PASS",
      "review_status": "QUALIFIED_REVIEW_REQUIRED",
      "qualified_review_required": true,
      "freshness_status": "CURRENT",
      "overall_status": "PASS",
      "issues": []
    },
    "warnings": []
  }
}
```

Python client using the raw HTTP contract:

```python
import httpx

response = httpx.post(
    "http://127.0.0.1:8000/api/v1/design/beam",
    json={
        "width": 300,
        "depth": 500,
        "moment": 150,
        "shear": 75,
        "fck": 25,
        "fy": 500,
        "clear_cover": 25,
        "stirrup_dia_mm": 8,
        "main_bar_dia_mm": 20,
    },
    timeout=30.0,
)
response.raise_for_status()
payload = response.json()
design = payload["data"]
assert design["result_envelope"]["engineering_status"] in {"PASS", "FAIL", "HOLD"}
print(f"Ast required: {design['flexure']['ast_required']:.1f} mm²")
```

The v1 beam transport keeps these field names for compatibility but validates
them strictly. `width`, `depth`, `moment`, `shear`, `fck`, `fy`,
`clear_cover`, `stirrup_dia_mm`, and `main_bar_dia_mm` are required; numeric
strings, booleans used as numbers, unknown fields, and invalid domains return a
4xx intake error. `torsion` remains optional for the ordinary non-torsion route.
`effective_depth` may be supplied explicitly; when it is omitted, the service
derives it only from the complete explicit cover, stirrup-diameter, and
main-bar-diameter basis above.

These examples are exercised by
`fastapi_app/tests/test_public_documentation_contract.py`.

### Supplied-beam V2 check

`POST /api/v1/design/beam/check` accepts only the nested
`beam-supplied-check/v2` contract. It requires explicit identity, correlation,
section/depth basis, materials, actions, reinforcement layers, stirrups,
selection constraints, and source references. Missing support widths hold
anchorage and the overall decision. A known failure remains visible in
`result_envelope.engineering_status` and the issue list. REST and WebSocket
return the same `beam-supplied-check-result/v2` data. Each response includes
`longitudinal.checks.physical_flexure` with the signed moment, tension face,
request hash, capacity identity, neutral-axis depths and decision. The other
checks include `detailing_status` and `has_known_failure`.

The old flat field names are not adapted or silently ignored. See the
[field-by-field V1 migration](../migration/beam-supplied-check-v2.md), the live
OpenAPI document for HTTP, and the checked-in
[WebSocket machine schema](beam-supplied-check-websocket-v2.schema.json).
For a rejected frame with one recognizable `check_beam` operation, the
connection sends a V2 terminal error. If the frame fails strict JSON
decoding, its correlation ID is null. Frames whose operation cannot be
identified receive a connection-level error.

### `POST /api/v1/design/beam/torsion`

```bash
curl -X POST http://127.0.0.1:8000/api/v1/design/beam/torsion \
  -H "Content-Type: application/json" \
  -d '{
    "width": 300,
    "depth": 500,
    "torsion": 10,
    "moment": 120,
    "shear": 80,
    "effective_depth": 450,
    "corner_bar_centres_mm": [200, 400],
    "d_opposite_mm": 450
  }'
```

| Field | Unit | Required or default |
| --- | --- | --- |
| `width`, `depth` | mm | Required overall section dimensions |
| `torsion`, `moment` | kN·m | Required factored torsion and bending; torsion must be positive |
| `effective_depth` | mm | Required depth to the tension reinforcement centreline |
| `corner_bar_centres_mm` | mm | Required pair of centre-to-centre dimensions, width first and depth second |
| `d_opposite_mm` | mm | Required effective depth for opposite-face tension |
| `shear` | kN | Factored shear, defaults to 0 |
| `fck`, `fy` | N/mm² | Concrete and longitudinal steel grades, default to 25 and 500 |
| `fy_transverse_nmm2` | N/mm² | Defaults to null, which uses `fy` subject to the transverse grade check |
| `clear_cover`, `stirrup_dia` | mm | Default to 25 and 8 |
| `pt` | % | Tension steel percentage, defaults to 1.0 |

The three reinforcement geometry fields require explicit values. A missing or
null value returns 422. HTTP 200 carries the calculation result. Read
`data.is_safe`, `data.warnings`, and the clause-related output quantities to
review the checks.

### `POST /api/v1/detailing/beam`

Returns the selected start-section tension bars, requested compression bars,
and link arrangement. Development lengths use the actual selected diameters
and concrete strength. The response uses unrounded millimetres with the
IS 456 Clause 26.2.1.1 bond basis for each stress state.

| Request fields | Units, defaults and behavior |
| --- | --- |
| `width`, `depth`, `ast_required` | Required rectangular section dimensions in mm and tension steel area in mm². |
| `asc_required` | Compression steel area in mm². Defaults to 0, which gives an empty compression list and `ld_compression=0`. |
| `asv_required` | Required link area per unit length in mm²/mm. Defaults to 0. A positive value selects the compatibility profile's 100 mm start spacing, whose provided area must meet the requested value for `data.success=true`. |
| `fck`, `fy`, `clear_cover` | Strengths in N/mm² and cover in mm. Default to 25, 500 and 25. The detailing calculation accepts fck from 15 to 80 and fy from 250 to 550. |
| `preferred_bar_dia` | Defaults to `null`. The first entry, when supplied, sets the starting standard diameter in mm for tension bar selection. Compression uses automatic selection. |
| `max_layers` | Defaults to 3. A returned start arrangement that exceeds the limit sets `data.success=false` and gives a warning. |
| `span_length`, `is_continuous` | Span in mm defaults to `null`, which uses 12 times the section depth. The continuity flag defaults to `false` and is retained for compatibility with the start-section projection. |

Run this example against the local development server. The response's
`data` contains a 20 mm tension selection and a 12 mm compression selection,
with `ld_tension=906.25` and `ld_compression=435.0`.

```bash
curl --fail-with-body -sS http://127.0.0.1:8000/api/v1/detailing/beam \
  -H 'Content-Type: application/json' \
  -d '{"width":300,"depth":500,"ast_required":850,"asc_required":300,
       "fck":30,"fy":500,"preferred_bar_dia":[20],"max_layers":2}'
```

`anchorage_length` reports the required straight tension development length.
Member-specific anchorage checks additionally use support geometry and bar
paths. The response reports link area in mm² per metre, and bar spacing is
the clear gap in mm between bars.

### Download responses

| Operation | Successful media types |
| --- | --- |
| `POST /api/v1/export/bbs` | `text/csv` |
| `POST /api/v1/export/dxf` | `application/octet-stream` |
| `POST /api/v1/export/report` | `text/html`, `application/json`, or `application/pdf` for a legacy request |
| `POST /api/v1/export/building-summary` | `text/csv`, `text/html`, `application/pdf` |

Each success response carries a `Content-Disposition` attachment filename.
Decode JSON responses as objects and read the other formats as file bytes.
The live OpenAPI schema lists the available formats.

## Endpoint families

The live OpenAPI document is authoritative for every field. The main endpoint
families are:

| Family | Representative operations |
|---|---|
| Beam design | `POST /api/v1/design/beam`, `/beam/check`, `/beam/torsion` |
| Column design | classification, axial, uniaxial, biaxial, long-column, detailing |
| Library core | bounded slab and footing workflows |
| Detailing | beam layout, anchorage, development length, standard bar areas |
| Compliance | ductility, slenderness, anchorage, deflection, crack width |
| Import | combined CSV, dual CSV, ETABS/sample workflows |
| Geometry | beam, cross-section, building, and full reinforcement geometry |
| Insights | batch dashboard and design insight operations |
| Optimization | cost and Pareto beam optimization |
| Export | BBS, DXF, HTML/PDF reports, CSV summaries, and BOQ |
| Runtime | health, readiness, system information, SSE, and WebSocket updates |

Three preview contracts have additional fail-closed boundaries:

- `POST /api/v1/analysis/loads/simple` accepts finite UDL/point inputs,
  validates every location against `span_mm`, honors explicit partial-UDL
  `end_position_mm`, and inserts off-grid discontinuities/extrema into the
  returned arrays. `num_points` is display density, not engineering accuracy.
- `POST /api/v1/analysis/beam/smart` requires explicit `effective_depth` and
  `span_length`. It exposes canonical flexure/shear checks, utilization,
  remaining-capacity margin, core advisory scores, and core cost analysis; the
  transport does not invent a depth, span, clause check, score meaning, or cost.
- `POST /api/v1/export/bbs` and `/api/v1/export/dxf` require a finite positive
  `span_length` and strict request types. They reject unknown fields before
  detailing or artifact creation instead of substituting a span from section
  depth. The valid BBS reference remains exactly nine line items.
- `POST /api/v1/design/beam` rejects `rebar_layers` with an explicit scope hold
  because the v1 calculation does not consume supplied layer layouts. Use the
  maintained detailing/check workflow rather than assuming those values affect
  the primary design response.
- `POST /api/v1/geometry/building` is visualization-only. Every member and its
  section are typed and validated together, duplicate identities block, and
  `unit_scale` is receipted as millimetres per source coordinate unit. This
  route does not create an analysis model, infer connectivity or loads, design
  members, or approve a building.

Use Swagger/ReDoc or the OpenAPI JSON instead of copying an undocumented model
from another endpoint. Some Python-level names intentionally differ from REST
names because unit conversion occurs at the service boundary.

## Client generation status

Raw HTTP plus the live OpenAPI document is the supported integration path for
the exact-head application. Every maintained JSON 2xx operation declares a
response schema; binary downloads and SSE routes declare their non-JSON response class.
The development clients under `clients/` have been regenerated from this
snapshot and correctly unwrap `{success, data}`. They remain unpublished preview
templates rather than a stable client-package promise.

Regenerate after an intentional OpenAPI change with:

```bash
.venv/bin/python scripts/validate_api_contracts.py --diff
.venv/bin/python scripts/generate_client_sdks.py
```

## Validation commands

```bash
.venv/bin/pytest fastapi_app/tests/test_public_documentation_contract.py -q
.venv/bin/python scripts/validate_api_contracts.py
./run.sh test --fastapi
```

## Related documents

- [Canonical result and transport contract](canonical-result-contract.md)
- [Which API should I use?](api-levels.md)
- [Python API reference](api.md)
- [FastAPI deployment guide](../guides/fastapi-deployment-guide.md)
- [Engineering evidence boundary](../verification/is456-library-first-evidence.md)
