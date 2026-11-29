"""Format the released single-layer worked beam for review."""

from __future__ import annotations

import argparse
import csv
import json
import shutil
from pathlib import Path

import ezdxf
from ezdxf.enums import TextEntityAlignment

APP_ID = "STRUCTLIB_PHYSICAL"
REVIEW_LAYER = "REVIEW_ANNOTATIONS"
FILES = ("calculation.json", "bbs.csv", "report.html", "physical-beam.dxf")


def review_drawing(source: Path, results: dict) -> ezdxf.document.Drawing:
    path_result = results["paths"]
    request = path_result["effective_inputs"]["request"]["value"]
    schedule = path_result["outputs"]["reinforcement_schedule"]
    package = results["package"]["outputs"]["calculation_package"]
    supports = results["topology"]["outputs"]["supports"]
    left, right = request["member_start_x_mm"], request["member_end_x_mm"]
    width, depth = request["section_width_mm"], request["section_depth_mm"]
    centres = [entry["centre_x_mm"] for entry in supports]
    ids = [bar["bar_id"] for bar in schedule["paths"]]
    if (
        request["profile_id"] != "LIB-MEMBER-WORKFLOW-001"
        or package["active_approval"]
        or (left, right, width, depth, centres) != (-200, 5200, 300, 500, [0, 5000])
        or len(ids) != 39
    ):
        raise ValueError("Expected the unreviewed single-layer worked beam")

    doc = ezdxf.readfile(source)
    record = doc.rootdict.get("STRUCTLIB_PHYSICAL_METADATA")
    if record is None:
        raise ValueError("DXF is missing its bound physical drawing metadata")
    metadata = json.loads("".join(tag.value for tag in record.tags))
    if (
        doc.units != 4
        or metadata["member_id"] != "B1"
        or metadata["section_view_scale"] != 3
        or metadata["section_origin_x_mm"] != 5700
        or metadata["package_id"] != package["calculation_package_id"]
        or metadata["path_result_id"] != path_result["result_id"]
        or metadata["source_path_ids"] != ids
    ):
        raise ValueError("DXF does not match the retained calculation package")

    msp = doc.modelspace()
    cuts = {
        entity.get_xdata(APP_ID)[1].value: entity
        for entity in msp.query("CIRCLE")
        if entity.has_xdata(APP_ID)
    }
    if set(cuts) != {"B1", "B2", "T1", "T2"}:
        raise ValueError("Expected the four bound section bars")
    paths = [
        entity.get_xdata(APP_ID)[1].value
        for entity in msp.query("POLYLINE")
        if entity.has_xdata(APP_ID)
    ]
    if paths != ids:
        raise ValueError("DXF physical bar paths do not match the calculation")

    doc.layers.add(REVIEW_LAYER, color=7)
    dimension_style = {
        "dimdec": 0,
        "dimtxt": 53,
        "dimasz": 38,
        "dimgap": 18,
        "dimexo": 18,
        "dimexe": 23,
    }
    # LibreCAD uses the drawing-wide settings when it rebuilds dimensions.
    for variable, value in dimension_style.items():
        doc.header[f"${variable.upper()}"] = value

    def text(value: str, at: tuple[float, float], height: float = 48):
        return msp.add_text(
            value, dxfattribs={"height": height, "insert": at, "layer": REVIEW_LAYER}
        )

    def dimension(
        base: tuple[float, float],
        p1: tuple[float, float],
        p2: tuple[float, float],
        label: str,
        *,
        angle: float = 0,
        scale: float = 1,
    ) -> None:
        msp.add_linear_dim(
            base,
            p1,
            p2,
            angle=angle,
            text=label,
            override={**dimension_style, "dimlfac": 1 / scale},
            dxfattribs={"layer": REVIEW_LAYER},
        ).render()

    for entity in list(msp.query("TEXT")):
        value = entity.dxf.text
        if value.startswith("B1 | "):
            entity.dxf.text = "B1 | SYNTHETIC WORKED BEAM | REVIEW ONLY"
        elif value.startswith("Professional approval:"):
            entity.dxf.text = "Professional approval: none"
        elif value == "LONGITUDINAL CUT":
            entity.dxf.text = "TRANSVERSE SECTION"
        elif value.startswith("ELEVATION"):
            entity.dxf.insert = (centres[0] + 150, -140)
        elif value.startswith("Steel total"):
            entity.dxf.text = value.partition("; issue state")[0]
            entity.dxf.insert = (left, -968)
        elif value.startswith(("L8:", "bottom-T20:", "top-T12:")):
            at = entity.dxf.insert
            entity.dxf.insert = (at.x, at.y - 258)
        elif value in {"B1 T20", "B2 T20", "T1 T12", "T2 T12"}:
            msp.delete_entity(entity)

    for x, inward in zip(centres, (1, -1), strict=True):
        for y in range(-20, int(depth) + 50, 77):
            msp.add_line((x, y), (x, y + 46), dxfattribs={"layer": REVIEW_LAYER})
        label_at = (x - inward * 55, depth + 105)
        text("BEARING CENTRE", label_at).set_placement(
            label_at,
            align=TextEntityAlignment.LEFT if inward > 0 else TextEntityAlignment.RIGHT,
        )

    dimension(
        (left, -255), (centres[0], 0), (centres[1], 0), "<> mm bearing-centre span"
    )
    dimension((left, -444), (left, 0), (right, 0), "<> mm overall")

    section_left = metadata["section_origin_x_mm"]
    scale = metadata["section_view_scale"]
    section_right = section_left + width * scale
    # Use actual-size captions when CAD regenerates the enlarged section.
    dimension(
        (section_left, -230),
        (section_left, 0),
        (section_right, 0),
        f"{width:g} mm",
        scale=scale,
    )
    dimension(
        (section_left - 330, 0),
        (section_left, 0),
        (section_left, depth * scale),
        f"{depth:g} mm",
        angle=90,
        scale=scale,
    )
    for bar_id, bar in cuts.items():
        centre = bar.dxf.center
        on_left = centre.x < (section_left + section_right) / 2
        sign = -1 if on_left else 1
        edge = section_left if on_left else section_right
        label_x = edge + sign * 58
        tip = (centre.x + sign * bar.dxf.radius, centre.y)
        msp.add_leader(
            [tip, (edge + sign * 27, centre.y), (label_x, centre.y)],
            dxfattribs={"layer": REVIEW_LAYER},
        )
        at = (label_x, centre.y + 20)
        diameter = 2 * bar.dxf.radius / scale
        text(f"{bar_id} T{diameter:g}", at).set_placement(
            at, align=TextEntityAlignment.RIGHT if on_left else TextEntityAlignment.LEFT
        )

    audit = doc.audit()
    if audit.errors or audit.fixes:
        raise ValueError("Review drawing failed the DXF audit")
    return doc


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw_dir", type=Path, metavar="RAW_DIR")
    parser.add_argument("--output-dir", required=True, type=Path, metavar="REVIEW_DIR")
    args = parser.parse_args()
    raw, output = args.raw_dir.resolve(), args.output_dir.resolve()
    if not all((raw / name).is_file() for name in FILES):
        parser.error("RAW_DIR must contain the four worked-beam outputs")
    if output.exists():
        parser.error("Use a new review output directory")

    try:
        results = json.loads((raw / "calculation.json").read_text(encoding="utf-8"))[
            "results"
        ]
        drawing = review_drawing(raw / "physical-beam.dxf", results)
        with (raw / "bbs.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        schedule = results["paths"]["outputs"]["reinforcement_schedule"]
        if [row["bar_id"] for row in rows] != [
            bar["bar_id"] for bar in schedule["paths"]
        ] or any(
            row["path_result_id"] != results["paths"]["result_id"]
            or row["bbs_result_id"] != results["bbs"]["result_id"]
            for row in rows
        ):
            raise ValueError("BBS does not match the retained calculation")

        report = (raw / "report.html").read_text(encoding="utf-8")
        heading = "<h1>B1 — ISSUE_READY</h1>"
        if report.count(heading) != 1:
            raise ValueError("Expected the released worked-beam report")
        report = report.replace(
            heading,
            "<h1>B1 — Synthetic worked beam · review only</h1>",
            1,
        ).replace(
            "<title>B1 calculation report</title>",
            "<title>B1 worked beam · review only</title>",
            1,
        )
        output.mkdir(parents=True)
        for name in ("calculation.json", "bbs.csv"):
            shutil.copyfile(raw / name, output / name)
        (output / "report.html").write_text(report, encoding="utf-8")
        drawing.saveas(output / "physical-beam.dxf")
    except (KeyError, OSError, ValueError, ezdxf.DXFError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
