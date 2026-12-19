"""Reconcile one fixed two-storey arrangement. Synthetic INR rates, no fabrication release."""

import json
import runpy
from pathlib import Path

from structural_lib import construction as c
from structural_lib.design.is13920.joint import measure_connected_beams_v1

FRAME = runpy.run_path(str(Path(__file__).with_name("roof_joints.py")))
FIXED = "037d3940e48e1c8ee5400b4d10dc0f80baa8ed99ccaee98f31ffebd64872ce0f"
STOCK = c.CuttingStockPolicy("12m", "r1", (12000,), 3, 500)


def fixed_layout():
    """Repeat the three lower-floor layouts through the roof, 150 mm pitch."""
    plan = json.loads(FRAME["schedule"]("main12"))
    plan["reinforcement_revision"] = "fixed24"
    for stack in plan["stacks"].values():
        stack["reinforcement_revision"] = "fixed24"
    for name, line in plan["lines"].items():
        if name.startswith("RF"):
            template = plan["lines"]["L1-X-3" if "-X-" in name else "L1-Y-A"]
            line.update(template, members=line["members"])
        line["beam_revision"] = "fixed24"
    return json.dumps(plan, sort_keys=True, separators=(",", ":")).encode()


def prices(purchased=False, steel="72"):
    category, basis = c.CostCategory, c.CostBasis
    steel_basis = (
        basis.STEEL_STOCK_MASS_KG if purchased else basis.STEEL_SCHEDULED_MASS_KG
    )
    return c.MeasuredRateProfile(
        profile_id="synthetic",
        revision_id=f"{steel_basis.value}-{steel}",
        currency="INR",
        valuation_date="2026-12-19",
        time_zone="Asia/Kolkata",
        geography="synthetic",
        source="Illustrative only",
        scope=c.HumanCostScope(
            (category.MATERIAL, category.FORMWORK),
            (category.COUPLER, category.LABOUR, category.PLANT),
        ),
        rates=(
            c.CostRate(
                "steel",
                category.MATERIAL,
                steel_basis,
                "Reinforcement",
                steel,
                "example",
            ),
            c.CostRate(
                "concrete",
                category.MATERIAL,
                basis.CONCRETE_VOLUME_M3,
                "M25",
                "6700",
                "example",
            ),
            c.CostRate(
                "forms",
                category.FORMWORK,
                basis.FORMWORK_AREA_M2,
                "Three faces",
                "500",
                "example",
            ),
        ),
        waste_pricing_basis=(
            c.WastePricingBasis.PURCHASED_STOCK
            if purchased
            else c.WastePricingBasis.SCHEDULED_STEEL
        ),
        overhead_percent_decimal="0",
        tax_percent_decimal="0",
    )


def run():
    scope, capture = FRAME["FRAME"]["packets"]("R2")
    return measure_connected_beams_v1(
        capture,
        scope=scope,
        expected_sha256=FRAME["PINS"][1],
        scope_sha256=FRAME["PINS"][0],
        trial=fixed_layout(),
        expected_trial_sha256=FIXED,
        first_link_mm=25,
        link_centreline_radius_mm=11,
        link_tail_mm=100,
        stock=STOCK,
        rates=(prices(), prices(purchased=True)),
    )


if __name__ == "__main__":
    result = run()
    print(result["measurement"], result["review"]["building_status"])
    if result["measurement"] != "MEASURED":
        raise ValueError(result.get("issue") or result["review"]["issue"])
    print(len(result["straight_failures"]), "failed anchorage checks")
    for total in result["totals"]:
        print(
            total["rates"]["waste_pricing_basis"],
            total["rates"]["currency"],
            total["total_decimal"],
        )
