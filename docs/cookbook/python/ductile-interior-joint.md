---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: guide
tags: [column, beam, joint, is13920, detailing]
---

# Check ductile joints and a frame cut

## Python functions

Import `joint` and `frame` from `structural_lib.design.is13920`. Use the
source package version shown in the
[request field reference](../../reference/ductile-workflow-contracts.md).
It gives each field, permitted value and default for the three profiles,
including the nested action rows.

| Function | Arguments and result |
| --- | --- |
| `joint.load_joint(value)` | `value` accepts a typed joint request, mapping, JSON string or UTF-8 bytes. An exterior mapping or JSON request declares `schema_version="ductile-exterior-joint/v1"`. The default mapping schema is interior. Returns the matching typed request. |
| `joint.check_joint(request)` | Supply a typed interior or exterior request. Returns `DuctileJointResultV1` with the calculation, issues, input hash and envelope. |
| `joint.render_joint_html(result, *, current=None)` | Supply a joint result. Returns an HTML report. Supply the optional typed `current` request to admit a matching checked drawing in the interior report. The exterior report presents its local checks and diagnostics. |
| `joint.render_joint_svg(result, *, current=None)` and `joint.render_joint_bbs_csv(result, *, current=None)` | Supply a joint result and its matching typed `current` request for export. The default is `None`. Return checked SVG or CSV on a current PASS and `None` otherwise. |
| `frame.load_frame(value)` | `value` accepts a typed frame request, mapping, JSON string or UTF-8 bytes. Returns `DuctileFrameRequestV1`. |
| `frame.check_frame(request)` | Supply a typed frame request. Returns `DuctileFrameResultV1` with joint and member evidence, issues and source identity. |
| `frame.render_frame_html(result)` | Supply a frame result. Returns its captured review report, including diagnostics for failed or held checks. |
| `frame.render_frame_svg(result, *, current=None)` and `frame.render_frame_bbs_csv(result, *, current=None)` | Supply a frame result and its matching typed `current` request for export. The default is `None`. Return checked SVG or CSV on a current PASS and `None` otherwise. |

The loaders reject malformed JSON, duplicate keys, non-finite quantities and
invalid inputs with `InputContractError`. Read `error.issues` for field paths.
A returned `FAIL` reports an evaluated inadequacy. A returned `HOLD`
identifies a missing or unsupported basis. Use `result.to_dict()` for a
detached JSON-compatible snapshot. The envelope records intake, calculation,
engineering and freshness status.

## Check a ductile interior joint

Use `structural_lib.design.is13920.joint` for a regular non-roof joint with
centred rectangular beams on four faces, a square column and straight through
beam bars. Supply the factored rows for X+, X−, Y+ and Y−, the column
inflection positions for the joint equilibrium, and the physical cage
dimensions. Coordinates and bar diameters are in mm. Actions are in kN or
kN·m, with column compression and downward beam reactions positive.

