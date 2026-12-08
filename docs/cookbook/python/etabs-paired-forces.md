---
owner: Main Agent
status: active
last_updated: 2026-11-24
doc_type: guide
tags: [etabs, import, beam, column]
---

# Reconcile paired ETABS beam and column actions

Use `structural_lib.services.etabs_paired_forces.import_etabs_paired_forces` to
reconcile paired ETABS Element Forces table projections against a declared
model, member, station and combination inventory. The API preserves source rows
in ETABS local axes and normalizes stations, forces and moments to mm, N and
N·mm. The profiles cover metric 22.7.0 projections and kip/ft 21.0.0 projections.

## Replay the reference

From the repository root, run:

```bash
./scripts/python_runtime.sh Python/examples/etabs_paired_forces.py
./scripts/python_runtime.sh Python/examples/etabs_paired_forces.py --alternate-units
./scripts/python_runtime.sh Python/examples/etabs_paired_forces.py --missing-combination
```

The first two commands reconcile eight rows for `L2/B1` and `L2/C1`, with
four combinations at one station on each member. Beam B1's signed torque
and moment become −2,250,000 and +18,750,000 N·mm at 1250 mm. Column C1's
axial force becomes −412,500 N at 750 mm in ETABS' compression-negative
convention. The [frozen reference](../../verification/library-029-flow04-paired-intake.json)
gives all six independent expected components for each member.

The example script defaults to the 22.7.0 reference and its kN, kN·m and mm
table. `--alternate-units` replays the same facts with N, N·mm and m units.
`--altair-v21` selects the retained 21.0.0 reference and is mutually exclusive
with `--alternate-units`. Supply `--reference PATH` to select a different
fixture of the chosen layout. `--missing-combination` removes a required
beam combination to exercise diagnostics. All flags default to off and the
example prints its structured result to stdout.

## Replay the Altair ETABS 21.0.0 export

```bash
./scripts/python_runtime.sh Python/examples/etabs_paired_forces.py --altair-v21
./scripts/python_runtime.sh Python/examples/etabs_paired_forces.py --altair-v21 --missing-combination
```

The [21.0.0 reference](../../verification/library-030-flow04-altair-v21.json)
binds eight native station rows for the connected beam B43 and column C20
to one Access database capture. The projected CSV retains the native
headers and components. Its unit row comes from the export's program units.
Both projections use `Location`. The declared stations have blank
locations and a one-to-one object and analysis-element match.

The 21.0.0 profile admits beam axial and minor-axis residuals up to
`1e-12` in native kip or kip-ft. The normalized result retains every
original signed component. Larger components hold the current snapshot.
The capture's content-derived analysis token binds the two tables to a
single immutable snapshot. Member design still needs its own inputs and
engineering checks.
[Source review](../../verification/library-029-flow04-etabs-source-review.md#altair-workshop-database)

### Interior station sides

```bash
./scripts/python_runtime.sh Python/examples/etabs_paired_forces.py \
  --altair-v21 --reference docs/verification/library-030-flow04-altair-v21-station-sides.json
```

The interior case imports 12 rows for B130 and its connected column C1.
A request declares both sides of an interior beam station with
`EtabsStationSidePair`. Each required combination then needs a
`Before` and `After` row at that coordinate. The normalized result
retains distinct row IDs and each row's `station_side`, in source
I-to-J orientation. A missing side leaves the available rows in the
diagnostic snapshot and withholds the current snapshot. A blank side at
the declared pair, a duplicate or different coordinates rejects
the input.

The two side rows capture a 10 kN service shear jump and a 12 kN ultimate
shear jump, rounded here for display. Both preserve moment and torque.
[Frozen station-side reference](../../verification/library-030-flow04-altair-v21-station-sides.json)

## Supply your own tables

1. Save each native Element Forces table projection as UTF-8 CSV. Keep its
   title, header, unit row, and all force columns. In a 22.7.0 projection
   the beam header includes `Step Type` and the column header ends
   with `Location`. Both 21.0.0 headers end with `Location`. Use
   `Before` and `After` for declared 21.0.0 interior beam pairs. Leave
   `Location` or `Step Type` blank elsewhere.
2. Create `EtabsForceTable` records using the CSV bytes, ETABS release,
   capture ID and action basis from the same run. The action basis identifies
   the model SHA-256, analysis revision and the section, stiffness and
   connectivity revision. Supply the current action basis separately.
3. Bind each unmeshed member to its ETABS story, label, object and element.
   Supply I/J coordinates in mm and a right-handed local basis. List
   the required object stations in mm and exact combination IDs per member.
4. Declare the native units in `EtabsTableUnits`. For each combination,
   use the source definition's type and declare its ultimate, service or
   sustained-service use. Only static Linear Add combinations are admitted.
5. Call `import_etabs_paired_forces` with an `EtabsPairedForcesRequest`.
   Read `result.to_dict()` for structured status, diagnostics and source rows.

### Python request arguments

Import these types from `structural_lib.services.etabs_paired_forces`. The
arguments in the following table are required unless a default is shown.
Import the unit enums, `Vector3` and `LocalAxes` from
`structural_lib.beam.analysis`.

| Type or function | Arguments |
| --- | --- |
| `EtabsActionBasis` | `model_id`, `model_sha256`, `analysis_revision`, `section_stiffness_connectivity_revision`. |
| `EtabsForceTable` | `csv_bytes`, `etabs_release`, `capture_id`, `basis`. Both tables must come from the same capture and release. |
| `EtabsTableUnits` | `force` (`ForceUnit`), `moment` (`MomentUnit`), `station` (`LengthUnit`). The 22.7.0 table accepts N or kN, N-mm, N-m, kN-mm or kN-m, and mm or m. The 21.0.0 profile accepts kip, kip-ft, and ft. |
| `EtabsMemberBinding` | `member_kind` (`beam` or `column`), `story`, `label`, `object_id`, `analysis_element_id`, `i_mm`, `j_mm`, `local_axes`, `required_stations_mm`, `required_combination_ids`. Use `Vector3(x, y, z)` for the endpoints and `LocalAxes(axis_id, e1, e2, e3)` for the unit axes. |
| `EtabsCombination` | `combination_id`, `source_type`, `design_use` (`ultimate`, `service` or `sustained_service`). Use the source's exact name and type. |
| `EtabsStationSidePair` | `object_id`, `station_mm`. Identifies a declared interior beam station in the 21.0.0 profile. |
| `EtabsPairedForcesRequest` | `beam_table`, `column_table`, `current_basis`, `configured_units`, `members`, `combinations`, optional `station_side_pairs=()`. |
| `import_etabs_paired_forces` | One `EtabsPairedForcesRequest` in `request`. Returns an `OperationResult` with admitted and diagnostic evidence. |

A complete intake returns `COMPLETE_FOR_DECLARED_ROWS` and
`normalized_snapshot`. Engineering status remains `not_evaluated`. A
missing combination returns HOLD and keeps available normalized rows under
`diagnostic_snapshot`. A stale or mixed capture retains source rows and
withholds both normalized snapshots. Duplicate rows, mismatched units and
invalid axes reject the intake. Beam axial or minor-axis actions and column
uplift return HOLD with the signed actions preserved for diagnosis.

This profile covers one object-to-element mapping per member. Each
declared station and combination requires one row, or two distinct rows
for a declared 21.0.0 interior beam station-side pair. Member
transformations, meshed station-side pairs, automatic combination
generation, and downstream engineering qualification need their own
evidence. The
[ETABS source review](../../verification/library-029-flow04-etabs-source-review.md)
records the evidence and limits of the matched native replay.
