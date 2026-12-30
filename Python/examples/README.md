# Python Examples

Use a source tag that matches the installed package version. These commands
pair the verified 0.35.0 wheel with the released example files. Run the examples
from the repository root so the interpreter resolves the installed package.

```bash
git clone --branch v0.35.0 --single-branch https://github.com/Pravin-surawase/structural_engineering_lib.git
cd structural_engineering_lib
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python3 -m pip install "structural-lib-is456==0.35.0"
python3 -m structural_lib install-preflight
```

For a historical replay that names an earlier release, use its matching
tag and wheel together. The [current release guide](../../docs/getting-started/release-status.md)
records the verified public installation.

## Bounded slab and footing reference cases

`slab_one_way_reference.py` and `isolated_footing_reference.py` are copied
scripts for the current branch. They call the installed public package and emit
one JSON object containing `case`, the flat request, and the full result.

```bash
python3 -I Python/examples/slab_one_way_reference.py --case baseline
python3 -I Python/examples/slab_one_way_reference.py --case capacity-fail
python3 -I Python/examples/slab_one_way_reference.py --case review-limit-fail
python3 -I Python/examples/isolated_footing_reference.py --case baseline
python3 -I Python/examples/isolated_footing_reference.py --case transfer-fail
python3 -I Python/examples/isolated_footing_reference.py --case assumption-hold
```

The simply supported INDIA-1D slab has a span-to-depth ratio of 24.
The baseline meets its reviewed limit of 24. The lower limit of 20 is
exceeded in `review-limit-fail`. The `capacity-fail` case retains its
flexural failure. The strip still needs a qualified engineering review.

The square concentric INDIA-1C footing baseline remains on **HOLD** in
0.35.0 because it omits the dowel path. The `transfer-fail` case with
four 10 mm dowels reports **FAIL** for load transfer and retains the
missing-path reason. The `assumption-hold` case also needs verification
of the soil-pressure basis. Read the result fields and provenance even
when the script exits successfully.

To replay a retained candidate, use its matching source snapshot and set
`CANDIDATE_WHEEL` to the path of its retained wheel. Use a clean virtual environment.

```bash
python3 -m pip install "$CANDIDATE_WHEEL"
python3 -m structural_lib install-preflight
python3 -I Python/examples/slab_one_way_reference.py --case baseline
python3 -I Python/examples/isolated_footing_reference.py --case baseline
```

