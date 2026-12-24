---
owner: Main Agent
status: active
last_updated: 2026-12-25
doc_type: guide
complexity: intermediate
tags: []
---

# Compatibility and Low-Level Python Recipes

Advanced snippets for maintained compatibility and low-level calculation APIs.

These are not the starting point for a new integration and may emit deprecation
warnings before v1.0. Start with the [canonical beam recipe](python/beam.md) or
the [13 family facades](python/family-facades.md), which define strict intake,
structured errors, finite result consumption, and the current review boundary.
Use the recipes below only when maintaining a caller that already depends on
the named compatibility or low-level API.

For several factored UDL rows on one slab geometry and reinforcement
revision in a source build, use the [supplied slab action set](python/slab-supplied-actions.md).

## Setup

The pin follows the [verified public version](../getting-started/release-status.md).
For a development checkout, use the [source-install route](../getting-started/installation-notes.md#run-the-current-repository-workbench).

```bash
pip install "structural-lib-is456==0.34.0"
# For DXF support:
pip install "structural-lib-is456[dxf]==0.34.0"
```

```python
import structural_lib as sl
from structural_lib.codes.is456.beam import detailing, flexure, shear
from structural_lib.services import bbs
```

---

## 1. Quick Beam Design (Single Case)

```python
import structural_lib as sl

b_mm = 300
D_mm = 500
d_mm = 450

result = sl.design_beam_is456(
    units="IS456",
    case_id="DL+LL",
    b_mm=b_mm,
    D_mm=D_mm,
    d_mm=d_mm,
    fck_nmm2=25,
    fy_nmm2=500,
    mu_knm=150,
    vu_kn=100,
)

print(f"Flexure: {'OK' if result.flexure.is_safe else 'FAIL'}")
print(f"  Ast required: {result.flexure.ast_required:.1f} mm²")
print(f"  xu/d: {result.flexure.xu / d_mm:.3f}")

print(f"Shear: {'OK' if result.shear.is_safe else 'FAIL'}")
print(f"  τv: {result.shear.tv:.3f} N/mm²")
print(f"  τc: {result.shear.tc:.3f} N/mm²")
print(f"  Stirrup spacing: {result.shear.spacing:.0f} mm")
```

---

## 2. Multi-Case Compliance Check

```python
import structural_lib as sl

cases = [
    {"case_id": "DL+LL", "mu_knm": 80, "vu_kn": 60},
    {"case_id": "1.5(DL+LL)", "mu_knm": 120, "vu_kn": 90},
    {"case_id": "EQ-X", "mu_knm": 160, "vu_kn": 120},
]

report = sl.check_beam_is456(
    units="IS456",
    cases=cases,
    b_mm=300,
    D_mm=500,
    d_mm=450,
    fck_nmm2=25,
    fy_nmm2=500,
)

print(f"Overall: {'PASS' if report.is_ok else 'FAIL'}")
print(f"Governing case: {report.governing_case_id}")
print(f"Max utilization: {report.governing_utilization:.2%}")

for result in report.cases:
    status = "OK" if result.is_ok else "FAIL"
    print(f"  {result.case_id}: {status}")
```

---

## 3. Flexure Design (Low-Level)

### Singly Reinforced
```python
from structural_lib.codes.is456.beam import flexure

result = flexure.design_singly_reinforced(
    b=230,
    d=450,
    d_total=500,
    mu_knm=100,
    fck=20,
    fy=415,
)

print(f"Mu,lim: {result.mu_lim:.2f} kN·m")
print(f"Ast required: {result.ast_required:.1f} mm²")
print(f"xu: {result.xu:.1f} mm")
print(f"Section type: {result.section_type}")
```

### Doubly Reinforced
```python
from structural_lib.codes.is456.beam import flexure

result = flexure.design_doubly_reinforced(
    b=300,
    d=450,
    d_dash=50,
    d_total=500,
    mu_knm=250,
    fck=25,
    fy=500,
)

print(f"Ast: {result.ast_required:.1f} mm²")
print(f"Asc: {result.asc_required:.1f} mm²")
```

### Flanged Beam (T-Beam)

Use `calculate_effective_flange_width` with the web width `bw_mm`,
zero-moment-point distance `span_mm`, flange thickness `df_mm` and each
physical overhang in mm. For `beam_type`, use `BeamType.FLANGED_T` or
`BeamType.FLANGED_L`, or the aliases `"T"` and `"L"`. The rectangular
option requires zero overhangs. All six arguments are required.

`calculate_mu_lim_flanged(bw, bf, d, Df, fck, fy)` takes the effective
width `bf` and the other section dimensions in mm, with strengths in N/mm².
It returns the limiting sagging moment in kN·m. Supply a positive flange
thickness and a width at least as large as the web.

`calculate_effective_depth_multilayer(D_mm, layers)` takes the overall depth
and a list of `(diameter_mm, count, centre_from_bottom_mm)` tuples. Each
layer has a positive diameter and integer bar count, and its centre must
lie within the section depth. The return is the distance from the top to the
area-weighted centroid in mm. Check bar fit and cover in the detailed workflow.

```python
from math import isclose
from structural_lib.codes.is456.beam import flexure

bf = flexure.calculate_effective_flange_width(
    bw_mm=300, span_mm=6000, df_mm=150,
    flange_overhang_left_mm=300, flange_overhang_right_mm=300,
    beam_type="T",
)
assert bf == 900
limiting_moment = flexure.calculate_mu_lim_flanged(300, bf, 500, 150, 25, 500)
assert isclose(limiting_moment, 637.2054, abs_tol=1e-9)

depth = flexure.calculate_effective_depth_multilayer(
    500, [(20, 4, 60), (20, 2, 110)]
)
assert isclose(depth, 423.3333333333333, abs_tol=1e-9)
```

Use `flexure.design_flanged_beam(bw, bf, d, Df, d_total, mu_knm, fck, fy, d_dash=50.0)`
for flange compression in sagging. Give the web width `bw`, effective flange
width `bf`, effective depth `d`, flange thickness `Df`, overall depth
`d_total`, and optional compression steel depth `d_dash` in mm. Supply a
nonnegative factored moment `mu_knm` in kN·m, `fck` from 15–80 N/mm² and
`fy` from 250–550 N/mm². The default `d_dash` is 50 mm.

Current source uses the web for reinforcement limits. The compression
block follows the neutral axis at the trial load and at the governing
strain limit. Version 0.34.0 used the full flange width for the limiting
moment in this example and gave 956.70 mm² for the tension steel.

Read `is_safe` and `errors` before using the returned `Ast_required` and
`Asc_required` in mm², neutral axis `xu` in mm, or `Mu_lim` in kN·m.
For hogging, use the [signed section check](python/signed-beam-section-check.md)
with the flange in tension and web in compression.

```python
from math import isclose
from structural_lib.codes.is456.beam import flexure

Df = 150
section = dict(
    bw=300,
    bf=1000,
    d=500,
    Df=Df,
    d_total=550,
    fck=25,
    fy=500,
)

result = flexure.design_flanged_beam(**section, mu_knm=200)
assert result.is_safe
assert isclose(result.Ast_required, 957.178773515, abs_tol=1e-7)
assert isclose(result.Mu_lim, 699.180857952, abs_tol=1e-7)
print(f"Ast: {result.Ast_required:.1f} mm²")
print(f"NA location: {'in flange' if result.xu <= Df else 'in web'}")

hogging = flexure.design_flanged_beam(**section, mu_knm=-200)
assert not hogging.is_safe
assert hogging.errors[0].code == "FLANGED_MOMENT_SCOPE_HOLD"
```

---

## 4. Shear Design

```python
from structural_lib.codes.is456.beam import shear

result = shear.design_shear(
    vu_kn=150,
    b=230,
    d=450,
    fck=20,
    fy=415,
    asv=100,  # total leg area (mm²)
    pt=1.0,   # % tension steel
)

print(f"τv: {result.tv:.3f} N/mm²")
print(f"τc: {result.tc:.3f} N/mm²")
print(f"τc,max: {result.tc_max:.2f} N/mm²")
print(f"Stirrup spacing: {result.spacing:.0f} mm")
print(f"Safe: {result.is_safe}")
```

---

## 5. Detailing (Ld, Lap, Bar Selection)

### Development Length
```python
from structural_lib.codes.is456.beam import detailing

ld = detailing.calculate_development_length(
    bar_dia=16,
    fck=25,
    fy=500,
    bar_type="deformed",
)
print(f"Ld: {ld:.0f} mm")
```

### Lap Length
```python
lap = detailing.calculate_lap_length(
    bar_dia=16,
    fck=25,
    fy=500,
    bar_type="deformed",
)
print(f"Lap: {lap:.0f} mm")
```

### Full Beam Detailing
```python
import structural_lib as sl

detail = sl.detail_beam_is456(
    units="IS456",
    beam_id="B1",
    story="GF",
    b_mm=300,
    D_mm=500,
    span_mm=4000,
    cover_mm=40,
    fck_nmm2=25,
    fy_nmm2=500,
    ast_start_mm2=942,
    ast_mid_mm2=628,
    ast_end_mm2=942,
)

print(f"Bottom bars: {[b.callout() for b in detail.bottom_bars]}")
print(f"Top bars: {[b.callout() for b in detail.top_bars]}")
print(f"Stirrups: {[s.callout() for s in detail.stirrups]}")
print(f"Ld: {detail.ld_tension:.0f} mm")
```

---

## 6. Serviceability Checks

For calculations using actual service loads and positioned reinforcement, see
the [instantaneous check](python/beam-instantaneous-service.md) and
[finite-age history](python/beam-finite-service-history.md).

### Deflection (Span/Depth)

`check_deflection_span_depth` takes the required `span_mm` and `d_mm`.
`support_condition` defaults to simply supported and can select cantilever
or continuous. The compatibility function records its fallback if an
unrecognized support is supplied. `base_allowable_ld` defaults to the code
ratio for the support. `mf_tension_steel`, `mf_compression_steel` and
`mf_flanged` default to 1.0 when omitted. Give the justified factors for the
member. The result reports allowable and actual ratios and the assumptions.

```python
import structural_lib as sl

result = sl.check_deflection_span_depth(
    span_mm=4000,
    d_mm=450,
    support_condition="simply_supported",
)

print(f"L/d: {result.computed['ld_ratio']:.2f}")
print(f"Allowable: {result.computed['allowable_ld']}")
print(f"Status: {'OK' if result.is_ok else 'FAIL'}")
```

### Crack Width

`check_crack_width` defaults `exposure_class` to moderate. Supply an optional
`limit_mm` or use the exposure default. Give `acr_mm`, `cmin_mm`, `h_mm`
and `x_mm` in mm with `epsilon_m`, the supplied dimensionless mean strain.
The compatibility estimate uses `fs_service_nmm2 / es_nmm2` when
`epsilon_m` is absent. `fs_service_nmm2` defaults to null and `es_nmm2` to
200,000 N/mm². The direct actual-bar check takes a declared strain.
The instantaneous member workflow computes strain from the recorded service
load and physical section.
Both compatibility checks return `is_ok=False` with a reason for invalid
numeric input.

```python
import structural_lib as sl

result = sl.check_crack_width(
    exposure_class="moderate",
    acr_mm=50,
    cmin_mm=25,
    h_mm=500,
    x_mm=200,
    epsilon_m=0.001,
)

print(f"Crack width: {result.computed['wcr_mm']:.3f} mm")
print(f"Limit: {result.computed['limit_mm']:.2f} mm")
print(f"Status: {'OK' if result.is_ok else 'FAIL'}")
```

Note: `acr_mm` is the distance from the point considered to the nearest bar surface (mm).

### Calculated Rectangular Deflection

Both retained Annex C functions require `b_mm`, `D_mm`, `d_mm`, `span_mm`,
`ast_mm2` and `fck_nmm2`. They default `support_condition` to simply
supported, `asc_mm2` to 0, `deflection_limit_ratio` to 250 and `es_nmm2`
to 200,000 N/mm². The bounded simply supported case represents a UDL.
The cantilever case represents an end point load.

- `check_deflection_level_b` takes the total unfactored `ma_service_knm`.
  `duration_months=60` is retained for compatibility. The calculation can
  give immediate movement. The long-term assessment stays `HOLD_UNSUPPORTED`
  because this request lacks separate sustained loads and shrinkage evidence.
- `check_deflection_level_c` takes the unfactored `ma_sustained_knm` and
  optional `ma_live_knm=0.0`. It also accepts `age_at_loading_days=28`,
  `relative_humidity_percent=50.0` and `shrinkage_strain=0.0003`. The bounded
  model estimates ultimate deflection from same-direction service actions.
  It holds continuous supports, missing compression bar depth and
  histories outside the prescribed creep and shrinkage basis.

```python
from math import isclose
from structural_lib.codes.is456.beam.serviceability import (
    check_deflection_level_b,
    check_deflection_level_c,
)

section = dict(
    b_mm=300, D_mm=500, d_mm=450, span_mm=6000, ast_mm2=1200, fck_nmm2=25,
)
immediate = check_deflection_level_b(**section, ma_service_knm=35.0)
assert immediate.computed["status"] == "HOLD_UNSUPPORTED"
assert isclose(immediate.delta_short_mm, 1.68, abs_tol=1e-9)

ultimate = check_deflection_level_c(
    **section, ma_sustained_knm=14.0, ma_live_knm=21.0, age_at_loading_days=7,
)
assert ultimate.is_ok
assert isclose(ultimate.delta_total_mm, 4.991220776835531, abs_tol=1e-9)
```

---

## 7. Bar Bending Schedule (BBS)

```python
from structural_lib.codes.is456.beam import detailing
from structural_lib.services import bbs

# Create detailing for multiple beams
details = [
    detailing.create_beam_detailing(
        beam_id="B1", story="GF", b=300, D=500, span=4000, cover=40,
        fck=25, fy=500, ast_start=942, ast_mid=628, ast_end=942,
        stirrup_dia=8, stirrup_spacing_start=150, stirrup_spacing_mid=200,
        stirrup_spacing_end=150,
    ),
    detailing.create_beam_detailing(
        beam_id="B2", story="GF", b=300, D=450, span=3000, cover=40,
        fck=25, fy=500, ast_start=628, ast_mid=400, ast_end=628,
        stirrup_dia=8, stirrup_spacing_start=175, stirrup_spacing_mid=225,
        stirrup_spacing_end=175,
    ),
]

# Generate BBS
doc = bbs.generate_bbs_document(details, project_name="Building A")

# Print summary
print(f"Total bars: {doc.summary.total_bars}")
print(f"Total weight: {doc.summary.total_weight_kg:.2f} kg")

# Export to CSV
bbs.export_bbs_to_csv(doc.items, "bbs_schedule.csv")

# Or JSON
bbs.export_bbs_to_json(doc, "bbs_schedule.json")
```

---

## 8. DXF Export

```python
from structural_lib.codes.is456.beam import detailing

# Check if ezdxf is available
try:
    from structural_lib.services import dxf_export
    EZDXF_AVAILABLE = dxf_export.EZDXF_AVAILABLE
except ImportError:
    EZDXF_AVAILABLE = False

if EZDXF_AVAILABLE:
    detail = detailing.create_beam_detailing(
        beam_id="B1", story="GF", b=300, D=500, span=4000, cover=40,
        fck=25, fy=500, ast_start=942, ast_mid=628, ast_end=942,
        stirrup_dia=8, stirrup_spacing_start=150, stirrup_spacing_mid=200,
        stirrup_spacing_end=150,
    )

    # Single beam
    dxf_export.generate_beam_dxf(detail, "beam_detail.dxf")

    # Multiple beams in grid layout
    details = [detail, detail]  # Your list of details
    dxf_export.generate_multi_beam_dxf(details, "all_beams.dxf", columns=2)
else:
    print("Install ezdxf: pip install ezdxf")
```

---

## 9. Load from CSV/JSON

```python
from structural_lib.services import excel_integration

# Load beams from CSV
beams = excel_integration.load_beam_data_from_csv("beams.csv")

for beam in beams:
    print(f"{beam.story}/{beam.beam_id}: {beam.b}x{beam.D}, Mu={beam.Mu}")

# Load from JSON
beams = excel_integration.load_beam_data_from_json("beams.json")
```

---

## 10. Job Runner (Batch Processing)

```python
from structural_lib.services import job_runner

# Run job from JSON specification
job_runner.run_job(
    job_path="job_spec.json",
    out_dir="./output",
)

# Output directory will contain:
# - summary.json (design results)
# - summary.csv (tabular format)
```

---

## Tips

### Unit Conventions
- **Inputs:** mm, N/mm², kN, kN·m
- **Internal:** mm, N, N·mm
- **Outputs:** mm, N/mm², kN, kN·m

### Error Handling
```python
try:
    result = sl.design_beam_is456(...)
except ValueError as e:
    print(f"Invalid input: {e}")
```

### Check Library Version
```python
import structural_lib as sl
print(sl.get_library_version())
```

---

## Related

- [CLI Reference](cli-reference.md) — Command-line interface
- [API Reference](../reference/api.md) — Full API documentation
- [Verification Examples](../verification/examples.md) — Benchmark calculations
