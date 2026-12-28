---
owner: Main Agent
status: active
last_updated: 2026-12-28
doc_type: guide
complexity: intermediate
tags: [slab, serviceability, canonical-api, library-030]
---

# Direct One-Way Slab Serviceability

Use `structural_lib.design.is456.slab.load_direct_service` and
`check_direct_service` for a one-metre tributary strip between two simple
support lines with two free transverse edges. Supply the actual bottom main
bar axes, the crossing distribution layer, the aggregate and nominal cover.
The main bars occupy one centred periodic row without laps in the checked
strip. The result retains the bar axes and uses their actual depth in the
calculation.

Supply the total and sustained unfactored UDL rows for the same analysis and
reinforcement revisions. The check reconciles the concurrent midspan moment
and end shear against the declared span and UDL. Supply the loading age, the
finishes and assessment ages, and the creep coefficients and free shrinkage
strains at those ages. Those coefficients and strains are project inputs.
The transient load enters only at assessment. The result reports the
increment from the actual deflection at finishes.

The scope covers elastic gravity flexure, mild exposure and one way action.
It uses IS 456 Clause 23.2 limits, Annex C deflection and Annex F flexural
crack width with no tension-stiffening reduction. The separate strength,
support anchorage, fire cover and construction tolerance checks still apply.
[IS 456 Clauses 23.2, 24 and Annexes C and F](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf)

## Replay the reference

From the repository root, select a case from the
[frozen B01 fixture](../../verification/library-030-serv03-b01-service.json).

```bash
./scripts/python_runtime.sh Python/examples/slab_direct_service_reference.py \
  --fixture docs/verification/library-030-serv03-b01-service.json \
  --case b01_service_history
```

| Case | Expected result |
| --- | --- |
| `b01_service_history` | PASS with 2.574 mm final and 1.230 mm after-finishes deflection, and zero calculated flexural crack width. |
| `cracked_width_control` | PASS with 0.281 mm crack width against 0.30 mm. |
| `longer_span` | Deflection FAIL, with 19.991 mm at the elastic 5.25 kN/m² witness against an 18 mm final limit. Full-load deflection has no reported value and crack width is HOLD. |
| `longer_span_without_witness` | Both direct checks HOLD outside the elastic ranges. |
| `missing_history`, `stale_reinforcement`, `missing_support_evidence` | HOLD with the missing or stale basis identified. |

## Check two installation dates and prescribed seat movements

The [F09 changes](../../planning/engineering-verification.md#f09-results)
are in source after 0.34.0. This example extends the saved B01 input with
a weightless partition on day 28 and synthetic downward movements in mm.
Run from the repository root using the checked-out Python package.

```python
import json
from pathlib import Path

from structural_lib.design.is456 import slab

path = Path("docs/verification/library-030-serv03-b01-service.json")
raw = json.loads(path.read_text())["cases"]["b01_service_history"]["request"]
history = raw["history"]
history["source_reference"] = "B01 trial with imposed support displacements"
history["partition"] = {
    "age_days": 28,
    "creep_coefficient": 0,
    "shrinkage_strain": 0,
    "support_displacements_mm": [0, 0],
}
history["finishes"]["support_displacements_mm"] = [0, 0.4]
history["assessment"]["support_displacements_mm"] = [0, 2]
result = slab.check_direct_service(slab.load_direct_service(raw))
print(result.engineering_status.value, result.issues)
check = result.calculation.get("deflection", {})
for name, profile in check.get("profiles", {}).items():
    print(name, profile["peak_mm"], profile["station_mm"], profile["chord_peak_mm"])
```

Each station is measured from the left support. Each pair gives the left
and right movements from the original as-cast line, positive down. Omit
all pairs for fixed seats. A moving-seat request needs pairs at every
stage. Reversal, known prior unloading, restraint and continuity require
another model. Use `prior_peak_load_kn_per_m2` to declare earlier loading.
The analysis holds if that peak exceeds the load before finishes.

The `initial_total` profile uses the elastic full load and assessment
seat positions. The two post-installation profiles subtract displacements
at matching stations. Read `governing_increment`, `after_installation_pass`
and `final_pass` when available. Keep the overall status and issues with
the numbers. The [P1 and P3 cases](../../../Python/tests/integration/test_staged_slab_deflection.py)
show how to provide a centred row over `section.layout_width_mm` while
retaining loads and steel area per metre.

For a permanent increment applied just before the finishes, include it
once in the sustained UDL and state its share in
`history.finish_added_load_kn_per_m2`. Supply its separate
`finish_load_creep_at_assessment`. The other creep coefficients apply to
the original load. This route requires uncracked sustained flexure and
excludes an earlier partition. A material model for unloading or changes
in fixity remains outside this calculation.