The check uses IS 13920:2016 with Amendments 1 and 2. The supplied actions
and stated applicability form the basis for this local check.
[BIS standard and amendments](https://standards.bis.gov.in/website/standard-details?encryptedId=eyJpdiI6Ik9yaTN1NC9ERTFvYVN5b1UwTG1ZUVE9PSIsInZhbHVlIjoiRHdrTlIzRloyOXg1WXFqMUN6ZTVBdz09IiwibWFjIjoiNmM5NTg5NzU4ZTIwOTNlMDkwMjcyZDg1MzM1MjEzMmNlNGYwMjc2MGVjMWFjYjM2ODdjYWRhOGQyNzE2MDU1NiIsInRhZyI6IiJ9)

```python
import json
from pathlib import Path

from structural_lib.design.is13920 import joint

fixture_path = Path("docs/verification/library-030-duct01-interior-joint.json")
specimen = json.loads(fixture_path.read_text(encoding="utf-8"))["request"]
request = joint.load_joint({
    **specimen,
    "applicability_reference": "Declared IS 13920 regular interior specimen.",
})
result = joint.check_joint(request)
assert result.status == "PASS"
assert result.calculation["anchorage"]["adjacent_member_development_required_mm"] == 1132.8125
report_html = joint.render_joint_html(result, current=request)
drawing_svg = joint.render_joint_svg(result, current=request)
bbs_csv = joint.render_joint_bbs_csv(result, current=request)
assert drawing_svg and bbs_csv and result.input_hash in report_html
```

Set `applicability_reference` to the project decision for a supplied cage.
The calculation reports beam and column capacity shear, strong-column
weak-beam, joint shear, confinement, anchorage and cage fit. The HTML
report remains available for FAIL and HOLD. The SVG and BBS require PASS
and an explicit current request matching the result. The BBS covers
the joint hoop and the two cross-tie marks. The drawing also shows
the local beam continuations used in the anchorage check.

In source after 0.33.0 supply an independent `lower_axial_compression_kn`
at the joint face in every action row. Include `orthogonal_downward_reaction_kn`
and `direct_nodal_downward_load_kn` for the same combination. Use zero explicitly
when confirmed. The difference between the lower and upper cuts must match
the signed in-plane reactions, perpendicular reactions and direct load
within 0.0000001 kN. Missing or inconsistent evidence blocks strength.
Retain member self-weight in the solved cuts when it was distributed.
Re-export older requests with this evidence. Supply the inflection positions,
cage revision, compaction head and assembly evidence to clear the
corresponding HOLD checks.

Run this block after the interior example to compare stale evidence and
inadequate development length.

```python
stale = joint.load_joint({
    **request.model_dump(mode="json"),
    "cage_action_revision": "earlier-cage-revision",
})
held = joint.check_joint(stale)
assert held.status == "HOLD"
assert held.envelope.freshness_status.value == "STALE"
assert joint.render_joint_svg(held, current=stale) is None

short = joint.load_joint({
    **request.model_dump(mode="json"),
    "beam_uninterrupted_development_mm": 800.0,
})
failed = joint.check_joint(short)
assert failed.status == "FAIL"
assert not failed.calculation["anchorage"]["pass"]
assert joint.render_joint_bbs_csv(failed, current=short) is None
```

[JSON request and output example](../../../Python/examples/ductile_interior_joint.py) ·
[Independent reference](../../verification/library-030-duct01-interior-joint.json)

## Check the regular exterior joint

The exterior request describes a square column, a terminating X-minus beam
and two opposed through beams in Y. Use `ductile-exterior-joint/v1` as
`schema_version` and supply the declared applicability with the fixture
request. Provide the separate top and bottom X bends and straight tails,
the through-bar development in Y, and the overlapping hoops and exterior
cross-tie. The cross-tie has an inside 90° hook and an exterior 135° hook.

The four-direction result includes the governing vertical reaction and
capacity shear checks, joint shear, strong-column weak-beam,
termination development, full confinement and the fitted cage.
The SVG shows the actual return directions, bar positions and link
stations. The local BBS schedules the two closed hoops and cross-tie.
The X termination rows show the measured portion beyond the joint face
and carry blank order lengths and weights. The final cage fit and
compaction opening use the supplied tolerances. Site insertion
sequencing and temporary supports require separate project evidence.

The same Python example and export guard apply to the versioned exterior
request. [Independent exterior reference](../../verification/library-030-duct02-exterior-joint.json)

```python
import json
from pathlib import Path

from structural_lib.design.is13920 import joint

source = Path("docs/verification/library-030-duct02-exterior-joint.json")
expected = json.loads(source.read_text(encoding="utf-8"))
payload = {
    **expected["request"],
    "schema_version": "ductile-exterior-joint/v1",
    "applicability_reference": "Declared IS 13920 regular exterior specimen.",
}
exterior = joint.load_joint(payload)
result = joint.check_joint(exterior)
assert result.status == "PASS"
assert all(bar["pass"] for bar in result.calculation["anchorage"]["terminated_X"].values())
assert joint.render_joint_bbs_csv(result, current=exterior)

for control, status in (("short_bottom_hook", "FAIL"), ("missing_terminated_paths", "HOLD")):
    changed = joint.load_joint({**payload, **expected["controls"][control]["changes"]})
    checked = joint.check_joint(changed)
    assert checked.status == status
    assert joint.render_joint_bbs_csv(checked, current=changed) is None
```

Exterior action rows supply `beam_axial_kn=0` as a numeric value. The sign of
`sway` must match the direction key. The X-minus beam has one reaction per X
row. Each Y row supplies both opposed reactions.

## Check a common two-joint frame cut

Use `structural_lib.design.is13920.frame` to check PROJECT03 from one
signed action revision. The frame has one shared beam, an interior
joint at its west face, an exterior joint at its east face and four
admitted column legs. This is the named PROJECT03 profile. Its centre link
grids use the keys `BX12-O` and `BX12-M` in `detailing.center_fill_mm`. For
other supported joint geometries, use the individual
[interior joint](#check-a-ductile-interior-joint) or
[exterior joint](#check-the-regular-exterior-joint) checks with their own
supplied inputs.

Supply the global end forces and couples for every beam interval and leg.
The five cut boundary beams contribute actions. Their own design and
schedules remain outside this review.

```python
from pathlib import Path

from structural_lib.design.is13920 import frame

source = Path("docs/verification/library-030-project03-frame-actions.json")
request = frame.load_frame(source.read_bytes())
result = frame.check_frame(request)
assert result.status == "PASS"
assert result.calculation["artifact_reconciliation"]["unique_cut_piece_count"] == 817
report_html = frame.render_frame_html(result)
drawing_svg = frame.render_frame_svg(result, current=request)
bbs_csv = frame.render_frame_bbs_csv(result, current=request)
assert drawing_svg and bbs_csv and result.input_hash in report_html
```

The calculation resolves the complete joint axial transfer before
passing each directional row to the local joint checks. The drawing
and bar bending schedule require PASS and an explicit current request.
The common beam's longitudinal bars appear once even though their
paths cross both joint views. The schedule records the local checked
cuts for design review. Site installation, temporary supports and
the boundary anchorage cage require separate evidence.

Use global X, Y, Z in that order for each vector, with Z positive upwards.
Point coordinates are in metres, forces in kN and free couples in kN·m.
The frame route checks sign, location and equilibrium before the joint and
member checks. Source combinations and both cages must share the current
action revision. Include signed end forces and couples on the cut boundaries.

An equilibrated set of supplied frame actions can exceed the local joint
model's admitted range. The frame records a HOLD for that joint, including
local issue paths in `calculation.joint_intake_issues`. An evaluated failure
at the other joint still makes the frame FAIL.

```python
missing = request.model_dump(mode="json")
direction = missing["required_combinations"]["Y-"]
missing["actions"].pop(direction[0])
held_request = frame.load_frame(missing)
held = frame.check_frame(held_request)
assert held.status == "HOLD"
assert frame.render_frame_svg(held, current=held_request) is None

short = request.model_dump(mode="json")
short["joint_geometry"]["J1"]["beam_uninterrupted_development_mm"] = 800.0
failed_request = frame.load_frame(short)
failed = frame.check_frame(failed_request)
assert failed.status == "FAIL"
assert frame.render_frame_bbs_csv(failed, current=failed_request) is None
```

[Command-line example](../../../Python/examples/ductile_frame_cut.py) ·
[Independent frame reference](../../verification/library-030-project03-ductile-frame.json)

The command-line examples accept `--request` as a file path. Use
`--output-dir` to save the result, report and eligible checked exports.
It is optional for the joint example and required for the frame example.
A refused request returns exit code 2 and writes its structured problem
to `result.json` when an output directory was selected. It clears the
previous report, drawing and schedule from that directory. Valid requests,
including returned FAIL and HOLD, use exit code 0. Read the engineering
status in `result.json` to determine availability of checked exports.

## Check beam requirements and a single SCWB direction

`structural_lib.services.api.check_beam_ductility` takes `b_mm` (width),
`D_mm` (overall depth), `d_mm` (effective depth), `fck_nmm2` and
`fy_nmm2` (strengths), and `min_long_bar_dia` (smallest longitudinal bar
diameter in mm). The first five default to `None` so callers can use the
deprecated keyword-only aliases `b`, `D`, `d`, `fck` and `fy`, which
also default to `None`. Supply all five quantities through the current names.
Supply a positive `min_long_bar_dia`. Its signature default of `0.0`
yields a validation error in the result. Effective depth must satisfy
`0 < d < D`. At `/api/v1/design/beam/ductility-check`, send finite JSON
numbers under `b`, `D`, `d`, `fck`, `fy` and `min_long_bar_dia`.

The lower-level `codes.is13920.beam` operations are `check_geometry(b, D)`,
`get_min_tension_steel_percentage(fck, fy)`,
`get_max_tension_steel_percentage()` and
`calculate_confinement_spacing(d, min_long_bar_dia)`. The geometry check
returns a validity flag, message and errors. The percentage functions return
percentage points and the spacing function returns mm. These checks give
required limits for the beam. The result records that compliance of supplied
reinforcement is unevaluated.

```python
from math import isclose

from structural_lib.services.api import check_beam_ductility

beam = check_beam_ductility(
    b_mm=250.0, D_mm=500.0, d_mm=450.0, fck_nmm2=25.0, fy_nmm2=500.0,
    min_long_bar_dia=12.0,
)
assert beam.is_geometry_valid
assert isclose(beam.min_pt, 0.24)
assert beam.max_pt == 2.5
assert beam.confinement_spacing == 72.0
assert beam.compliance_status == "NOT_EVALUATED_NO_PROVIDED_REINFORCEMENT"
```

`structural_lib.codes.is13920.joint.check_scwb` requires every keyword
shown below. Give the top and bottom column capacities and the beam
capacities in kN·m. For an exterior case, give `None` on the missing beam
side and select the matching exterior topology. The axial loads are in kN
and identify the factored basis used to calculate the supplied column
capacities. The column capacity direction must oppose the shaking direction.
For a terminating roof, set both upper-column values to `None` and pass a
`basis=SCWBBasis(building_storeys=2, moment_frame=True, section_7_applies=True,
factored_cases_complete=True)` only after confirming those declarations.
Under IS 13920:2016 Cl. 7.2.1.3 the roof waiver requires more than four
storeys. Flat slabs are outside this check. Missing evidence, exclusion or
waiver cannot produce a passing result. Use `basis.applicability(...)` to
distinguish those decisions. The output is the
result for this principal plane and shaking direction. Repeat it for each
applicable plane and direction or use the applicable composed check above.

```python
from math import isclose

from structural_lib.codes.is13920.joint import (
    ColumnCapacityBasis, JointTopology, PrincipalPlane, ShakingDirection, check_scwb,
)

case = check_scwb(
    column_top_capacity_knm=190.0,
    column_bottom_capacity_knm=230.0,
    beam_left_capacity_knm=140.0,
    beam_right_capacity_knm=150.0,
    topology=JointTopology.INTERIOR,
    principal_plane=PrincipalPlane.X,
    shaking_direction=ShakingDirection.POSITIVE,
    column_capacity_direction=ShakingDirection.NEGATIVE,
    column_top_factored_axial_load_kn=600.0,
    column_bottom_factored_axial_load_kn=800.0,
    column_capacity_basis=ColumnCapacityBasis.FACTORED_AXIAL_LOAD,
    is_roof_joint=False,
    is_flat_slab_system=False,
)
assert case.is_satisfied
assert isclose(case.required_column_capacity_knm, 1.4 * (140.0 + 150.0))
```