The [0.28 candidate plan](../../docs/planning/library-usability-improvement.md#structlib-0280-candidate-preparation),
[INDIA-1D slab boundary evidence](../../docs/verification/india-1d-slab-boundary-evidence.md),
and [INDIA-1C footing evidence](../../docs/verification/india-1c-isolated-footing-workflow-evidence.md)
define the bounded inputs, outcomes, exclusions, and qualified-review boundary.
Direct deflection, cracking, automatic slab-shear design, settlement,
soil-structure interaction, eccentric/moment-transfer footing cases, and
engineering approval remain outside these examples.

### ST1 · Signed strap footing regions

The [9 m reference](strap_signed_regions.py) reads the [synthetic input](../../docs/verification/strap-signed-input.json).
It runs the maintained strap workflow and checks the same two signs on a
separately positioned pure-bending section. From the checkout root run
`./scripts/python_runtime.sh Python/examples/strap_signed_regions.py`.

The larger top demand is 198.16 kN·m. The same gravity case also demands
175.99 kN·m at the bottom. Two Ø16 bars fail there. Of the four counts tested,
only five bars pass the declared-depth strap check. The [signed comparison and method limits](../../docs/verification/footing-system-reference-replay.md#st1--both-tension-faces)
explain why the positioned comparison clears four bars. It cannot replace
the complete strap decision. No bar count is selected for construction.

The [ST2 placement check](../../docs/verification/footing-system-reference-replay.md#st2--strap-row-placement)
adds a third result, `strap_with_rows`. Its face depths are 530 and 532 mm.
Four Ø16 bars still fall short at 172.44 kN·m. In the strength result
`flexure.controlling_face` identifies the bottom row and
`flexure.governing_tension_face` identifies the top peak. Recheck saved
inputs with the current source. The full-section calculation
uses the same coordinates and credits additional rows.

## Typed workflows from the current source

`physical_torsion_member.py --with-serviceability` completes the selected
31-check D3 transient-torsion service case and writes bound JSON/BBS/HTML.
Without the flag it retains the D2 serviceability-HOLD control.
See the [physical torsion guide](../../docs/cookbook/python/physical-torsion-member.md#complete-the-selected-d3-service-case)
for the explicit load history, research stiffness model and supported boundary.

`complete_member_workflow.py` includes the frozen LIB-MEMBER-WORKFLOW-001 acceptance
case: a 300 × 500 mm ordinary beam with separate ULS/SLS loads, actual bars,
19 required leaf checks, physical BBS, quantities and an HTML calculation report.
Its [source and independent evidence](../../docs/planning/library-usability-improvement.md#lib-member-workflow-001-frozen-acceptance-case)
defines the complete supported profile and manual case-admission conditions.
It requires the current source build; it is not present in the older public wheel.

```bash
python3 -m pip install -e ./Python
python3 Python/examples/complete_member_workflow.py --output-dir /tmp/complete-beam
```

Use `--case multilayer` for LIB-MEMBER-WORKFLOW-002: two layers on each face,
27 required checks, 43 physical bars and per-bar ULS strains/stresses in the
report. The [multilayer acceptance record](../../docs/planning/multilayer-member-workflow.md)
defines the inputs, independent reference and limits. Both cases retain SLS
cracked-section evidence and span/depth screening, without a calculated
long-term deflection claim.

```bash
python3 Python/examples/complete_member_workflow.py --case multilayer --output-dir /tmp/multilayer-beam
```

Open `report.html`; `calculation.json` retains every input/result/source identity
and `bbs.csv` carries the same issue state for each physical bar. The fixed case
passes, each missing required check remains visible/draft, and actual overload
or insufficient anchorage cannot export an accepted package. Preparation and
engineering review are manual; the run copies no intermediate values by hand.
This is one qualified worked case with span/depth screening and supplied,
independently verified SLS section evidence. It is not a general beam-design
profile, calculated long-term deflection, fabrication drawing or human approval.

For a source-bound digital drawing, install the optional DXF dependency and add
`--dxf` to either case:

```bash
python3 -m pip install -e './Python[dxf]'
python3 Python/examples/complete_member_workflow.py --case multilayer --output-dir /tmp/multilayer-beam --dxf
```

`physical-beam.dxf` contains every resolved 3D centreline path, an elevation,
a longitudinal-bar section and a labelled link-path projection. It preserves
actual layers, bar IDs, BBS lengths/masses, package binding and draft/issue state.
Coordinates are mm; the two enlarged views explicitly state their scale. This
is a digital review artifact; native CAD/fabrication acceptance remains separate.
The older generic `draw_beam_elevation` now includes the link diameter in bar
offsets and rejects unresolved multilayer arrangements. Use
`structural_lib.services.dxf_export.generate_physical_beam_dxf` with current
WP06 paths and their bound WP07 package for physical multilayer geometry.

`canonical_workflows.py` uses public request groups, a beam-to-BBS workflow,
column and slab checks, structured errors and a JSON round-trip. Run it from the
matching 0.31.0 checkout with the published wheel installed.

```bash
python3 -I Python/examples/canonical_workflows.py
```

`physical_member_workflow.py` connects the physical-beam operations: actual bars,
an explicit project/profile, check results, member aggregation, resolved paths,
BBS, quantities, declared costs, and calculation-package data. It demonstrates
missing and stale evidence too. Its teaching profile covers geometry, positive
flexure, and ordinary-frame seismic applicability; it is not a complete
building-design profile. It uses current-source typed output and leaf helpers:

```bash
python3 Python/examples/physical_member_workflow.py
```

`candidate_ranking_workflow.py` reuses that physical fixture to calculate three
actual arrangements, including their 40 links, BBS and quantities. It excludes
a failed smaller-bar arrangement, ranks the passing ones, and shows budget and
stale-evidence outcomes. Keep both example files together:

```bash
python3 Python/examples/candidate_ranking_workflow.py
```

`beam_checks_workflow.py` gives explicit calls for topology, beam-line analysis,
action normalization, physical capacity, deflection, crack width, anchorage,
laps, and reinforcement fit. It also shows missing-evidence and seismic
applicability outcomes. Service components and strain are declared teaching
inputs; the elastic analysis does not establish them:

```bash
python3 Python/examples/beam_checks_workflow.py
```

`analysis_snapshot_replay.py` validates and round-trips an existing portable
snapshot without ETABS. With no argument it reads the clone's synthetic WP10
fixture; supply your snapshot path to validate your own captured evidence:

```bash
python3 Python/examples/analysis_snapshot_replay.py
python3 Python/examples/analysis_snapshot_replay.py /path/to/snapshot.json
```

## Synthetic G+1 reference building

[SYNTHETIC-G1 revision 1](g1_reference/reference.json) fixes the expected
inventory before any calculation. Run the [inventory](g1_reference/inventory.py)
from the repository root with the Python standard library.

```bash
./scripts/python_runtime.sh -I Python/examples/g1_reference/inventory.py > g1-inventory.json
```

The December 14 proposal supplied connectivity only. Trial dimensions,
sections and grades under `trial` are synthetic software inputs. The grid has
two 5 m bays in X, two 4 m bays in Y and two 3.2 m storeys above B0. L1 is
the first suspended floor and RF is the roof. Grid lengths run centre to
centre. The two beam face stations are measured from the i support centre.
Gross bay boundaries are listed in low Y, low X, high Y, high X order.

The script reconstructs the expected adjacency from the axes and compares it
with every proposed ID, connection and incident set. It expands the required
checks for 24 spans, 18 column segments, 8 gross bays, 18 intersections and 9
base positions. For example, look up `members["L1-X-2-AB"]` and its
`L1-X-2-AB/anchorage` check. Resolve the check name under
`requirements.spans.checks` and input IDs under `missing_inputs`.

**HOLD** applies to the whole reference. All 405 member checks and 8 additional
scope checks start unresolved. These are review obligations, including
applicability decisions. They measure neither implemented coverage nor safety.
The ground slab is provisionally excluded as on grade. Stairs, openings,
other members and actual foundation units remain open. Confirm them from the
source before assigning individual IDs. A change to the reference, its scope
or its assumptions requires a new revision. Keep real project evidence separate.

### First connected case and method limits

Follow `first_trace` from bay L1-P-A1 along L1-X-2-AB and L1-X-2-BC to L1-B2,
then through both B2 column segments to F-B2. The joint has four beam ends
and two column ends. RF-B2 has no upper column. The selected path alone
cannot supply the actions at either joint. Preserve the signed, simultaneous
[frame and reaction rows](../structural_lib/core/analysis_contracts.py)
for each source selection and step, with their units, side and orientation.

| Before using a calculation | Evidence still needed |
|---|---|
| [Gravity V1](../../docs/specs/building-gravity-v1.md) | Its one-storey, one-panel load path cannot represent this frame. Obtain an independently reviewed analysis and reconcile load ownership and global stability. |
| [Slab](../structural_lib/services/slab_action_set.py) and [stair](../structural_lib/services/staircase_api.py) | Establish net panels and support directions. Verify openings, flights and landings before using rectangular panels or straight flights. |
| [Continuous beam](../structural_lib/services/beam_continuous.py) | The rectangular station check holds nonzero torsion. Resolve axial and transverse components, effective flange behaviour, service and actual anchorage separately. |
| [Positioned column](../structural_lib/services/column_positioned_member.py) | A short braced station needs verified effective lengths and concurrent biaxial actions. Check sway, slenderness and the rest of the stack. |
| [Ductile joint](../structural_lib/services/ductile_joint.py) | Establish applicability of the regular interior or specific exterior configuration. Roof terminations, corners and slab participation require explicit review. |
| [Isolated footing](../structural_lib/services/footing_api.py) | Establish actual support grouping, moments, eccentricity, contact and soil basis before selecting a method. Nine reactions cannot establish nine concentric footings. |

### D03 independent engineering references

Use the [synthetic assumptions and proposed bars](../../docs/verification/g1-d03/basis.json),
[external actions](../../docs/verification/g1-d03/actions.json) and
[frozen targets](../../docs/verification/g1-d03/targets.json) together. The
original inventory stays on HOLD. This is a numerical benchmark for selected
checks. No independent engineer has reviewed the building.

The frame has 27 nodes, 42 elastic members, fixed bases and rigid centreline
joints. All eight gross bays use a deliberately simple load path. Independent
one-metre strips span 4 m in Y between the X beams. The transverse beams
carry their own assigned line weight. This assumption makes the slab
transfer hand-checkable and excludes plate action and slab flanges. Both
levels together contribute 1,120 kN of area load, 324 kN of beam weight
and 324 kN of column weight. Base reactions sum to 1,768 kN under S0.
Separate S and U probes apply gravity alone or gravity with a reversible
roof force. These six probes do not cover a code load catalogue.

Each action is identified by analysis revision, selector, object and end
at static step 1. Forces and moments act **on the element** at i then j in
global XYZ. To obtain the joint free body, reverse the element actions.
At L1-B2 include the 18 kN gravity load times its case factor. For the
selected X beams, axes 1, 2 and 3 point along X, Z and negative Y. At a
cut take the resultant of loads on the left segment about the cut. Positive
P is compression and positive sagging is −M3. Column end actions use
compression positive, centroidal global moments and the opposite sign
at j for the same cut convention. Never take independent component maxima.

| Selected obligation | Expected evidence and boundary |
|---|---|
| L1-P-A1 | U0 strip demand is 24 kN·m/m. Bottom steel P1, P2 and P3 give 26.050, 13.217 and 30.679 kN·m/m respectively. P2 fails flexure. No service verdict. |
| L1-X-2-AB and BC | U0 gives −117.497 kN·m at the middle centreline and −88.028 kN·m at either physical face. Both spans also carry 17.370 kN tension. A pure bending capacity cannot qualify the member. |
| B2 stack | Check both ends of each segment under concurrent P, Mx and My. U+ and U− tie at the upper segment roof end. The short-section diagnostic assumes 3,200 mm for the minimum eccentricity probe. Bracing and effective lengths are unresolved. |
| F-B2 | S0 vertical reaction is 382.085 kN. Reverse the reaction on transfer to the pad, translate all moments to its underside and include pad weight exactly once. |
| PAD-B2 | One synthetic 2.4 m square pad directly below B2 only. S+ and S− exchange high and low corners, spanning 70.006 to 87.662 kPa. The concentric method is outside scope there. U0 alone supplies uniform net strength demands. No soil approval. |
| L1-B2 | All six ends must balance. J1 gives eight beam bar intersections with C1 vertical bars. J2 removes these intersections while changing beam steel and capacity. Clearance here covers only straight beam bars against column bars. Joint shear, hierarchy, confinement, anchorage and fabrication remain on HOLD. |

#### Precision and provenance

- [Udoeyo, Structural Analysis, chapter 11](https://temple.manifoldapp.org/read/structural-analysis/section/6d344a90-d3fe-4c7d-849a-80a3ce739be9) gives the slope-deflection basis. A separate equal-span beam with simple outer supports gives −164.0625 kN·m at the middle support under 52.5 kN/m. Its boundary conditions differ from this frame.
- [IIT Kharagpur Lesson 6, §3.6.4.10](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m3l6.pdf) is a separate M20/Fe415 worked control. With its coefficients, 895.841394 mm² agrees with 895.84 mm² in print. The limiting moment 139.725 kN·m is exactly half a printed unit from 139.72. Use decimal half-unit intervals only for these printed values.
- [Lesson 4](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m3l4.pdf), [Lesson 26](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m10l26.pdf) and [Lesson 28](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m11l28.pdf) cover flexure, biaxial columns and footing pressure. Follow the [IS 456 source and material record](../../docs/verification/library-027-comparator-reference.md#calculation-basis). Strip flexure uses the 0.36/0.42 block and 0.87 fy. Both beam models use net bar forces and the representative steel curve. Changing only the concrete block changes B1 pure bending resistance from 188.160 to 188.241 kN·m. Compare like methods separately.
- The [independent replay](../../docs/verification/check_g1_d03_reference.py) uses equilibrium, the existing section integration and fixed-load column references. The column check uses IS 456 clauses 25.4 and 39.6. U0 footing flexure and shear demands use column faces, one effective depth and a half-depth punching perimeter respectively. Use the recorded component tolerances of 1e−7 absolute plus 1e−9 relative in the stated units. The floor covers floating-point cancellation and the 12-decimal action snapshot. It cannot excuse model differences, a changed sign or an incomplete case.

#### Reproduce the evidence

Run from the repository root. The ordinary checks need no external solver
and cannot rewrite the frozen files.

```bash
./scripts/python_runtime.sh docs/verification/check_g1_d03_reference.py
./scripts/python_runtime.sh -m pytest Python/tests/g1_d03 -q
```

The optional [frame replay](../../docs/verification/g1-d03/solvers.py) uses
[OpenSees](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/elasticBeamColumn.html)
3.8.0 and [PyNiteFEA](https://pynite.readthedocs.io/en/stable/FEModel3D.html)
3.3.0. OpenSees reads the grid. PyNite builds the members independently,
changes the axis order and uses separately tabulated line loads. Compare
every end component and base reaction for each selector.

The optional [column replay](../tests/g1_d03/sections.py) uses SciPy
quadrature. The separate [section comparison](../../docs/verification/g1-d03/rcdesign_probe.py)
uses [rcdesign 0.4.13](https://pypi.org/project/rcdesign/0.4.13/).
The matching integrated beam cases agreed. **Exclude the external column
result.** Both 0.4.13 and [0.4.18](https://pypi.org/project/rcdesign/0.4.18/)
returned +434.783 MPa for both signs of 0.005 strain in the Fe500 material
probe. At the U+ lower-column x-axis reference plane, the signed solution
requires 458.502 kN. The external result of 1,278.048 kN differs by twice
the force of three saturated tension bars. The independent column check
uses signed stresses and adaptive integration. Both replay paths leave
the external library unchanged.

For an isolated macOS arm64 replay with Python 3.11, use a temporary
dependency directory. The external tools are outside the product dependencies.

```bash
deps="$(mktemp -d)"
./scripts/python_runtime.sh -m pip install --target "$deps" openseespymac==3.8.0.0 PyNiteFEA==3.3.0 rcdesign==0.4.13 numpy==2.4.3 scipy==1.17.1 sympy==1.14.0
PYTHONPATH="$deps" ./scripts/python_runtime.sh docs/verification/g1-d03/solvers.py
PYTHONPATH="$deps" ./scripts/python_runtime.sh Python/tests/g1_d03/sections.py
PYTHONPATH="$deps" ./scripts/python_runtime.sh docs/verification/g1-d03/rcdesign_probe.py
```

For the additional 0.4.18 comparison use the [isolated working directory
procedure](../../docs/verification/library-027-comparator-reference.md)
with its original project metadata and a compatible interpreter. Keep the
external results separate from future installed StructLib observations.

### D04 installed 0.33.0 replay

**The synthetic G+1 building remains on HOLD.** The paired floor and the G+1
frame are separate fixtures. [Recorded results](../../docs/verification/g1-d04/results/summary.json)
and [pinned inputs](../../docs/verification/g1-d04/evidence/bindings.json)
identify the PyPI wheel, tag, Python environment and data. The CLI and
Python API returned the same floor review. No live ETABS model was used.

#### Paired floor and trial column

[Floor review](../structural_lib/services/floor_review.py) preserves the signed
column actions but explicitly returns `COLUMN_INTAKE_ONLY`. The
[paired packet](floor_review/etabs-paired/packet.json) supplies no verified
column section, reinforcement or restraints. L2/B1 passes its scoped check.
**L2/B2 fails** at ULS-G1, 200 mm, with hogging utilization 1.29923. The
L2/C1 result stays `NOT_EVALUATED` in that review.

The [consumer](../../docs/verification/g1-d04/use_wheel.py) checks the model
and capture revisions, source hashes, axes, object, element, station, case
and all six signed actions. For this vertical member only, local +2 points
right and +3 points up on the section. With compression positive, the mapping
is `Pu = −P`, `Mx = M2`, `My = −M3` after converting N and N·mm to kN and
kN·m. See [CSI frame forces, Fig. 39](https://docs.csiamerica.com/manuals/etabs/Analysis%20Reference.pdf#page=165).
Keep V2, V3 and T with each row. They remain unchecked here.

The [trial cage](../../docs/verification/g1-d04/inputs/trial-c1.json) uses
the synthetic eight-bar COL02 example. It cannot establish the actual C1 design.
All three [rows](floor_review/etabs-paired/column-forces.csv) are at 500 mm
with Mx = −23 and My = −18.75 kN·m.

| Row | Combination | Compression | Installed result for the trial only |
|---|---|---|---|
| 4 | ULS-G1 | 500 kN | Strength ratio 0.297932, PASS |
| 5 | ULS-G2 | 450 kN | Strength ratio 0.320590, governing PASS |
| 6 | SLS-G1 | 400 kN | Peak concrete stress 8.573 MPa, within the assumed 10 MPa limit. A 5 MPa limit gives HOLD. |

The two strength results agree with the [separate fixed-load calculation](../../docs/verification/g1-d04/evidence/independent.json).
The service probe checks equilibrium only. Choosing the largest axial
load would miss the governing pair. Mixed captures and missing cases held
the intake. Duplicated rows and changed file contents blocked it.

#### Failure hidden by detailing

A separate overload uses 500 kN, −150 and −100 kN·m with the same longitudinal
bars. It is deliberately absent from the ETABS table.

| Tie evidence | Member result in 0.33.0 | Strength returned |
|---|---|---|
| 150 mm pitch | FAIL, `COLUMN.PM_STRENGTH` | 1.954010 |
| Only pitch changed to 350 mm | FAIL, `COLUMN.TIE_SPACING` | None |
| Tie and cross-tie evidence removed | HOLD, `COLUMN.TIE_REQUIRED` | None |

The [tied member checker](https://github.com/Pravin-surawase/structural_engineering_lib/blob/v0.33.0/Python/structural_lib/services/column_tied_member.py#L208-L228)
requires a cage and an empty list of issues before strength runs. A spacing
failure therefore suppresses an independently reproducible overload.
Without tie data even the cage is absent. A repair should separate the
evidence for bar positions and section applicability from the tie checks.
Keep any independently established failure visible alongside missing evidence.
Withhold strength if the section itself is indeterminate. Never infer a
member pass from a partial check.

#### Separate D03 comparison

| Scope | What the installed wheel established | What stays open |
|---|---|---|
| B2 column stack | 12 ultimate end cuts matched 48 signed principal-axis capacities at fixed compression. Twelve service cuts closed equilibrium. | A slice does not check the applied moment pair. The two-face approximation changes the bars. The trial hoop fails cover and enclosure. Restraints and member acceptance remain unresolved. |
| L1-P-A1 | The one-metre strip gives PASS, FAIL, PASS for P1, P2, P3 at 24 kN·m/m. | The gross panel ratio of 1.25 falls outside the one-way method. |
| L1 X spans | Pure bending controls at ±175 kN·m give B1 PASS and B2 FAIL. | All 12 simultaneous span cases include axial force outside the signed beam request. These B1/B2 design revisions are unrelated to the paired floor IDs. |
| L1-B2 | Six member ends per case were retained. Removing the upper column prevents a complete cut. | The independent J1 clashes remain. J2 clears only those intersections. Joint applicability and detailing remain unverified. |
| PAD-B2 | U0 matched X and Y flexural demand, X one-way shear demand and punching stress. | The governing shear result is X at both depths. Y shear, eccentric S± contact, detailing and ground approval remain open. |

The [comparator](../../docs/verification/g1-d04/compare.py) separates
printed precision from calculation method. Lesson 6 gives 895.841394 mm²
using the printed coefficients. Independent bisection using the same stress
block as the wheel gives 899.185524 mm², matching the wheel. The 3.344 mm²
difference comes from the method. The D03 tolerances and targets are unchanged.

#### Run outside the checkout

Use the repository root with the `v0.33.0` tag available. This historical
replay requires the same version for both the archived inputs and the
installed wheel. Keep it separate from the current installation above.
Use Python 3.11 as in the original run. No external frame solver is needed.

```bash
work="$(mktemp -d)"
d04_version=0.33.0
cp -R docs/verification/g1-d04 "$work/run"
git archive "v${d04_version}" \
  Python/examples/floor_review/etabs-paired Python/examples/g1_reference \
  Python/examples/tied_rectangular_column_member.py \
  docs/verification/g1-d03 docs/verification/check_g1_d03_reference.py \
  docs/verification/check_library_027_references.py \
  docs/verification/check_library_029_col02_reference.py \
  docs/verification/library-029-col02-rectangular-column.json \
  docs/verification/library-0330-release-artifacts.json | tar -x -C "$work/run/inputs"
./scripts/python_runtime.sh -m venv "$work/venv"
py="$work/venv/bin/python"
"$py" -I -m pip --isolated install --index-url https://pypi.org/simple/ \
  --only-binary=:all: --no-cache-dir --report "$work/install.json" "structural-lib-is456==${d04_version}"
"$py" -I -B "$work/run/replay.py" --output "$work/out"
```

[Replay](../../docs/verification/g1-d04/replay.py) checks the 424 installed
package files, input identities, preview, CLI review and API output. The
[reference step](../../docs/verification/g1-d04/independent.py) runs without
site packages. Inspect `summary.json`, `observations.json` and `differences.json`
under `$work/out`. A successful replay includes the expected failures and
holds. Independent engineering review remains open.

### D07 column end actions

**Use the 0.34.0 source tag and wheel.** Use the two B2 segments from the synthetic
G+1 frame. This example keeps the original D03 files and D04 replay intact.
Run from the repository root.

```bash
work="$(mktemp -d)"
./scripts/python_runtime.sh Python/examples/g1_reference/column_actions.py > "$work/ends.json"
./scripts/python_runtime.sh docs/verification/check_g1_d07_reference.py "$work/ends.json"
```

To repeat both external frame analyses, first install the optional D03 solver
dependencies in `$deps` as described above. Then run the independent checker.

```bash
PYTHONPATH="$deps" ./scripts/python_runtime.sh docs/verification/check_g1_d07_reference.py "$work/ends.json" --solvers
```

The [consumer](g1_reference/column_actions.py) verifies the frozen model,
analysis basis, signed actions and target fingerprints. It selects the two
columns and passes unmodified force and moment values to
`structural_lib.services.column_end_actions.reconcile_column_end_actions_v1`.
Supply the capture as UTF-8 JSON bytes, a separately maintained
`current_basis` and the previously reviewed `expected_sha256`. Computing the
expected hash from the incoming file defeats the check against a balanced
pair from the wrong case.

Each static case contains both ends of every declared segment in one row.
The input order at each end is Fx, Fy, Fz, Mx, My, Mz, first i then j.
Use either kN and kN·m or N and N·mm consistently. Positions are in mm.
The [global frame actions](https://opensees.berkeley.edu/OpenSees/manuals/usermanual/259.htm)
act on the element at the joints. This profile admits only vertical +Z
columns with global X to the right, Y at the section top, no offsets and
no intermediate loads. ETABS internal section forces have their own
[paired review](../../docs/guides/review-one-floor.md#check-a-supplied-column-separately).

For each section, take the action on the upper piece. Keep all six signs
at i and reverse all six at j. The output carries signed X and Y shears,
compression-positive axial force, right-hand X and Y bending moments and
torsion about Z. At L1-B2 the lower j end is immediately below the joint
and the upper i end is immediately above it. Under U+ they carry 458.502
and 206.330 kN compression respectively. Preserve both.

The [independent checker](../../docs/verification/check_g1_d07_reference.py)
compares 24 rows and 144 components with the original source. It reconstructs
each cut from the **opposite** joint by carrying the force through 3.2 m
and including its moment arm. Software comparisons use 1e−7 absolute plus
1e−9 times the reference magnitude in kN or kN·m. The frame has zero B2
torsion, so a separate [nonzero end couple](../tests/integration/test_column_end_actions.py)
exercises both signs and unit systems.

`BLOCKED` withholds every cut. `RECONCILED` confirms the bound row inventory
and segment equilibrium. Keep the independent comparison and member
assessment separate. Bracing, effective lengths, transverse restraint,
strength and complete building acceptance remain unresolved.

### D08 slab loads and beam actions

**Use the 0.34.0 source tag and wheel.** From the repository root, run the
[consumer](g1_reference/slab_beam_line.py) and the separate
[checker](../../docs/verification/check_g1_d08_reference.py).

```bash
work="$(mktemp -d)"
./scripts/python_runtime.sh Python/examples/g1_reference/slab_beam_line.py > "$work/line.json"
./scripts/python_runtime.sh docs/verification/check_g1_d08_reference.py "$work/line.json"
# Optional, with the D03 solver dependencies described above
PYTHONPATH="$deps" ./scripts/python_runtime.sh docs/verification/check_g1_d08_reference.py "$work/line.json" --solvers
```

Use `structural_lib.services.slab_beam_line.reconcile_slab_beam_line_v1`
with the JSON capture, separately retained `expected_sha256` and
`current_basis`. The digest binds panel identities and frame results even
if swapping two equally loaded panels would preserve equilibrium. A stale
source, missing pair, duplicate bearing or unbalanced member blocks all rows.

#### Where A1 goes

D03 assumes simply supported strips in Y. Each 5 m × 4 m panel carries
8 kN/m² including slab weight. Half of A1's 160 kN goes to L1-X-1-AB.
The other 80 kN goes to L1-X-2-AB. The 3 kN/m net beam weight excludes slab
weight. The six transverse Y beams receive only that net weight.

| Span | Bearing panels | Unfactored load (kN/m) | U0 load (kN/m) | U0 end reaction sum (kN) |
|---|---|---:|---:|---:|
| L1-X-2-AB | A1 and A2 | 16 + 16 + 3 | 52.5 | 262.5 |
| L1-X-2-BC | B1 and B2 | 16 + 16 + 3 | 52.5 | 262.5 |

The global analysis already includes each contribution. The library checks
both ends against that load, then uses only the distributed load between
the joint and the cut to recover internal actions. Never superimpose slab
reactions or a new beam solution on these rows. This profile covers four
adjacent rectangular panels with full uniform pressures, centred supports
and no offsets, point loads or additional member loads.

#### Reading the signed rows

Coordinates are in mm, forces in kN and moments in kN·m. Each `source_pair`
retains the declared global components at i then j. `pair_kn_knm` normalizes
N and N·mm exports when needed. For the +X spans, local axes 1, 2 and 3
are +X, +Z and −Y. P is compression positive. Sagging-positive moment is
−M3. At L1-B2 the two U0 faces lie at 4775 and 5225 mm on the line. Both
hog at −88.028 kN·m with signed V2 of −125.064 and +125.064 kN respectively.
The sagging peaks occur where V2 vanishes, away from the midpoints.
`governing` keeps tied row IDs by use and demand. Each ID selects one
concurrent row including its case, station, support side and cage revision.

The frozen D03 targets use the i end. The optional solver comparison
reconstructs each cut from the j end. The limit per component is 1e−7
absolute plus 1e−9 times the reference magnitude in the stated units.

#### What stays open

For a one-metre synthetic strip the support reaction is qL/2 and the peak
moment is qL²/8. The IS 456:2000 38.1 and G-1.1 steel-area check retains
P1 PASS, P2 FAIL and P3 PASS for U0 flexure only. A four-edge panel with
aspect ratio 1.25 is outside the one-way panel route. The continuous one-way
and two-way supplied-action routes require different evidence.

The gross rectangular B1 section has both bar rows recorded. All twelve
case/span pairs carry axial tension. The continuous-beam request cannot
represent it. Preserve every component and hold strength, anchorage and
serviceability. The [separate support shear control](../tests/integration/test_slab_beam_line.py)
uses the independent axial-free BEAM01 specimen. No panel, beam or
building acceptance follows from a reconciled trace.

### D09 B2 column stack

**Use the 0.34.0 source tag and wheel.** Run both trial cages on the same six signed cases
at the two ends of each B2 segment. From the repository root run

```bash
work="$(mktemp -d)"
./scripts/python_runtime.sh Python/examples/g1_reference/column_stack.py > "$work/stack.json"
./scripts/python_runtime.sh docs/verification/check_g1_d09_reference.py "$work/stack.json"
```

[`review_column_stack_trial_v1`](../structural_lib/services/column_stack.py)
accepts the original D07 capture, its independent current basis and hash,
and a separately pinned design trial. It rebuilds the 24 rows, preserving
P, Mx, My, Vx, Vy and T together. Keep the lower j and upper i rows distinct
at L1-B2. Positive Mx compresses the top and positive My the left on this
section. Bar IDs follow coordinates. For example, the upper left corner of
the 450 × 500 mm section is scheduled bar C6, even though the rectangular
cage checker calls that slot C1. Both trials use eight 20 mm bars
(2513.27 mm², 1.117%), M25 concrete and Fe500 longitudinal steel.

| Trial | Longitudinal centres and Fe415 hoop | Lower peak at B0, i | Upper peak at RF, j | Trial result |
|---|---|---:|---:|---|
| C1 | 55 mm inset, 10 mm at 150 mm | 0.075513 | 0.085565 | FAIL for the trial cover and bend |
| C2 | 60 mm inset, 8 mm at 100 mm | 0.076879 | 0.087221 | PASS for the assumed local checks only |

The ratios are section checks. U+ and U− tie at each peak with opposite
compression faces. U0 has zero applied moments and is governed by minimum
eccentricity about y. The trial uses the 3200 mm node spacing as the
reference unsupported length for that calculation. Actual clear lengths,
bracing and end fixity have yet to be established.

- **C1** uses the D03 centres with a conditional D04 closure. The trial
  allows 35 mm to the outer hoop against this library profile’s 40 mm.
  The longitudinal bars have 45 mm clear cover. The 15 mm inside bend also
  clips the corner bars. Leave effective lengths unresolved and give the
  hypothetical hoop no positive shear credit.
- **C2** is a separate sensitivity case. It uses 40 mm outer cover, a
  12 mm inside bend and two midpoint links. Braced pin ends in each plane
  give trial effective lengths of 3200 mm and ratios of 6.40 and 7.11.
  Recheck bar paths through the joint after any change to centres or links.

The [independent checker](../../docs/verification/check_g1_d09_reference.py)
compares C1 against D03 and recomputes C2 capacities with COL02. SEC03
checks equilibrium, concrete compression and all eight steel strains
at service with trial moduli 25000 and 200000 MPa and a 10 MPa linear
compression limit. COL07 checks both signed shear components. Its declared
shared-hoop screen sums the two utilizations for simultaneous demand.
It is a trial assumption. The [controls](../tests/integration/test_column_stack.py)
include an overload missed by checking each direction separately, reversal,
missing evidence and the slender limit in either plane.

**Both members and the building remain on HOLD.** Neither trial establishes
actual restraints, end-zone tie coverage, confinement, splices or joint
continuity. There is no new frame analysis or approval of a cage revision.

### D10 L1-B2 interior joint

**Use the 0.34.0 source tag and wheel.** Review one synthetic interior joint with
[the example](g1_reference/interior_joint.py). Run from the repository root.

```bash
work="$(mktemp -d)"
./scripts/python_runtime.sh Python/examples/g1_reference/interior_joint.py > "$work/joint.json"
./scripts/python_runtime.sh docs/verification/check_g1_d10_reference.py "$work/joint.json"
# Optional, using the D03 solver environment described above
PYTHONPATH="$deps" ./scripts/python_runtime.sh docs/verification/check_g1_d10_reference.py "$work/joint.json" --solvers
```

[`review_interior_joint_v1`](../structural_lib/services/interior_joint.py)
takes the original D08 floor and D07 column captures, a separate current
basis, the joint input and independently retained hashes. Each column
schedule must agree with the pinned D09 trial on both legs. Connectivity
determines the ends before the service evaluates a case.

| Axis | Negative side, j end | Positive side, i end |
|---|---|---|
| X | L1-X-2-AB | L1-X-2-BC |
| Y | L1-Y-B-12 | L1-Y-B-23 |
| Z | C-B2-B0-L1 | C-B2-L1-RF |

Read `equilibrium` separately from `straight_trial` and `joint_status`.
The frame gives global joint-on-element forces and moments at the node.
Negate all six components at **both** i and j to obtain the member actions
on the joint. Add the factored 18 kN downward load at L1-B2 once.
Under U0 the member resultant is +27 kN vertically and the nodal load is
−27 kN. Slab and beam weights are already in the pairs. A D08 support
face or D09 compression-positive section cut is a different free body.

The [independent calculation](../../docs/verification/check_g1_d10_reference.py)
uses the far end of each member, the signed lever arm and the member load
at midspan to recover all 216 signed components. The local tolerance is
1e−7 kN or kN·m. Solver comparisons add 1e−9 times the reference magnitude.
A missing or stale end blocks the cut. A complete unbalanced cut retains
the residuals and fails equilibrium.

#### Opposite bar paths

Match each straight trial across the two opposed schedules by mark,
coordinates, diameter and revision. Beam offsets increase toward +Y for
X beams and +X for Y beams. Depth is downward from beam top. Vertical bars
use global X and Y offsets from the column axis. The local drawing origin
is on that axis at beam top. The following gaps are nominal surface gaps.

| Trial | X and Y bars per layer | Vertical bars | Through paths | Beam to column | X to Y |
|---|---|---|---:|---:|---:|
| J1 | 3 × 20 mm | C1 or C2 | 20 | −20 mm, eight clashes | 5 mm |
| J2 | 4 × 16 mm | C1 or C2 | 24 | +16 mm, clear | 24 mm |

Changing the inset from 55 to 60 mm leaves the four midpoint bars on the
same transverse lines. J2 changes the beam rows, reducing steel per layer
from 942.48 to 804.25 mm². Recheck the new beam design. The original C1
trial closure still fails even where J2 clears the vertical bars.

**Joint and building remain on HOLD.** These are assumed straight paths.
Matching ends cannot prove anchorage, splices, joint links, installation
tolerances or constructibility. The regular ductile profile uses one
column width for both directions. The 450 × 500 mm column and unverified
inflection positions prevent its use here. Joint shear and the
column-to-beam strength hierarchy remain unverified. See the
[negative controls](../tests/integration/test_interior_joint.py).

### D11 B0-B2 foundation transfer

**Use the 0.34.0 source tag and wheel.** [Replay the reactions](g1_reference/pad_transfer.py)
from the repository root. The fixed pad is a synthetic trial.

```bash
work="$(mktemp -d)"
./scripts/python_runtime.sh Python/examples/g1_reference/pad_transfer.py > "$work/pad.json"
./scripts/python_runtime.sh docs/verification/check_g1_d11_reference.py "$work/pad.json"
# Optional, with the D03 solver environment above
PYTHONPATH="$deps" ./scripts/python_runtime.sh docs/verification/check_g1_d11_reference.py "$work/pad.json" --solvers
```

[`review_pad_transfer_v1`](../structural_lib/services/pad_transfer.py)
binds one D07 column capture and a separately pinned foundation request
to the current analysis basis. The base node B0-B2, support F-B2 and
foundation unit PAD-B2 have distinct identities. Each global
`JointReactionRowV1` must match all six concurrent components at the i end
of C-B2-B0-L1. This node carries no other load. Local axes, a changed
step or a shared footing cannot use this route.

#### Transfer and contact

Use right-handed global XYZ. Reverse the frame reaction to obtain the
column action on the pad. To express a force and moment at the underside,
add **r × F** to the moment, with r measured from the bottom centroid to the
load point in metres. The [contact calculation](../structural_lib/codes/is456/footing/contact.py)
keeps the applied action separate from the ground resultant required
for equilibrium. On this centred pad the arm is (0, 0, 0.5) m.

For S+, the moments on the frame are (+6.913, −9.221) kN·m. At the
underside the pad receives (−8.715, +11.624) kN·m from the column.
The positive upward pressure must resist (+8.715, −11.624) kN·m.
Horizontal resistance remains open. A nonpositive corner invalidates
the full-contact assumption. Never clip the trial pressures to zero.

| Cases | Normal pressure method | Gross vertical (kN) | Corner range (kPa) |
|---|---|---:|---:|
| S0 | Concentric, fixed pad | 454.085 | 78.834 |
| S+ and S− | Eccentric, biaxial full contact | 454.085 | 70.006–87.662 |
| U0 | Concentric, fixed pad | 681.128 | 118.251 |
| U+ and U− | Eccentric, biaxial full contact | 544.902 | 84.008–105.195 |

The 2.4 × 2.4 × 0.5 m pad weighs 72 kN. It enters at contact once,
multiplied by the gravity factor. The frozen model excludes backfill.
Only service cases use the assumed 150 kPa gross limit. S+ and S− tie at
opposite corners. U0 includes 108 kN of pad weight in gross contact.
The net structural force is 573.128 kN, giving 99.501 kPa.

`pair.inputs` retains the original pad dimensions, service gross load and
ultimate net action for the eligible S0/U0 pair. The existing concentric
sizing API would select new dimensions. A nonzero moment, horizontal
component or offset prevents an axial handoff, even when moments cancel
at the underside. See the [controls](../tests/integration/test_pad_transfer.py).

The [independent comparison](../../docs/verification/check_g1_d11_reference.py)
checks the D03 targets and recovers vertical force and both moments by
integrating the four corner pressures. The numerical limit is 1e−7
absolute plus 1e−9 times the reference magnitude in the declared units.

**Foundation and building remain on HOLD.** No settlement, sliding,
overturning, partial contact, uplift, structural resistance, dowel or
detailing approval follows. An assumed soil limit cannot establish
site suitability.

### D12 Fixed pad and connected trace

**Use the 0.34.0 source tag and wheel.** [Run the connected example](g1_reference/connected_pad.py)
from the repository root. It calls the installed library with the D07–D11
source captures. It never adds the slab, end actions or footing weight back
into the frame analysis.

```bash
work="$(mktemp -d)"
./scripts/python_runtime.sh Python/examples/g1_reference/connected_pad.py > "$work/trace.json"
./scripts/python_runtime.sh docs/verification/check_g1_d12_reference.py "$work/trace.json"
```

Use the [independent check](../../docs/verification/check_g1_d12_reference.py)
without the file argument to generate the targets alone. It integrates
the frozen D03 corner pressures over the actual cuts using Gauss quadrature.
For software comparisons use 1e−7 absolute plus 1e−9 times the reference
magnitude in the stated units. The earlier printed hand examples retain
their own rounding tolerances.

#### D12A — Gravity on the original pad

In D04 each call asked for the governing axis at a single depth. Both
returned L (X), including the call with the Y depth. The new
[directional shear function](../structural_lib/codes/is456/footing/one_way_shear.py)
returns both full-width results and a utilization envelope. L corresponds
to X and B to Y here. The legacy common-depth function retains its output.
The sizing API retains its own scope.

F1 provides 16 mm deformed bars at 150 mm both ways, X below Y with
60 mm cover. The 500 mm section gives 432 and 416 mm effective depths.
The centroid of the two equal steel areas gives 424 mm for the punching
comparison. The 99.501 kPa net pressure excludes the uniform pad weight.

| U0 direction | Moment at face (kN·m/m) | Resistance (kN·m/m) | Shear at d (kN/m) | Stress (MPa) | Table 19 utilization |
|---|---:|---:|---:|---:|---:|
| X | 47.294218 | 236.024568 | 54.029213 | 0.125068 | 0.319583 |
| Y | 44.899967 | 226.695294 | 53.133701 | 0.127725 | 0.321280 |

Y governs one-way shear despite the smaller force. Punching at d/2 gives
a 3,596 mm perimeter and 0.323192 MPa direct stress against 1.25 MPa.
These are conditional calculations for the supplied reinforcement.
[The qualifying bar and physical applicability questions](../../docs/verification/is456-amendment-impact.md#current-isolated-footing-one-way-shear-follow-up--1-october-2026)
remain open.

#### D12B — Reversed pressure

[The fixed-pad calculation](../structural_lib/codes/is456/footing/fixed_pad.py)
uses the actual underside moments. It integrates the net pressure over each
full-width projection from the column face for bending and from d for shear.
Each result is divided by transverse width. U+ governs on the positive faces,
U− on the negative faces. The peak X and Y moments are 39.933710 and
37.427725 kN·m/m. Offset columns, torsion, loss of contact, uplift and net
pressure reversal remain outside this check.

For the interior punching sensitivity, integrate the first moment of the
net normal reactions outside the centred d/2 rectangle. Apply the shear
fraction to each axis and recover a linear stress field on the four sides.
The maximum is 0.279504 MPa for U± at opposing corners. This calculation
uses the underside pressure plane. The actual unbalanced connection moment,
horizontal force transfer and stability are unresolved. Eccentric punching
remains on HOLD.

The basis is [IS 456:2000 §§31.3 and 31.6](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=67)
and [§34](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=77),
with §38.1, §40.2 and Table 19 for the supplied steel checks. See also
[the SAFE IS 456 perimeter method, §8.5.2](https://ottegroup.com/wp-content/uploads/2021/02/SAFE-2016-RC-Design.pdf#page=217).
The latter informs the method. No SAFE model was run.

#### D12C — Transfer, anchorage and trace

[The review service](../structural_lib/services/fixed_pad.py) binds the
mesh to the signed transfer. Column bearing uses the actions at the top of
the pad and takes no supporting-area enhancement. U0 gives 2.547234 MPa
against 11.25 MPa. U± interface corner stresses are diagnostic only.
The centred 16-bar layers have 915 and 890 mm available for straight
development against 776.786 mm at full stress. Exposure, congestion,
continuity, laps and construction approval are outstanding.

D03 supplies no dowel arrangement. A separate full-stress straight trial
matches C1 with eight 20 mm bars. The area exceeds 1,125 mm², but even
440 mm maximum embedment falls short of 776.786 mm in compression and
970.982 mm in tension under §26.2.1. The trial fails. No alternative
detail is inferred. See [NPTEL Lesson 28](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m11l28.pdf#page=24).

The complete input follows A1 through L1-X-2, all six ends at L1-B2,
both B2 segments, F-B2 and PAD-B2 for six cases. Removing the upper leg
blocks the connected result. P2 flexure, C1 enclosure, J1 clashes and
the straight dowel trial retain their failures. C2 assumes restraints and
J2 changes steel. **TRACED describes the source path. Foundation and
building remain on HOLD.**

### D12D B2 column to footing connection

**Use the 0.34.0 source tag and wheel.** [Replay the connection](g1_reference/pad_connection.py)
from the repository root. The D12C full-stress trial remains a failure.
The new trial checks a different load path on the same F1 geometry.

```bash
work="$(mktemp -d)"
./scripts/python_runtime.sh Python/examples/g1_reference/pad_connection.py > "$work/b2.json"
./scripts/python_runtime.sh docs/verification/check_g1_d12d_reference.py "$work/b2.json"
# Optional, using the OpenSees dependencies from D03 above
PYTHONPATH="$deps" ./scripts/python_runtime.sh docs/verification/check_g1_d12d_reference.py "$work/b2.json" --solvers
```

#### Steel and development

The original pad has no specified dowels. Eight straight 20 mm dowels at
full stress need 776.786 mm for compression and 970.982 mm for tension.
The 440 mm cover-based upper bound already fails before mesh interference.

[The new trial](../structural_lib/services/pad_connection.py) continues
the eight C2 bars directly into F1 without a splice between 370 mm below
the face and 2,650 mm above it. No lap, bend, hook or coupler contributes
to the checked length. This keeps 2,513 mm² of transfer steel against the
1,125 mm² minimum. Ties at 100 mm run from 50 to 2,550 mm with link
offsets of 12 and 24 mm. The nearest bottom mesh gap is 58.85 mm against
a 25 mm placement trial. C2 is a separate braced trial, with unverified
actual restraint, end confinement, construction joints and upper continuity.

[The applied-action calculation](../structural_lib/codes/is456/footing/column_connection.py)
solves for an affine strain plane using the first compression branch of
the design stress curve, net steel and both signed moments. It requires
compression everywhere and elastic steel. Four additional local probes
reverse both moment signs with the minimum eccentricity bounds. These
probes never change the analysed forces. The highest bar stress in the
probes is 56.96 MPa, giving 101.710 mm compression development at 2.8 MPa
bond stress. The 370 mm extension meets this **demand-only** comparison.
It cannot develop full stress. Loss of full compression, an unverified
basis or a missing bar path cannot authorize a shorter anchorage.

The basis is [IS 456:2000 §§26.2, 34.4 and 38.1](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=55).
[IIT Kharagpur Lesson 29, p. 9](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m11l29.pdf#page=9)
gives an independent axial continuation example. Its stated 129.978 MPa
gives 270.7875 mm, within half the last printed unit of 270.8 mm. Its
axial excess-load allocation is specific to that example.

#### Free bodies and horizontal actions

For the centred 874 × 924 mm punching rectangle, use a vertical shear
section of depth 424 mm. Its centroid is 212 mm below the column face
and 288 mm above the underside. Transport the column action and the
interior base reactions to that centroid. Include both tangential forces
at the underside and subtract uniform pad weight once. Independently
integrating the exterior tractions recovers the same six actions.

| U+ plane, reaction sense | Fx (kN) | Fy (kN) | Fz (kN) | Mx (kN·m) | My (kN·m) | Mz (kN·m) |
|---|---:|---:|---:|---:|---:|---:|
| Support on frame | −5.768 | −4.326 | 458.502 | 8.295 | −11.065 | 0 |
| Outer pad on central plug | −4.959 | −3.720 | 394.218 | 9.170 | −12.262 | 0 |
| Ground on pad, gross | −5.768 | −4.326 | 544.902 | 10.458 | −13.949 | 0 |

The cut moment is split into the shear and flexural fractions under
[§§31.3.3 and 31.6.2.2](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=71).
The direct and unbalanced stresses are retained separately. U± give
0.277316 MPa on opposite corners under the declared **uniform tangential
base traction**. D12B's 0.279504 MPa pressure-only sensitivity remains
available separately. Without the traction basis, all four lateral cases
stay on HOLD even if the net underside moment is zero.

The output reports the horizontal resultant divided by area and the
[friction ratio](https://engineeringstatics.org/pdf/statics.pdf#page=326)
it would require at the least compressed point under uniform traction.
No soil coefficient or joint shear resistance has been supplied. The
column hoop check does not establish sliding or interface capacity.
The building, foundation and connection remain on HOLD.

[Independent targets](../../docs/verification/check_g1_d12d_reference.py)
use the frozen D03 reactions and pressure corners, analytic polynomial
section integrals and numerical perimeter integration. Optional
[OpenSees checks](../../docs/verification/g1_d12d_solvers.py) apply
the top and base loads at their own elevations on a separate supported
free body and solve a nonlinear fibre section. They verify equilibrium
and the conditional section model. They do not simulate soil behaviour,
bond slip or physical punching failure. Software tolerance is 1e−7
absolute plus 1e−9 times the reference magnitude in the stated units.

### D12E synthetic B2 connection resistance

**In 0.34.0** the original F1 detail fails full development.
The [revised example](g1_reference/pad_resistance.py) evaluates a separate
F2 footing under the same six D03 fixed-base reactions. The **ordinary
B2 connection** passes within these assumptions. The foundation and
building remain on HOLD. Use the 0.34.0 package with these examples.

```bash
work="$(mktemp -d)"
./scripts/python_runtime.sh Python/examples/g1_reference/pad_resistance.py > "$work/b2.json"
./scripts/python_runtime.sh docs/verification/check_g1_d12e_reference.py "$work/b2.json"
# Optional, with the D03 OpenSees and PyNite dependencies
PYTHONPATH="$deps" ./scripts/python_runtime.sh docs/verification/g1_d12e_solvers.py
```

Supply `resistance` and its independently retained SHA-256 together to
[review_pad_connection_v1](../structural_lib/services/pad_connection.py).
Without both optional arguments the D12D demand-only result is unchanged.
The [resistance service](../structural_lib/services/pad_resistance.py)
checks the linked column, detail, mesh, pad and analysis. Read
`connection_status`, `checks`, `failed`, `holds` and `missing_inputs`
together. BLOCKED means the inputs could not be reconciled. A known
failure survives missing evidence. A case marked CHECKED has run the
calculation. Read its resistance and governing outcome separately.

#### Why the original detail fails

| Case | Check | Outcome |
|---|---|---|
| F1 | 370 mm straight C2 extension in the original 500 mm pad | FAIL at full stress |
| F2 | 1,000 mm extension below the face and 2,650 mm continuous above | PASS for the synthetic scope |
| Short | 900 mm extension in F2 | FAIL in tension even though compression fits |
| Weak joint | 28 kPa shear ceiling | FAIL at U±, service fits |
| Weak ground | Friction coefficient 0.016 | FAIL at a sliding factor of 1.288 |
| Short link zone | Last footing hoop only 250 mm deep | FAIL |
| Missing ground or face steel | No supporting input | HOLD |
| Excess drift or special confinement | Outside the ordinary no-sway method | HOLD |
| Weak joint and missing ground | Independent outcomes | FAIL with ground still unresolved |
| Inadequate side steel or clashing upper bars | Check both face area and clearances | FAIL |

F2 is an illustrative 3,000 mm square pad, 1,150 mm thick, with Ø20 at
150 mm both ways at the bottom. It was selected for a straight-bar
benchmark and has not been optimized. Its own weight, contact, critical
sections and moment arms are recomputed. Changing frame fixity or
stiffness requires new analysis. At M25 and Fe500 the full compression
and tension requirements are 776.786 and 970.982 mm. The 26 C2 hoop
sets above the face continue through four additional stations at −50,
−150, −250 and −350 mm. The 300 mm minimum extension and 100 mm pitch
limit are project inputs for this ordinary case.

Over 1 m thickness, check 360 mm²/m in each direction on each face in
addition to minimum tension steel. F2 uses Ø12 at 220 mm in the upper
layers, 82 and 94 mm deep. The minimum clearances are 39 mm to column
bars and 22 mm to the staggered links. Each side face has five horizontal
and fourteen vertical Ø12 bars. Side quantities establish nominal area
only. Perimeter anchorage and fabrication details remain outside scope.
See [IS 456:2000 §§26.2, 26.3, 26.5 and 34.4–34.5](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=79).

#### Load and resistance assumptions

- The [elastic frame inputs](g1_reference/b2_restraint.json) split L1 and
  roof loads into permanent 5 and 4 kPa and imposed 3 and 2 kPa. Beam and
  column weights remain permanent. The two solvers reproduce the separate
  permanent and horizontal base reactions. Integrating lower-column
  curvature independently recovers the first-storey displacements.
- For [Annex E.2 and §25](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=105),
  bound the stability indices by using the largest selected storey load,
  2,652 kN, and matched elastic displacement over shear in each direction.
  The indices are 0.005083 and 0.004113 against 0.04. Use the full
  3,200 mm storey height without any rotational reduction for both axes.
  The analysis base remains fixed.
- The [resistance calculations](../structural_lib/codes/is456/footing/connection_resistance.py)
  assume uniform tangential traction and compression everywhere. At the
  prepared joint, resistance is the lesser of 150 kPa and 0.20 times
  minimum concrete compression in kPa. At the dry underside use 0.35
  times minimum ground pressure. These are separate **synthetic inputs**.
  IS 456 §13.4 concerns construction joints and supplies neither coefficient.
  No cohesion, passive resistance, dowel shear or groundwater adjustment
  is credited. The [FHWA sliding discussion](https://www.fhwa.dot.gov/engineering/geotech/pubs/010943.pdf#page=105)
  gives background on the friction model.
- For [§20.2 sliding](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=46),
  the adverse characteristic pair uses 0.9 times the permanent reaction
  and pad weight once. Beneficial imposed load is omitted. Both directions
  produce 483.851 kN normal and 6.008 kN horizontal. The friction-only
  factor is 28.185 against 1.4. Local uniform traction and global sliding
  are separate checks. These probes do not establish completeness of
  project load combinations.

[Independent references](../../docs/verification/check_g1_d12e_reference.py)
use D03 signed actions, exterior Simpson integration, polynomial section
equilibrium, face schedules and separate hand calculations. Compare
unrounded values within 1e−7 absolute plus 1e−9 relative in the stated
units. Printed examples use their own precision. The
[optional solver comparison](../../docs/verification/g1_d12e_solvers.py)
checks 108 reactions, 18 displacements and the permanent load total.
These checks establish software agreement for synthetic inputs. They
cannot establish site properties, actual restraint, seismic detailing,
settlement, overall stability or professional approval.

### D13 floor, roof and stair load paths

Use a **matching 0.34.0 installation** with the repository examples.
Run from the root. Keep original R1 and revised R2 as separate inputs.

```bash
./scripts/python_runtime.sh Python/examples/g1_reference/building_loads.py > /tmp/g1-loads.json
./scripts/python_runtime.sh docs/verification/check_g1_d13_reference.py /tmp/g1-loads.json
```

The [model](g1_reference/reference.json) has 24 beams, 18 column segments,
eight gross panels, 18 elevated intersections and nine base positions.
R1 declares no stair, walls or openings. Its synthetic 1 m strips span 4 m
in Y and deliver half their load to each X beam. A Y beam carries its own
net weight even when it receives no strip reaction. Floor pressures already
include slab weight, finishes and imposed loads. Add each column weight at
its upper joint once. Keep pad weights outside the frame. Six single-step
selectors probe concurrent actions. Load combination completeness is open.

The [R2 schedule](../../docs/verification/g1-d13/inputs.json) adds a centred
1 m by 4 m slot through the Y strips in RF-P-B2. Two disjoint pieces remain
on **each** bearing. Two east wall loads and eight parapet loads enter the
specified beams. These synthetic panels do not establish two-way behaviour,
opening trimming, local capacity, serviceability or reinforcement.

| Service gravity in kN | R1 | R2 |
|---|---:|---:|
| L1 and roof strips | 640 + 480 | 640 + 456 |
| Net beams and column weights | 324 + 324 | 324 + 324 |
| Walls and parapets | 0 | 32 + 54 |
| Upper stair bearing on L1-X-1-AB | 0 | 64.570227 |
| Nine frame supports combined | 1,768 | 1,894.570227 |
| Separate lower stair bearing | absent | 63.916732 |
| All gravity including the lower bearing | 1,768 | 1,958.486959 |

R2 models a straight exterior flight by vertical bearing only. The 1,200 mm
wide flight has 5,000 mm going, 3,200 mm rise and two full-share landings
of 1,200 and 1,500 mm. The upper reaction is a centred 1,200 mm patch.
The independent lower unit at grade receives only the lower reaction.
Under U0 the flight and landings total 192.730439 kN. The peak is
194.189071 kN·m across the full width at 3,847.788 mm from the lower seat.
The staircase workflow remains `REVIEW_REQUIRED`. The
[NPTEL worked example](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m9l20.pdf#page=16)
is a separate rounded benchmark with different geometry and load shares.

The service checks an independent intended schedule against the
[application rows](../../docs/verification/g1-d13/assignments.json) and
[signed actions](../../docs/verification/g1-d13/actions.json). Pin the
schedule and export digests independently. Never generate both accepted
digests from a submission under review. Identity includes source, recipient
and loaded interval. A fresh row ID cannot legitimize a duplicate.
Missing seats, changed ownership, stale revisions and failed member or
joint equilibrium block all cases. The example tests fourteen altered
exports, including an equal-weight swap and a missing external seat.

For each revision, check 252 simultaneous end pairs, 162 joint balances
and 432 beam stations. Positive axial force denotes compression. Local
2 points up. Local 3 points along −Y on X beams and +X on Y beams.
The independent check works from end j, with a separate load schedule
and a bisection search for zero shear. It uses an absolute tolerance of
1e-7 in the named units plus 1e-9 times the target magnitude. With the
optional OpenSees and PyNite dependencies used for D03, reproduce R2 via
`./scripts/python_runtime.sh docs/verification/g1-d13/solvers.py`.
The two models use split and unsplit elements and different global axes.

`RECONCILED` covers the specified synthetic paths. **Building HOLD**.
Every R2 frame base has nonzero Mz. B2 at U+ changes from zero to
−0.0547415852 kN·m. The D12E zero-torsion pad example stays bound to R1.
The tenth support is a destination only. Its foundation is undesigned.
Do not rank alternatives until strength, detailing and connected
requirements have been checked under their own model revision.

### D13A automatic bottom-grid selection

Use a matching 0.34.0 installation. The [search example](g1_reference/pad_search.py)
reuses the original R1 F2 connection inputs. The 3,000 mm square pad,
1,150 mm thickness, 60 mm bottom and end cover, six signed cases, C2
column extensions and all other reinforcement are fixed. R2 has torsion
outside this benchmark.

```bash
./scripts/python_runtime.sh Python/examples/g1_reference/pad_search.py > /tmp/g1-search.json
./scripts/python_runtime.sh docs/verification/check_g1_d13a_reference.py /tmp/g1-search.json
```

To use the service from Python, supply the same raw keyword arguments and
retained hashes as `review_pad_connection_v1`, including the bound synthetic
resistance basis. This example loads the source files from the repository root.

```python
import runpy
from structural_lib.services.pad_candidate_search import select_fixed_pad_mesh_v1

source = runpy.run_path("Python/examples/g1_reference/pad_resistance.py")
result = select_fixed_pad_mesh_v1(
    baseline=source["inputs"]("F2"),
    diameters_mm=[12, 16, 20, 25],
    pitches_mm=list(range(100, 226, 5)),
    steel_density_kg_m3=7850,
)
print(result["status"], result["selected"], result["minimum_ties"])
if result["selected"] is not None:
    print(result["candidates"][result["selected"]])
    print(result["reviews"][result["selected"]]["governing"])
```

| Ø20 pitch (mm) | Bars per direction | Side clear (mm) | Both directions (m) | Mass (kg) |
|---:|---:|---:|---:|---:|
| 150, original | 20 | 65 | 115.20 | 284.10 |
| 190 | 16 | 65 | 92.16 | 227.28 |
| 200 | 15 | 90 | 86.40 | 213.08 |
| 215 | 14 | 92.5 | 80.64 | 198.87 |
| 220 | 14 | 60 | 80.64 | 198.87 |

The 25 mm increment gives two eligible layouts out of 24. The 5 mm
increment gives five out of 104. All 24 shared results agree. Volume uses
whole straight bars cut to 2,880 mm. A common assumed steel density converts
this to mass. Equal volumes remain tied, with diameter then pitch ascending
to pick a reproducible representative. Ø20 at 215 mm and 220 mm both save
85.23 kg (30%) **in the bottom grid only**. No allowance for waste, pricing
or other steel is included. The result is a minimum within this catalogue.

#### How the checks work

For side B, cover c, diameter d and pitch s in mm, count
`1 + floor((B − 2c − d) / s)` bars in each direction, centre the array and
check both edges. Multiply by the area per bar for the steel across B.
Require 4,140 mm² per direction for this trial and verify the full nominal
strip quantity separately. The latter is a modelling safeguard. It is
not a separate code minimum. Of 104 layouts, 85 miss the nominal area,
44 miss minimum steel and 26 miss straight Y anchorage. Reasons overlap.
The selector preserves all reasons and fully reviews the five survivors.

The fixed-pad calculation now limits flexure and steel-dependent shear
credit to the lesser of the supplied full-width rate and the pitch rate.
A separate 7,500 kN sensitivity probe on Ø20 at 210 mm exposes the defect.
The X face demand of 677.344 kN·m/m exceeds the actual 669.783 capacity.
Pitch alone had implied 683.056. The original detailing rejection remains
visible. This probe never enters the F2 selection.

The [independent calculation](../../docs/verification/check_g1_d13a_reference.py)
counts bars from the centre, sums cut lengths and integrates net pressure
on both sides of X and Y. It reuses the D12E external punching cut and joint
targets because the finalists keep the same effective depths. U0 governs
both X faces and full punching. S+ and S− govern gross service pressure.
The search requires shear to fit even at the lowest Table 19 row. The
eccentric normal-pressure diagnostic stays on HOLD. Its replacement for
selection is the balanced full connection cut. Every application still
needs its own bar continuity, resistance and analysis evidence.

See [IS 456:2000 §§26, 31.6, 34, 38 and 40](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=78),
[Table 19](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=86)
and [IIT Kharagpur Lesson 28](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m11l28.pdf#page=21).
Software comparisons use 1e-7 absolute in the named units plus 1e-9 relative.
Counts, identities, verdicts and rankings must match exactly.

`SELECTED` is conditional on the synthetic connection evidence. A stale
source is `BLOCKED`. Missing resistance returns `HOLD`. If all options
fail, `NO_FEASIBLE` has no winner. Inspect per-candidate failures and
holds together. The example rebuilds every finalist from the retained
original and replays the direct pad and connection reviews.
**Foundation and building remain on HOLD.**

### D13B Concurrent actions on both L1-X-2 spans

With the 0.34.0 package, run the [two-span example](g1_reference/concurrent_beams.py)
and its [independent comparator](../../docs/verification/check_g1_d13b_reference.py).

```bash
./scripts/python_runtime.sh Python/examples/g1_reference/concurrent_beams.py > /tmp/d13b.json
./scripts/python_runtime.sh docs/verification/check_g1_d13b_reference.py /tmp/d13b.json
```

`review_concurrent_beams_v1` replays the signed D13 frame from pinned input
bytes. Supply the review digests separately. A new schedule binds the two
ordered spans and a single through cage to one exact analysis. Each revision
has six selectors, two members and three cuts per member. Each row carries
the original step, station side and concurrent `[P,V2,V3,T,M2,M3]` in kN
and kN·m. The interior cut sets V2 to zero by equilibrium. V3, T and M2
remain in the row. The original 36 D08 cut IDs link to R1 B1 only.

Local 1 runs from i to j, local 2 points up and local 3 is their cross
product. Section depth runs down, width increases along −3. Compression
is positive. The moments compressing the top and left edges are −M3 and
+M2 respectively. The static trial uses a 300 × 550 mm unflanged M25
rectangle, Fe500 straight bars and closed two-legged Fe415 Ø10 links
at 150 mm. D10 supplies both matching X end schedules. B1 uses three
Ø20 and B2 four Ø16 bars per face. Link closure, the same links on B2,
a 40 mm end cover and reuse on R2 are explicit synthetic assumptions.
The D10 J1 conflict and J2 nominal clearance describe those geometry
trials only. No R2 joint acceptance carries over.

| Maximum across the sampled ultimate cuts | R1 B1 | R1 B2 | R2 B1 | R2 B2 |
|---|---:|---:|---:|---:|
| Fixed-P biaxial demand / resistance | 47.74% | 55.91% | 48.39% | 56.68% |
| Shared link demand / provided | 66.16% | 66.16% | 66.48% | 66.48% |

- **Section equilibrium.** Solve the signed moment ray at the actual P
  using the integrated [IS 456 Fig 21 and 23 laws](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=81)
  with concrete displaced by each bar. Check the extreme tension strain.
  Keep the established beam calculation at zero P. For B1 the rounded
  0.36 and 0.42 block gives 188.160 kN·m and the integrated curve gives
  188.241. Each has its own target. The analysis uses no column minimum
  eccentricity or column code interaction exponent.
- **Simultaneous shear and torque.** Keep the original plane. Also probe
  [§41](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=88)
  equivalent bending on each applicable face at unchanged P and M2.
  Charge torque once on the major plane. Add the minor shear demand to
  the same link budget with zero concrete credit. Screen summed nominal
  shear stresses, spacing and minimum links. Separately superpose direct
  shear and [closed-cell circulation](https://ae.iitm.ac.in/~nidish/courses/as3020/files/f25/as3020_mod5_v7.pdf#page=53)
  on the corner-bar rectangle. Recover both shears and torque from the
  signed wall flows. This is an equilibrium experiment. The additive
  screens and single-cell idealization have no combined IS acceptance.
- **Service.** Solve cracked elastic equilibrium with Ec 25,000 and Es
  200,000 MPa. The example screens concrete compression and absolute bar
  stresses against synthetic limits of 11.25 and 300 MPa respectively.
  Cracking, deflection, twist and long-term behaviour remain open.
- **Detailing.** The centred 450 mm exterior supports give 410 mm straight
  reach from each exterior face. Full tension development needs 970.982 mm
  for B1 or 776.786 mm for B2. Both straight trials fail at A2 and C2.
  Actual anchorage needs verified stress, path and confinement evidence.
  R2 explicitly designs for every nonzero torque. Both two-row trials
  lack additional side bars for that [§26.5.1.7 detailing case](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=61).
  The treatment of equilibrium versus compatibility torque needs review.

The comparator starts at the other member end, integrates piecewise strips
and solves the strain gradients by Newton iteration. The implementation
uses clipped polygons, axial bisection and angular intersections. Software
tolerances are 1e-8 for actions, 1e-10 for strain and 1e-6 otherwise in the
reported units, plus 1e-9 relative. Printed values are for reading only.
Overloads, sign reversal, compression, a shared link shortfall and a missing
moment direction exercise failure and unsupported outcomes. The three cuts
per span do not establish a continuous envelope. **Beam, joint and building
remain on HOLD. No reinforcement is ranked.**

### D13C Connected beam and slab trials

**SE9B correction.** The archived straight-leg result was 2 mm clear.
The current connected check includes both hands of each cross-tie hook.
The two reopened options fail at B2. See [the independent witnesses](#se9b--joint-routes-and-column-terminations).

Run the [connected beam example](g1_reference/connected_beams.py) with the
matching 0.34.0 library. The [reference](../../docs/verification/check_g1_d13c_reference.py)
uses far-end cuts, independent strain integration and the earlier D09 column
calculations. It does not import the example or the library.

```bash
./scripts/python_runtime.sh Python/examples/g1_reference/connected_beams.py > /tmp/d13c.json
./scripts/python_runtime.sh docs/verification/check_g1_d13c_reference.py /tmp/d13c.json
```

The original D13B Ø16 straight path provides 410 mm at each exterior
against 776.786 mm for full tensile development. The new ordinary synthetic
trial retains four Ø16 bars on each face. It bends the upper row up and the
lower row down inside explicit mirrored column fixtures at A2 and C2. The
[anchorage checks](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=56)
use M25, deformed Fe500 and 435 MPa steel stress.

| Per exterior | Nominal trial |
|---|---|
| Return geometry | 360 mm reach, 260 mm inner radius, 268 mm centreline radius and 700 mm vertical tail |
| Bond | 92 + 700 − 10 = 782 mm straight after the cut allowance. Additional 128 mm bend value reported separately |
| Bearing | 21.025 MPa against 23.864 MPa using 56 mm for the spacing or cover term |
| Restraint | 494.759 kN per four-bar row at the turn against a synthetic 500 kN simultaneous per-row rating |
| Main cut | 11,975.947 mm including two arcs, counted once across both spans |

A missing restraint rating gives HOLD. A deficient path or insufficient
restraint fails. The 500 kN fixture rating is an explicit test input.
The check does not establish this resistance from the column ties.

**B3 through J3.** Each side gets two straight Ø8 bars at depths 175 and
375 mm. All twelve X bars must match across the joint and match the
section under analysis. The four additional bars provide 201.06 mm²
against 165 mm² with a maximum 200 mm centre spacing. Net straight reach
is 400 mm against 388.39 mm. Each clear span gets 31 closed Ø10 Fe415
links at 150 mm with 135° ends and 100 mm extensions. See
[§26.5.1.7](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=61)
and [§41](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=88).
The B2 geometry check includes both Y beams and both B2 column segments.
The minimum longitudinal gap is 16 mm. Nominal tie-leg clearance reaches
only 2 mm. Actual closure shapes, tolerances, congestion, confinement,
joint transfer and construction approval remain unresolved.

The [optional release experiment](../../docs/verification/check_g1_d13c_torsion.py)
requires the D03 OpenSees and PyNite dependencies. Both models redistribute
torque after removing torsional stiffness only from the two L1-X-2 spans.
This identifies compatibility in this linear model. Every original
concurrent action remains in the design trial. Recheck the revised cage
on each D13 cut. Never substitute released forces or infer foundation
torsion capacity from this experiment.

**Connected options.** The A1 trial retains D13's simply supported Y
strip under the same gross loads and stiffness. Count the actual bars over
5 m, test the positive row at the X2 crossing and use the largest edge or
half-pitch distance for the immediate crack screen. A synthetic 500 mm
extension is available beyond the far face. The distribution row is Ø8
at 200 mm. The calculations use a 4 m UDL, 150 mm M25 slab, Ec 25,000 MPa,
20 mm cover, mild exposure and no tension stiffening. The instantaneous
L/250 comparison leaves no allowance for future deformation.

| Starting option | Ø10 Y bars | Positive capacity at 24 kN·m/m demand | Immediate deflection | Crack screen | Nominal crossing gap |
|---|---:|---:|---:|---:|---:|
| P1/J2/C2 | 33 | 25.81 kN·m/m | 14.12 mm | 0.232 mm | 5.0 mm |
| P3/J2/C2 | 40 | 30.68 kN·m/m | 12.41 mm | 0.154 mm | 2.5 mm |

Both options use the same revised B3/J3 trial. Ten other starting
combinations retain P2 flexure, J1 interference or C1 cage failures.
The comparator checks 72 beam cuts and 48 column cuts including service
and ultimate rows. Numerical absolute tolerances are 1e−8 for input
actions, 1e−10 for strain and 1e−6 otherwise, plus 1e−9 relative.
Status, identity and membership comparisons are exact.

Only R1 replays the synthetic F2 connection. R2 column and base torque,
four-edge slab action, other edges, long-term service and coupled member
resistance remain open. No mass or stiffness change has been analysed
for the new steel. Reanalyse if the design assumptions change.
**Both revised alternatives fail the hook check. The building stays on HOLD.**

### Engineering review after D13C

Eight calculation reviews used the unchanged synthetic cases at `f4523b8d`.
They identify decisions that affect design. The checks below have no effect
on the frozen comparison, the public package or the D13D pause.

**SE1 · Load path.** An independent 3D elastic stiffness assembly with
consistent member loads reproduced 42 members × 12 end components × six
selectors in each revision. The largest absolute difference from the
[R1](../../docs/verification/g1-d03/actions.json) and
[R2](../../docs/verification/g1-d13/actions.json) exports was below
6 × 10⁻¹¹ in kN or kN·m. Both frame solvers and this calculation share
the same gross properties and support assumptions.

As a sensitivity, change only the L1 panels to a four-edge 45° tributary
split under [IS 456 §24.5](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=54).
Each 5 m × 4 m panel still contributes 160 kN at service. The two 5 m edges
receive 48 kN each and the two 4 m edges receive 32 kN each. Apply the
trapezoids and triangles at their actual positions. Leave the roof slot,
stair bearings and frame stiffness unchanged. At U0 the B2 hogging moment
on L1-Y-B-12 rises from 1.136 to 33.524 kN·m. The adjacent X-AB face
falls from 89.232 to 70.304 kN·m. Choosing the actual support model requires
edge continuity and stiffness evidence. The trial alone cannot choose it.

**SE2 · Slab service.** Use the D13C Y strip with the R1 synthetic L1
split of 5 kPa permanent and 3 kPa variable, M25, d = 125 mm, no compression
steel, loading at 28 days, ultimate creep coefficient 1.6 and shrinkage
strain 0.0003. Use 33 or 40 Ø10 bars over 5 m. With the same 4 m simple
span, the permanent and total service moments are 10 and 16 kN·m/m.
Only the latter exceeds the 13.125 kN·m/m cracking moment.

| Grid | Immediate (mm) | Creep (mm) | Shrinkage (mm) | Final (mm) | L/250 |
|---|---:|---:|---:|---:|---|
| P1 | 14.122 | 3.793 | 1.855 | 19.770 | FAIL |
| P3 | 12.413 | 3.793 | 2.042 | 18.248 | FAIL |

The 16 mm limit concerns final deflection under
[§23.2](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=50).
Independent [Annex C](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=101)
calculations and the development wheel agreed. For a separate non-integral
simple support under [§22.2(a)](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=47),
3,700 + 125 = 3,825 mm. Recomputing loads and stiffness gives 15.619 and
14.546 mm against 15.300 mm. The result for P3 changes. Neither trial
establishes a monolithic slab, construction history or post-finish response.

**SE3 · Connected cage.** The [D13C path check](../structural_lib/codes/is456/beam/connected_detail.py)
and its comparator both omit hook tails from the straight-leg gap. Construct
the C2 YT hooks in the plane of each tie. The 12 mm inner radius and Ø8
give a 16 mm centreline radius. A 135° bend followed by a 48 mm tangent
crosses x = ±34 mm at 32.083 mm along the tail, inside the B2 joint.
Mirroring the hook exchanges the two inner Ø16 Y bars.

| Hoop depth + YT offset (mm) | Beam bar depth (mm) | Clear gap (mm) |
|---|---:|---:|
| 64 + 24 = 88 | 90 | 2 − 4 − 8 = −10 |
| 430 + 24 = 454 | 460 | 6 − 4 − 8 = −6 |

Both **planar trials fail**. No fabricated shape is supplied. The two
options share this cage. Bar continuity, area and the original 2 mm
straight-leg gap cannot demonstrate fit. The exterior 500 kN restraint
remains a synthetic input. At U0 the R2 L1-Y-B-12 torque magnitude is
1.476 kN·m against 0.022 kN·m at most on L1-X-2. Review the Y members,
both column torques and joint transfer explicitly.

**SE4 · Original F2 only.** Integration over the four exterior strips
reproduces the R1 U0 X and Y face moments of 51.761 and 49.751 kN·m/m
and one-way shear of 12.418 and 12.099 kN/m. The central cut gives
421.160 kN and 0.063690 MPa. The 28.185 sliding factor is for the
specified reduced normal force at zero torque. Scaling the lateral
force and overturning moments together while holding that normal force
fixed exhausts the assumed uniform traction at 7.035 times the reference
load. The linear plane reaches zero pressure at 9.374 times. These are
limits of the assumed load distribution. Site resistance, settlement and
R2 torque remain unresolved. See the [deferred restart](../../docs/planning/next-session-brief.md#deferred-d13d-restart).

#### SE5 · L1 supports, continuity and slab load distribution

**Retain R1 and R2 as prescribed one-way benchmarks.** The
[load assignment](../structural_lib/services/building_loads.py) applies
half of each Y strip to each X beam. This accounts for the pressure
exactly once. It does not establish that the four-edge floor behaves
that way. A1 has L1-X-1-AB and L1-X-2-AB on the south and north, and
L1-Y-A-12 and L1-Y-B-12 on the west and east. Bearing, rotational
restraint, continuity across B and 2, and resistance to corner lift
are separate decisions. No physical option is selected.

**Span and weight.** Use global X along AB and Y along 12. With centred
300 mm beams the Y/X grid is 4,000/5,000 mm and the clear distances are
3,700/4,700 mm. At trial depths 125/116 mm the narrow-support continuous
or non-integral simple rule gives 3,825/4,816 mm. Keep centre distances
in the continuous frame. Recheck depths for the actual layers and top
bars under [IS 456 §22.2](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=47).
The existing distribution bars have no verified X main-steel role.
The 8 kPa service pressure acts over 20 m². Using 3.825 m for the loaded
width would lose 7 kN per panel. An owner swap between two load rows can
preserve 640 kN and both global first moments. Check each source, receiving
member, interval and intensity as well as equilibrium.

**One-way control.** For two 4 m spans with simple outer bearings, 8 kPa
on both and a 1 m strip, closed-form equilibrium and direct stiffness
agree. Releasing the middle support rotation between spans gives
16/32/16 kN/m and 16 kN·m/m sagging. Keeping the strip continuous gives
12/40/12 kN/m, −16 over line 2 and +9 at 1.5 m from either end.
Loading just the first span gives a −2 kN/m far reaction. A bearing
without hold-down would require a new solution. The [§22.5 coefficient
route](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=48)
requires at least three spans. The one-way API also rejects this panel's
1.259 ratio. Keep the two-edge trial separate from that API.

**Four-edge controls.** For an isotropic 150 mm plate, E = 25 GPa,
ν = 0.2, use the same 8 kPa and grid distances. Compare a
[Navier series](https://pkel015.connect.amazon.auckland.ac.nz/SolidMechanicsBooks/Part_II/06_PlateTheory/06_PlateTheory_Complete.pdf#page=42)
with conforming bicubic plate elements. With simple outer edges and
corners held, a single bay gives 1.685 mm and +5.716/+8.033 kN·m/m
at its centre (global X/Y). The roughly 11.4 kN downward reaction
at **each** corner matters for equilibrium. With slopes continuous
over both rigid internal support lines, the four-panel series gives
0.860 mm, +3.519/+5.072 at A1 centre and −9.517/−11.256 at the
midpoints of B/2. The two solutions agree within 0.10% at the centres
and 0.24% at the continuous supports. These are gross elastic trials.

**Design coefficients have a different purpose.** The D13C development
wheel reproduced the four signed values in [IIT Kharagpur Lesson 19,
Problem 8.2](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m8l19.pdf#page=16)
within 0.004 kN·m/m. For A1 use local x = global Y and local y = global X.
At 12 kPa and the trial effective spans, [Annex D](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=103)
Table 26 case 4 gives Y −11.053/+8.315 and X −8.252/+6.145 kN·m/m.
This assumes restrained corners, discontinuous edges 1 and A and
continuous edges 2 and B. Verify developed Y top bars over 2, X top
bars over B, and full/half/half/no corner torsion provision at A1/B1/A2/B2
for this hypothesis. Table 27 with all edges simple and corners free to
lift instead gives positive Y/X 15.681/9.944. Neither set specifies
the reactions on a moving beam.

**Connected comparison.** Replace only the L1 slab representation in
the R2 gravity model. Keep the roof, wall, stair, columns and other beam
loads. Each row below transfers 640 kN at service. Values are **U0 beam
moments in kN·m at the B2 faces**, positive hogging, equal to 1.5 times
the S0 results in these linear trials.

| L1 model | X-2-AB | X-2-BC | Y-B-12 | Y-B-23 |
|---|---:|---:|---:|---:|
| Supplied simple Y strips | 89.232 | 87.962 | 1.136 | 0.882 |
| Continuous Y strip reactions on fixed lines | 110.158 | 108.887 | −0.428 | −0.682 |
| Four-edge tributary areas | 70.304 | 69.033 | 33.524 | 33.271 |
| Continuous plate on moving beams | 67.829 | 65.661 | 38.763 | 38.551 |

The first three trials prescribe beam loads. The fourth removes the
strips and couples vertical motion and rotations to the gross frame,
without offsets or membrane action. The S0 midpoints on X-2-AB and
Y-B-12 move down 0.714 and 0.431 mm. A1 centre moves 1.377 mm.
Reapplying the recovered forces and couples to the bare frame reproduces
the bending diagrams within 3 × 10⁻⁸ kN·m. This checks transfer within
the model. The coupled solution has no independent full-building
qualification. Keep cracked stiffness, overlap of concrete volumes,
support details, loading history, reinforcement and physical acceptance
on HOLD. Do not mix actions from different rows at B2.

#### SE6 · Staged slab deflection

**Preserve the P1 and P3 failures.** A final check alone can hide damage
after the installation of partitions or finishes. Compare movement from
the as-cast support line with L/250. For each vulnerable installation,
compare subsequent movement at the same stations with the smaller of
L/350 and 20 mm. Retain the actual dates and any earlier peaks. These
[IS 456 §23.2](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=50)
limits address different intervals. Immediate deflection is a component.

Use the SE2 one-metre simple Y strip, 33 or 40 Ø10 bars over 5 m,
150 mm slab, d = 125 mm, M25, zero compression steel and zero thermal
movement. Assume all permanent load at 28 days, 5 kPa sustained, 3 kPa
transient, ultimate creep coefficient 1.6 and adverse shrinkage strain
0.0003. This is a synthetic R1 split. R2 specifies combined pressure.
The early scenario attaches sensitive items immediately after the
permanent load. The late trial assumes 60% of ultimate creep and 70%
of shrinkage have already occurred at attachment, before transient
loading. These fractions are supplied assumptions.

| Fixed seats, mm | Immediate at 8 kPa | Added creep | Shrinkage | Final / limit | After early / late attachment | Post limit |
|---|---:|---:|---:|---:|---:|---:|
| P1, 4,000 | 14.122 | 3.793 | 1.855 | 19.770 / 16.000 | 17.399 / 13.826 | 11.429 |
| P3, 4,000 | 12.413 | 3.793 | 2.042 | 18.248 / 16.000 | 15.877 / 12.172 | 11.429 |
| P1, 3,825 | 10.752 | 3.171 | 1.696 | 15.619 / 15.300 | 13.637 / 10.547 | 10.929 |
| P3, 3,825 | 9.507 | 3.171 | 1.867 | 14.546 / 15.300 | 12.564 / 9.354 | 10.929 |

Only the separate shorter P3 trial passes the final limit. It **fails**
after early attachment. A later finish cannot clear an earlier partition.
At 7 days first loading the same short P3 final rises to 15.735 mm.
With 7 of the 8 kPa sustained at 28 days it also fails. Neither a
shorter effective span nor later installation is established for the floor.

**Cracking and creep.** The 13.125 kN·m/m cracking moment separates
the 5 and 8 kPa states in both geometries. The 4 m P1 immediate change
from 5 to 8 kPa is 11.752 mm. Analysing 3 kPa alone gives 1.422 mm
and misses the stiffness change. Evaluate sustained movement again
with the effective modulus and subtract the initial sustained response
under [Annex C](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=101).
For P3 at 4 m and 7 kPa sustained this gives 4.935 mm added creep.
Four of twelve sustained-load trials exceed the default stress range
and remain on HOLD. Unloading after early cracking requires a recovery
model or measured history.

**Movement.** At x = 2.5 m the two X beams bounding A1 in the **simple
strip** R2 model move down 1.036 and 0.834 mm at 8 kPa. Relative to
the moving chord the 4 m P3 immediate result is 12.413 mm. Relative
to the as-cast supports its peak is 13.348 mm. This trial has no beam
creep. With separate imposed movements of 0 and 2 mm at the 3,825 mm
seats, P3 reaches 15.560 mm against 15.300 even though the chord
calculation still gives 14.546. A continuous strip also redistributes
moment. A 1 mm middle settlement changes the two-span gross support
moment from −16.000 to −14.682 kN·m/m at 8/8 kPa. Both exceed the
cracking moment in magnitude. Negative steel, restraint and a compatible
two-way cracked model are unresolved.

**Evidence boundary.** Closed-form fields and a separate numerical
section and beam calculation agreed within 0.000002 mm for the 26
staged trials. The D13C development wheel reproduced the supported
[Annex C components](../structural_lib/codes/is456/beam/serviceability.py).
The [F09 source check](../../docs/planning/engineering-verification.md#f09-results)
preserves signed changes and holds unresolved recovery. The
[direct strip workflow](../../docs/cookbook/python/slab-direct-service.md)
checks an earlier partition and finishes separately and includes
prescribed support movements. The as-cast peak and the chord-relative
peak have separate fields.
The [IIT Kharagpur example](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m7l17.pdf#page=10)
gave 21.115 mm versus the printed 21.116 mm using the lesson's T-beam
inertias. Its second arithmetic check supplies no measured installation
datum for this slab. No model, reinforcement option or physical building
is accepted. D13D remains on HOLD.

#### SE7 · B2 reinforcement paths and placement

**Reject the planar C2 trial. SE9B carries the failures into both alternatives.** SE3's two
hook conflicts survive full bends, both ends and both hands. The
[straight-leg calculation](../structural_lib/codes/is456/beam/connected_detail.py)
and the original D13C comparator checked a smaller set of surfaces. Replaying the
development wheel reproduced the 2 mm straight gap and the joint HOLD.
Its link check also uses declared closure, stations and tail data. Neither
result proves a fabricated cage fits.

**Reconstruct the joint.** In each [D13C input](g1_reference/connected_beams.py)
use the J3-C2 schedules at the j ends of AB, B-12 and B0–L1 and the i ends
of BC, B-23 and L1–RF. Pair 56 matching ends into 12 X paths (including
four side bars), eight Y paths and eight column paths. Use millimetres
from the joint centre in plan, depth down from beam top. Sweep the actual
radii along finite lines and circular arcs. Subtract both bar radii from
the shortest axis distance. Check against closed-form crossings before
interpreting the sign. The independent calculation used chord sagitta
at most 0.00025 mm and a comparison tolerance of 0.002 mm.

| Check | Result in mm | Meaning |
|---|---:|---|
| 378 unique longitudinal pairs | 52 parallel, 24 X–Y, 16 beam–column | Straight paths clear. Side bars included. |
| 29 hoop sets with XT +12 and YT +24 | −10 upper, −6 lower | Four conflicts per chosen YT hand. Turning the hook exchanges inner bars. |
| Ø8 hoop and Ø10 link with two 135° ends sharing a corner in one plane | −8 and −10 | Deliberately impossible closure. A trial step of 10 or 12 leaves only 2. |
| Ø10 link around original outside Ø16 bars, inside radius 20 | −4.971 | All four corners in the assumed X and Y profiles. |
| Original 2 gap, parts moving 1 each towards contact | 0 | At 2 each the gap becomes −2. A common translation preserves the gap. |

**Conditional shapes.** Check 31 scheduled X stations per span. The 24
Y stations per span, link radii, closure corners and offsets are trials.
Use link centres at ±115 and depths 37/513 for X and 77/473 for Y.
At a corner the radius to the link axis is 25. The original bar is
12 mm off the bend centre in each direction, so the gap is
25 − √(12² + 12²) − 5 − 8. Moving the outside bars from ±102 to ±95
and all Ø16 rows 3 mm towards mid-depth gives +1.704. Moving a bar
2 mm back towards both faces gives −1.038. The nominal 40 mm column
cover and the 2 mm restraint inset already sit at their respective limits.

**Why changing tie levels alone can fail.** Use those moved bars, the
same XT/YT offsets and a west-panel Ø10 bar crossing the core at depth
125 (P1 x = −130 or P3 x = −62.5). Let h be hoop depth. The open
intervals below each cause penetration. A tie set must avoid their union.

| Intersecting paths | Excluded h in mm |
|---|---|
| XT tail and H against upper X at 53 | (29, 53) and (41, 65) |
| YT tail, XT and H against upper Y at 93 | (57, 81), (69, 93) and (81, 105) |
| XT and H against slab steel at 125 | (104, 122) and (116, 134) |

The union (29, 134) requires a jump of at least 105 mm even allowing
contact. The supplied schedule limits pitch to 100. At h = 107 the XT
at 119 overlaps each slab option by 3 mm. At h = 94 the hoop overlaps
the Y bars by 11 mm. This proof depends on the shifted rows and slab
extension. The original rows leave a narrow 102–104 window on these
checks alone. Requiring 2 mm relative reserve closes that window too.

**Before selection.** A 48 mm straight tail meets the 135° six-diameter
anchorage screen for Ø8 in [IS 456 §26.2.2.4(b)](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=56).
The eight-diameter detailing check in [IS 2502 §3.8](https://law.resource.org/pub/in/bis/S03/is.2502.1963.pdf#page=10)
would require 64. Reconcile the [steel scope](https://law.resource.org/pub/in/bis/S03/is.2502.1963.pdf#page=8)
and applicable fabrication specification. Both lengths cross the Y bar
at 32.083. The placement probes are sensitivities. Apply the project
rules for [fixing and cover](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=39),
[clear spacing](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=58)
and [restraint](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=62)
separately. Obtain both beam link schedules, actual bend shapes, tolerances,
bar supports, splices and a workable threading, tying and concreting
sequence. Recheck effective depths, strength, torsion, anchorage and
confinement together. Preserve SE6 failures and the D13D pause.

#### SE8 · Signed torque transfer at B2

**The revised actions balance. Both Y beams and the joint remain on HOLD.**
An independent elastic frame solution used end flexibility, rotations
relative to the chord and exact integrals of the line loads. These results
were frozen before comparison with [R1](../../docs/verification/g1-d03/actions.json),
[R2](../../docs/verification/g1-d13/actions.json) and the D13C wheel.
The 72 Y records (two revisions, six selectors, two spans and three cuts)
agree within 3 × 10⁻¹⁰ kN or kN·m. Preserve the step, station, cut side,
load factors and all six actions together.

**Read the signs first.** In L1-Y-B-12 and L1-Y-B-23 the local axes are
+Y, +Z, +X. P is positive in compression. V2 is vertical and M3 is
negative in sagging. Move the i-end actions and intervening loads to
the left cut, including each force lever arm. Independently recover the
same cut from the other end. The R2 U0 values below use column faces
250 mm from the joint axes.

| Span at B2 | From i (mm) | P (kN) | V2 (kN) | V3 (kN) | T (kN·m) | M2 (kN·m) | M3 (kN·m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| B-12 j face | 3750 | −2.669420 | −6.577432 | +0.109269 | −1.475548 | +0.189110 | +1.135595 |
| B-23 i face | 250 | −2.656985 | +6.422005 | +0.011855 | −0.025759 | −0.007343 | +0.882182 |

**Follow the torque into the node.** The j arm applies its left-cut
action and the i arm the opposite action. Account for the loads inside
each face and all r × F terms. The table gives unrounded-input results
displayed to six decimals. Only the component about each member's own
axis is torsion. Summing six local torques as scalars has no physical meaning.

| Member acting on B2, R2 U0 | Global Mx (kN·m) | Global My (kN·m) | Global Mz (kN·m) |
|---|---:|---:|---:|
| L1-X-2-AB j | +0.000645 | −118.818905 | −0.101796 |
| L1-X-2-BC i | −0.021893 | +117.450825 | −0.087540 |
| L1-Y-B-12 j | +2.920578 | −1.475548 | +0.216427 |
| L1-Y-B-23 i | −2.628308 | +0.025759 | +0.010306 |
| C-B2-B0-L1 j | −0.213359 | −0.315495 | −0.068427 |
| C-B2-L1-RF i | −0.057664 | +3.133363 | +0.031030 |

About global Y the Y arms supply −1.449789, X bending −1.368079 and column
bending +2.817869 kN·m. The 27 kN downward point load at B2 closes vertical
equilibrium. R1 Y torsion is zero in all six cases. The R2 B-12 U0 torque
comes principally from the stair reaction on L1-X-1-AB (−1.397220),
with the roof slot (−0.074771) and wall (−0.003557). The symmetric
parapets contribute zero. These terms follow from virtual work in the
specified frame.

**Changing restraint changes the answer.** Reducing GJ to 10% on these
two spans alone changes B-12 torque to −0.153737 kN·m and reverses the
small B-23 value. Suppressing GJ on the pair and resolving changes the
X pair's My to −2.01935 kN·m. The coupled SE5 floor also applies nodal
couples along the Y beams. Its torque varies by station. Before invoking
redistribution under [IS 456 §41.1](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=87),
establish equilibrium with the changed stiffness and the actual load
eccentricities, restraint and cracking provisions.

**Design implications.** For B-12 at B2, U0 gives Ve = 14.447 kN and
Mt = 2.459 kN·m. Under the explicit torsion trial, the [§41.4.2](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=88)
comparison includes the opposite face because Mt exceeds |M3| here. Retain signed P and M2 on both probes. Check §41.3.2 separately before
inferring a requirement for specific torsion reinforcement. No general six-action
strength interaction has been established. The original Y schedule has
no side bars for the [§26.5.1.7](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=61)
detail. The assumed Ø10 Fe415 links and four extra Ø8 side bars clear
that screen. The planar SE7 hooks still clash. A catalogue alternative
with Ø12 at depths 94 and 456, inner x = ±28, also clashes by 4 and 8 mm.
The exterior 460 mm straight length falls short of 776.8 mm for Ø16 and
582.6 mm for Ø12 under the full-stress trial. Keep the fits, anchorage,
joint capacity, service checks and the building on HOLD.

#### SE8 · Results requiring a separate repair

**Historical controls from the SE8 baseline.** Recheck affected stirrup
results before use. See the [SE8A source repair](#se8a--one-stirrup-selection-for-shear-and-torsion).
A separate in-process beam API comparison used b = 300, D = 500, d = 450 mm,
M25, Fe500, Mu = 195 kN·m, Vu = 210 kN and Tu = 0.5 kN·m with two Ø8 legs.
The [output projection](../structural_lib/services/beam_api.py) replaces
the 125 mm shear result with 150 mm from torsion. Using τc = 0.614345 MPa,
the physical link area and the [§40.4 shear limit](https://www.cracindia.in/admin/uploads/IS-456.pdf#page=86)
of 415 MPa, the displayed spacing gives 82.937 + 108.890 = 191.827 kN.
The endpoint returned success. Check both demands against the same
provided link. This finding concerns the ordinary design route. The
[concurrent section](../structural_lib/codes/is456/beam/concurrent.py)
uses an explicit Fe415 trial.

**A smaller pitch alone is insufficient.** The same API with M25,
Fe415, 120 kN·m, 130 kN, zero torque and Ø6 links gives d = 452 mm.
The shear calculation uses 100 mm². Two Ø6 legs have only 56.549 mm².
At the returned 275 mm pitch the displayed 130.286 kN becomes 104.500 kN
with that physical area. Resolve diameter, number of legs and grade
before calculating either demand. Recheck the actual reinforcement and
retain a failure if the offered pitches cannot satisfy it.

Also preserve the failed L/d = 8000/350 check. A stale 450 mm depth
or a null row override can let the job pass. Reconcile crack-limit and
strain policies across the typed and compatibility paths. The cracked
section iteration can stall on its first step in axial tension. Alternate
initialisation recovered the four R2 service stalls on the original B
line in an isolated experiment. The original results retain HOLD.
See [SE8C](#se8c--signed-cracked-section-equilibrium) for the source repair.
These findings set the [next work](../../docs/planning/next-session-brief.md#next-work).
D13D remains paused.

#### SE8A · One stirrup selection for shear and torsion

**Available in 0.34.0.** The design uses the number of active legs times
πφ²/4. Physical diameter and leg count must agree with any explicit area.
The area-only interface remains available when there is no link geometry.
For shear and minimum steel the credited strength is at most 415 N/mm²
under [§40.4](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=86)
and [§26.5.1.6](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=61).
The [§41.4.3](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=88)
closed hoop calculation uses the supplied stirrup grade, corner-bar
distances and full Vu. Check the same hoop against Ve, minimum steel and
the separate spacing limits based on the stirrup centreline. Use only the
specified nonnegative action magnitudes on this route. Retain signed
actions in the concurrent review.

For the 300 × 500 mm M25 controls, use 32 mm clear cover and Ø20 corner
bars. The following capacities use the continuing tension steel assumed
by the calculation. A physical layout still needs its own verification.

| Link and grade | Mu (kN·m) | Vu (kN) | Tu (kN·m) | d (mm) | Verified pitch (mm) | Shear resistance (kN) |
|---|---:|---:|---:|---:|---:|---:|
| 2Ø8 Fe500 | 195 | 210 | 0.5 | 450 | 125 | 213.605 |
| 2Ø6 Fe415 | 120 | 130 | 0 | 452 | 150 | 132.465 |
| 2Ø6 Fe500 | 195 | 250 | 5 | 452 | none | unavailable |

The first case requires 0.798474 mm²/mm. The shear ceiling of 125.904 mm
governs over the torsion ceiling of 151.691 mm. At 125 mm the provided rate
is 0.804248 mm²/mm and Ve is 212.667 kN. The second case uses 56.549 mm².
In the third case no catalogue pitch from 75 through 300 mm in 25 mm steps
works. This range is the library's practical selection policy. A failed
selection cannot generate an accepted schedule. A larger diameter would
change d and the corner distances and requires a fresh calculation.

[Python controls](../tests/integration/test_beam_primary_route_torsion.py)
and [transport checks](../../fastapi_app/tests/test_beam_transport_parity.py)
cover these cases, independent grades, active leg counts, geometry and
pitch boundaries. The independent 1,680-row study and 288 additional cases
check the physical pitch, resistance and verdict against direct enumeration.
No building, cage or installation approval follows. Keep D13D paused.

#### SE8B · One layout for every beam case

**Available in 0.34.0.** The [reproducible controls](../tests/integration/test_beam_case_verification.py)
use a 300 × 500 mm M25 section with d = 444 mm, five continuous Ø16 bars
and two-legged Ø8 Fe500 links. M carries 150 kN·m and 60 kN. V carries
45 kN·m and the shear below. Each pair applies to all three zones because
this input has no station information. Reversing the rows gives the same
decision. This route takes nonnegative M and V only.

| V shear (kN) | Proposed pitches (mm) | Lowest Table 19 plus link resistance (kN) | Schedule |
|---|---|---:|---|
| 120 | 150 / 200 / 150 | 156.679 | Available |
| 200 | 150 / 200 / 150 | 156.679 | Blocked |
| 200 | 100 / 100 / 100 | 237.258 | Available |
| 300 | 75 / 75 / 75 | 290.977 | Blocked |

The bending case proposes bars. The combined verdict and
`detailing.case_checks` govern the schedule. Recompute saved designs before
issuing quantities. For the 240 kN single-case control, the saved pitch
must remain 75 mm. Replacing its shear output with a 60 kN result or
changing just the pitch invalidates reuse.

For the separate 8,000 mm span control with d = 350 mm, L/d is 22.857
against 20. The screen fails. A stale d = 450 mm or a null override
invalidates the request. This screen does not predict displacement.
For the 550 mm crack control, d = 502 mm, x = 150 mm, minimum
longitudinal cover = 40 mm and acr = √(48² + 48²) − 8 mm. At supplied
mean strain 0.0015 and service stress 280 N/mm², width is 0.245104 mm
against the moderate-exposure profile limit of 0.2 mm. A supplied
410 N/mm² exceeds the Fe500 applicability bound. See the
[Annex F basis](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=108)
and [HTTP controls](../../fastapi_app/tests/test_design_compliance.py).

Recheck member inputs and bar-dependent service evidence after changes.
Cost rankings based on required steel remain preliminary. The building
and D13D stay on HOLD.

#### SE8C · Signed cracked-section equilibrium

**Available in 0.34.0.** Recalculate affected service sections and regenerate
dependent reports. A previous numerical HOLD supplies no stress result.
Both beam and column routes use the [same solver](../structural_lib/codes/is456/column/service_section.py).
The model uses plane sections, compression-only elastic concrete and
discrete elastic bars with displaced concrete removed. Ec and Es are
25,000 and 200,000 N/mm² for these synthetic trials. The stress screens
of 11.25 and 300 N/mm² are trial inputs.

Starting at zero strain, every positive multiple of the first step has
the same compression region. Its internal resultants scale with the
step. If their dot product with the target in scaled coordinates is
negative, even an arbitrarily short step increases the residual norm.
The solver now uses [backtracking on total potential](https://web.stanford.edu/class/ee364a/lectures/unconstrained.pdf#page=12)
to select steps. The original force and moment tolerance still governs
convergence. A singular final stiffness leaves the section on HOLD.

Each study checks the same 24 R2 beams at the two faces and the
zero-shear cut under S0, S+ and S− at step 1. The
[frame reference](../../docs/verification/check_g1_d13_reference.py)
supplies signed left cuts. For each 300 × 550 mm layout the
[regression](../tests/integration/test_concurrent_beams.py) compares all
bar stresses and peak concrete stress against a separate numerical solve.
It reconstructs the returned strain plane from the corner bars and
[integrates strips](../../docs/verification/check_g1_d13b_reference.py)
to check compression-positive P, Mx = −M3 and My = M2. Absolute limits
are 10⁻⁷ kN, 10⁻⁷ kN·m and 10⁻⁶ N/mm² for stress.

| R2 reinforcement study | Previous stalls | Equilibrated after repair |
|---|---:|---:|
| Balanced layout | 12 / 216 | 216 / 216 |
| Three templates X1, X2 and Y4 | 13 / 216 | 216 / 216 |

The 12 common stops and the extra Y4 stop at S0, L1-Y-B-12, zero
shear account for the difference. Scaling all six actions at that cut
by 24 gives 314.86 N/mm² steel magnitude and 9.99 N/mm² concrete.
That section balances and fails the steel screen. Separate
[circular and singular controls](../tests/integration/test_column_service_section.py)
check the loss of concrete compression. An unresolved section must
preserve [independent anchorage failures](../tests/integration/test_connected_beams.py).

The wall flows remain a separate shear and torque check. Crack width,
deflection, simultaneous action resistance, both connected options and
the building stay on HOLD. D13D remains paused.

#### SE9 · Column and joint equilibrium

Available in 0.34.0. Recalculate earlier designs. The
[load audit](g1_reference/building_loads.py) retains upper-node weight
for R1 and R2. For a separately solved uniform-weight model, replace
column_top_kn with column_member_kn_m keyed by column and supply one
full-height line per column in the capture. Bind the new analysis ID,
load revision, source and digests. The [two-model test](../tests/integration/test_building_loads.py)
keeps the member-loaded model out of the nodal-only stack.

At R2 L1-B2 U0 the 248.744661 kN upper cut, 274.370575 kN X reactions,
15.249437 kN Y reactions and 27 kN direct weight close to 565.364673 kN
below. With uniform weight the lower segment has 565.364673 kN at its
base and 538.364673 kN at its top. Never add 27 kN again. In the regular
interior and exterior joint checks supply both independent cuts and both
load contributions, including explicit zeros. A missing or inconsistent
row cannot establish a strength pass.

[Regression cases](../tests/integration/test_column_equilibrium.py) exercise
the following [IS 456 length provisions](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=55)
and [biaxial checks](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=84).

- Physical length sets the general and free-end limits and minimum
  eccentricity. Effective length sets slenderness and additional moments.
  For 300 × 450 mm at L = 3,200 mm, fixed ends give 2,080 mm effective
  length and 21.4 mm minimum X eccentricity. At 1,880 kN and 5/40 kN·m,
  strip integration gives 1.035 and the interpolated screen gives 1.0352.
- Check each short-column moment pair separately. At 800 kN the independent
  two-face X capacity is 217.20 kN·m. A 120 kN·m interior station cannot
  clear a 300 kN·m end. The supplied-area method conservatively applies
  both minimums together. Positioned checks retain separate minimum cases.
- Use the same physical cage for strength and restraint. At 1,200 kN
  and 200/160 kN·m the C2 perimeter gives a 1.183 interaction ratio and
  1.120 by direct equilibrium. At 500 kN and 140/140 kN·m the values
  are 1.091 and 0.903. Keep the failed contour visible in both cases.

The B2 cages are trial arrangements. R2 has torsion at all 108 ultimate
column ends, and the actual restraint and full connection evidence remain
open. Six conditional L1 comparisons clear when only B1 and B3 change to
eight 22 mm bars. The minimum reserve factor is 1.0077 and 36 of 54 roof
comparisons remain flagged. Larger bars can invalidate both cross-tie
hooks. See SE9A for the updated roof study. D13D remains paused.

#### SE9A · Connected roof joint screens

With the 0.34.0 package, run the [two-level example](g1_reference/roof_joints.py)
with the matching R2 inputs and the 0.34.0 package. It calls
`structural_lib.design.is13920.joint.review_connected_joints_v1`.
Supply the independently retained scope, frame and trial digests. One
schedule owns all 12 two-span lines and nine column stacks. Rebuild it
when the section, reinforcement, members or force revision changes. The
optional `review_members=False` skips member calculations and reports
`NOT_EVALUATED`. It cannot qualify a design.

The example assumes two storeys, upper-node column weight and a fixed
linear elastic frame. Three gravity and signed lateral probes per design
use reverse one (4, 3, 0) kN roof vector. They do not separate dead and
imposed actions or supply independent earthquake effects. For each
mechanism, positive means sway along the positive axis, with negative
bending at the j end of the incoming beam. Reverse both faces together.
The two senses are evaluated for each combination and counted once
per node, plane and case if either is below one.

- Under IS 13920:2016 Cl. 7.2.1–7.2.1.3 and Amendment 1, a terminating
  roof has only the lower column. The roof waiver requires more than
  four storeys. The factored axial actions, section 7 decision and
  frame role must be established. All 27 upper-end compression samples
  are below 0.08 fck. The project basis is unresolved.
- The [independent ratios and controls](../tests/integration/test_connected_joints.py)
  preserve the J5 zero-beam-axial comparison and separately calculate
  actual concurrent strengths. Each baseline gives 36 of 54 flagged
  roof comparisons, 27 in X and nine in Y. Each direction also reports
  a conservative sensitivity using each leg's least strength and the
  largest intact beam sum across the probes and zero beam axial load.
  These extrema can come from different cases.
- For the 25 mm column trial at B2-X the envelope falls from 1.0641
  to 0.8917 when the four beam side bars are present. The `main12`
  trial reaches a minimum of 1.0464 across the roof and 1.6026 at L1.
  Adding 78.54 mm² of equivalent top steel at 35 mm on a negative
  roof face lowers the roof minimum to 0.9827. This strip is only a
  hierarchy sensitivity. Member checks use the rectangular beam alone.
- The 468 beam cuts cover faces, zero shear and interior load changes.
  Straight development is short at 24 distinct exterior faces. The
  local hoop trial does not verify routes or column termination.
  Torsion remains unresolved on all 108 ultimate column cuts. The
  complete seismic mechanism, restraint, slab, service and physical
  assembly evidence remain open. All seven schedules stay on HOLD.

#### SE9B · Joint routes and column terminations

Run the [example](g1_reference/joint_routes.py) from the matching 0.34.0 source tag.

```bash
./scripts/python_runtime.sh Python/examples/g1_reference/joint_routes.py
```

Use `structural_lib.design.is13920.joint.review_joint_routes_v1` with the
four packets and retained digests from `packets("main12")`. Set
`record_paths=True` for the coordinates behind each limiting pair. The
service reconstructs the signed frame once per schedule. Each local option
keeps the same member weights, sections, face bars, links and axial forces.
A change to those assumptions needs a fresh schedule and a new analysis
where loads or stiffness change. The service never selects an option.

**Coordinate convention.** The origin is the column axis at beam top.
Use global X, global Y and positive depth down in mm. Bar indices increase
along local −3. A single i arm enters from positive coordinates and a
single j arm from negative. Opposite arms share one continuous cage.
Exterior top bars turn down and bottom bars up. The fan rotates each
bend and its tail together. Side offsets use opposed tangent 20° turns
of radius 120 mm. Column corner bars may turn in X or Y. Mid-face bars
turn towards the centre. Each trial includes the first link 25 mm outside
each face and alternating 135° closures in and adjacent to the core.

**Isolated roof screen in mm.** These distances include straight column
stems. Check the actual terminations, ties, slab and insertion separately.

| Route | A2 and C2 | A1 | B1 | B2 |
|---|---:|---:|---:|---:|
| Original returns | −8 | −8 | 7.117 | 28 |
| X web shift +22 | 14 | 7.117 | 7.117 | 28 |
| X +28, Y −22 | 18 | 16 | 16 | 28 |
| Splayed X, X +39.9, Y −22 | 25.05 | 10.1 | 16 | 28 |

At A2 the unchanged vertical lanes need 403 mm within 396 mm. The
splay is a numerical sensitivity. The 25 mm longitudinal target is a
study preference. Deduct each path's chord sagitta and an independent
1 mm position allowance plus 0.25 mm radius overage per bar. For links
and ties add 1 mm station error each. Even before arc uncertainty the
25.05 mm gap falls to 22.55 mm. Intentional link contact uses a zero
overlap target. A negative upper bound proves a collision.

**Physical limits.** The first link corner gives 25 − 14√2 − 11 =
−5.799 mm. The D13C straight legs retained 2 mm nominal clearance.
At YT depths 88 and 454 mm, both hands cross the beam bars at 90
and 460 mm. Subtracting 12 mm in radii gives −10 and −6 mm.
The revised connected check rejects all twelve options.

The conditional [IS 13920:2016 §6.2.5](https://studylib.net/doc/27740870/is13920-2016)
trial counts one 90° allowance. For Ø12 it requires 582.589 + 120 − 96
= 606.589 mm straight after a 10 mm cut allowance. The arc gets no
second credit. Check [IS 456 §26.2](https://www.cracindia.in/admin/uploads/IS-456.pdf#page=56)
bearing separately if the bend lacks a qualifying exemption. The
[amended tail trial](https://studylib.net/doc/28298598/13920-2016-amendments-1)
checks 8 diameters and 75 mm. A nominal 75 mm extension has no reserve
against a short cut. Full-tension column development and non-exempt
bearing are conditional screens. The actual demands remain unresolved.

All five main options and the centred slab crossing trial fail at both
levels. Failure of axial insertion through fixed hoops excludes that
sequence only. The isolated web bends, joint shear mechanism, column
torque transfer, serviceability, restraint, complete erection sequence
and project seismic applicability remain unresolved. D13D stays paused.

### Beam composition and selection

Use [the fixed 24 beams](g1_reference/beam_takeoff.py) on the R2 frame from
the 0.34.0 source tag. Its roof repeats the original X1 and Y4 sections.
The separate SE9A main12 trial uses different roof bars and 45 mm pitch.
Keep the six signed components in each case at both faces, the zero-shear
cut and each load break. Independent right-end equilibrium and separate
concrete strip integration reproduce 468 cuts, including 234 service cuts
and 483 signed ultimate capacity rays. The comparison checks section
mechanics. Formal cracking, deflection and joint acceptance stay open.

Straight bars extend to the declared end cover. There are 152 through
bars and 660 links. The synthetic link shape has three quarter bends,
two 135° returns, 11 mm centreline radius and 100 mm straight tails.
Closure placement, bend suitability and restraint are unverified.
Each line uses 12 m stock, 3 mm kerf and a 500 mm reuse threshold.
The 15.939 m³ concrete and 135.24 m² formwork cover clear rectangular
spans with two full sides and soffit. Joints and slab deductions are
outside scope. The synthetic 19 December 2026 rates are INR 72/kg,
6,700/m³ and 500/m². Labour, plant, couplers, tax and overhead are excluded.

| Trial | Scheduled kg | Stock kg | Scheduled basis INR | Purchased basis INR |
|---|---:|---:|---:|---:|
| Fixed | 1,681.984 | 2,001.133 | 295,514.20 | 318,492.84 |
| Standard | 1,714.727 | 2,043.748 | 297,871.65 | 321,561.13 |
| Expanded | 1,588.196 | 1,873.288 | 288,761.38 | 309,288.01 |

All three remain on HOLD. The original 1,821.613 kg estimate includes
bent returns and a perimeter allowance for links. Its end paths differ
from the straight trial. Neither weight establishes a compliant saving.

The [preliminary search](../tests/test_multi_objective_optimizer.py)
keeps the first 100 proposals per study after sizing and shear.
The checked row governs both mass and cost. Failure counts overlap.

| Span mm / M kNm / V kN | Strain | Moment | Gap | Survivors | Lowest observed span INR |
|---|---:|---:|---:|---:|---:|
| 6000 / 200 / 120 | 6 | 0 | 76 | 23 | 12,571.13 |
| 5000 / 155 / 90 | 9 | 2 | 66 | 29 | 9,263.44 |
| 5000 / 70 / 90 | 3 | 0 | 26 | 74 | 6,545.63 |

The integrated concrete block changes the first study's strain verdict
for proposals 37 and 76. The screen keeps its declared 0.36 convention.
For an eligible member example, [rank measured candidates](candidate_ranking_workflow.py).
A scope or rate mismatch blocks cost selection. The span estimates cannot enter
that comparison.

### Supplied footings and depth comparisons

Run `./scripts/python_runtime.sh Python/examples/supplied_footing_workflow.py`
from the source root. The [example](supplied_footing_workflow.py) keeps
the CF1 loaded regions and F2 axial actions attached to the request. Inspect
`pad.result`, `pad.rows` and `pad.cost` after changing the outer layer,
diameter or maximum pitch. A drawing with explicit counts and depths takes
the manual route. Periodic steel cannot produce a bar list.

The F2 example uses one synthetic service envelope across 585 to 665 mm.
At 4,000 INR/m³ and 80 INR/kg the lowest eligible cost occurs at 615 mm.
Doubling only the concrete rate moves the choice to 585 mm. Each trial
uses its own two selected layers. Price covers concrete and bottom steel
only. A checked isolated dowel path supplies a separate mass. Prices
exclude dowels, waste, labour, excavation and formwork. The full geometry
and ground assumptions still require qualified review.

### Supplied slabs and crossing order

Run `./scripts/python_runtime.sh Python/examples/supplied_slab_workflow.py`
from the repository root. The [example](supplied_slab_workflow.py) saves
a continuous strip at 12 mm diameter and 125 mm pitch. It moves just the
support row behind a 12 mm distribution bar and checks the same negative
moment independently as a strip.

| Synthetic S1 companion | Bottom span | Top at cover | Top behind distribution |
|---|---:|---:|---:|
| Signed action (kN·m/m) | +7.875 | −9.25 | −9.25 |
| Depth (mm) | 134 | 129 | 117 |
| Tensile strain | 0.005084 | 0.004764 | 0.004022 |
| Local flexure | PASS | PASS | FAIL |

The top failure prevents a usable resistance for that cut. The previous
result is stale for the edit. Use the [layout guide](../../docs/getting-started/python-quickstart.md#change-a-slab-layout)
for one-way or two-way geometry. These synthetic inputs assume touching
rows at crossings. Review cover, anchorage, corner bars, restraint and
serviceability evidence for the actual member.

### Supplied beams and link edits

Run [supplied_beam_workflow.py](supplied_beam_workflow.py) beside
[physical_member_workflow.py](physical_member_workflow.py) with the current source.
Start with the signed section and independently declared service case. Save the
request, then rerun each check after an edit. For a uniform, simply supported
rectangular trial the same bars can drive all three calculations.

```python
from structural_lib.design.is456 import beam
from structural_lib import construction

service = beam.load_instantaneous_service(saved_json)
strength = beam.check_section(service.member)
response = beam.check_instantaneous_service(service)
prism = beam.StraightBeam.from_section(service.member, span_mm=service.span_mm)
takeoff = prism.measure(
    project_basis_id="study", criteria_revision_id="limits-1",
    topology_revision_id="span-1", physical_span_id="AB",
    first_link_mm=75, link_centreline_radius_mm=16,
    stock=construction.CuttingStockPolicy("stock", "r1", (12000,), 3, 500),
    rates=(quotation_a, quotation_b),
)
```

Use the example for the full request and two synthetic quotes. Retain the
returned paths, BBS and quantity ID with each cost. A rate change reuses the
quantity identity. An edit to the bars changes it even at equal steel mass.

* At fixed clear cover rebuild with `rectangular_section`. The optional
  `link_centreline_radius_mm` positions outer bars at least as far in as
  the bend tangent. Supply the same radius to measurement. Without the radius
  the builder keeps the old rectangular envelope. In this case four outer bars
  intersect the rounded corners. Check `takeoff.link_conflicts`. An empty
  tuple clears this geometric test. `None` means links were omitted.
* At fixed centres reload the actual coordinates with `load_section`. Changing
  only link diameter leaves the centroid unchanged and can fail clear cover.
* For the separate one-case `check_supplied` route, the original depth declaration
  stays on the request. The result's effective depth is the placed centroid used
  for demand and shear. The tolerance limits disagreement with the declaration.
  In the 300 × 500 mm M25 control a 435 mm declaration agrees within 1 mm
  with a 434 mm centroid. The actual Table 20 ceiling is 403.62 kN and
  404 kN fails. Replay saved inputs with this version of the check.

| B1 at 34 mm clear cover | Ø8 link, 16 mm radius | Ø16 link, 32 mm radius |
|---|---:|---:|
| Bottom effective depth, mm | 502 | 494 |
| Positive resistance, kN·m | 92.910 | 91.114 |
| Section for +91.209 and −80 kN·m | PASS | FAIL |
| Instantaneous deflection, mm | 13.624 | 14.156 |
| Surface crack width, mm | 0.2983 | 0.3868 |
| Service check at 0.30 mm and 24 mm | PASS | FAIL |
| Scheduled steel, kg | 71.318 | 132.363 |
| Illustrative cost, INR at 50/kg | 12,865.88 | 15,918.16 |

The service load is a separate 14 kN/m synthetic UDL over 6 m. The independent
check uses a transformed cracked section, closed-form elastic deflection and
Annex F without tension stiffening. The schedule contains seven straight bars
and 40 rounded loops. Prices use scheduled mass, 0.99 m³ of concrete at
6,000/m³ and 8.4 m² of formwork at 400/m². This diagnostic estimate includes
failed trials. Hook anchorage, laps, long-term response, joints and
construction approval remain outside it.

[Measured member ranking](candidate_ranking_workflow.py) uses a separate
four-bar profile. Pass the geometry and flexure operations and the path result
to `bind_candidate_evaluation`. The ranker checks the actual placement against
the candidate and the priced schedule. An unmatched or unsupported arrangement
keeps the comparison incomplete. The current mapper covers uniform full-length
straight bars and two-legged rectangular loops. A label or a screen estimate
cannot establish that the measured steel passed the member checks.

## Recommended order

| Example | What it demonstrates | Writes files? |
|---|---|---|
| `complete_member_workflow.py` | Single-layer and multilayer beams through checks, physical paths, BBS and HTML. [Member guide](../../docs/cookbook/python/ordinary-beam-member.md) | Yes, with `--output-dir` |
| `canonical_workflows.py` | Typed canonical beam, column and slab journeys on the matching 0.31.0 wheel | No |
| `beam_comparator_reference.py` | Installed-package section capacities for three supplied beam layouts. [Beam comparison guide](../../docs/cookbook/python/beam-comparator-reference.md) | No |
| `torsion_station_reference.py` | Correct longitudinal-corner geometry for the torsion station check with passing/failing links and explicit full-member HOLD. [Torsion reference](../../docs/library/reference/wp02-shear-torsion.md#packet-d-corner-geometry-correction) | No |
| `physical_torsion_member.py` | D2 physical torsion beam, signed support/crosshead transfer, cage, hooks, direct tension anchorage and bound draft outputs; D3 HOLD. [Guide](../../docs/cookbook/python/physical-torsion-member.md) | Yes, with `--output-dir` |
| `beam_section_closure.py` | Supplied inclined stirrups and bent-up bars, and sagging flexure across the flange and web. Requires the current source build. [Beam section guide](../../docs/cookbook/python/beam-section-closure.md) | No |
| `four_corner_column_member.py` | Physical four-corner column, actual ties and matching JSON/HTML with PASS, FAIL and HOLD controls. Requires the current source build. [Column member guide](../../docs/cookbook/python/column-four-corner-member-check.md) | No |
| `layered_column_section.py` | Raw response of a layered rectangle with full compression, partial compression and mixed diameters. [Column section guide](../../docs/cookbook/python/layered-column-section.md) | No |
| `beam_checks_workflow.py` | Explicit analysis, capacity, serviceability and detailing calls; evidence remains distinct | No |
| `supplied_beam_workflow.py` | One saved input for signed strength, instantaneous service and two priced takeoffs | No |
| `physical_member_workflow.py` | Physical bars → profile checks → BBS/quantities/cost/package; missing/stale evidence; current source build | No |
| `candidate_ranking_workflow.py` | Genuine candidate calculations → finite-domain ranking; failed, budget and stale outcomes; current source build | No |
| `analysis_snapshot_replay.py` | Offline snapshot validation, canonical replay and rejection diagnostics | No |
| `end_to_end_workflow.py` | Installed-package beam design → detailing → BBS → HTML report | No |
| `simple_examples.py` | Seven focused flexure, shear, detailing, and bar-selection demonstrations | No |
| `bmd_sfd_example.py` | Bending-moment and shear-force diagrams | No |
| `full_pipeline_synthetic.py` | Strict synthetic CSV → CLI design → BBS → optional DXF | Yes, under `--output-dir` |
| `complete_beam_design.py` | Educational CSV-driven beam workflow using `sample_building_beams.csv` | Yes, beside the copied script |
| `canonical_data_workflow.py` | Canonical models, adapters, caching, and serialization | Yes, temporary/example output |
| `colab_workflow.py` | Single-file Colab job, flexure, shear, detailing, and optional DXF | Yes, under `output/` |
| `demo_intelligence.py` | Precheck and sensitivity utilities | No |
| `validate_intelligence.py` | Representative intelligence validation cases | No |
| `professional_workflow.py` | Compatibility API, calculation fingerprints, reports, and invariant checks | Temporary files only |

Start with the installed-package example:

```bash
python3 Python/examples/end_to_end_workflow.py
```

Run the maintained strict CLI pipeline without DXF dependencies:

```bash
cd Python
python3 examples/full_pipeline_synthetic.py \
  --count 50 \
  --skip-dxf \
  --output-dir ./output/demo_50
```

Install `structural-lib-is456[dxf]==0.35.0` and omit `--skip-dxf` to generate
drawings. `sample_beam_design.csv` is strict CLI input;
`sample_building_beams.csv` is an educational fixture for
`complete_beam_design.py` and includes output-like columns that the strict CLI
correctly rejects.

## Other structural families

The maintained [family facade cookbook](../../docs/cookbook/python/family-facades.md)
contains copy-paste inputs for beam, torsion, column, slab, wall, staircase,
deep-beam, flat-slab, isolated-footing, combined-footing, and strap-footing
journeys. Those recipes are the canonical starting point for new integrations.

An example completing successfully demonstrates software behavior only. Review
the reported `PASS`, `FAIL`, or `HOLD` status and limitations; no example is
professional approval or authorization for construction use.
