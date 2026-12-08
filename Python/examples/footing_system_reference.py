#!/usr/bin/env python3
"""Replay the bounded combined- or strap-footing transport reference."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from structural_lib.services import combined_footing_api, strap_footing_api


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=("combined", "strap"))
    parser.add_argument("fixture", type=Path)
    parser.add_argument(
        "--case",
        choices=("baseline", "bearing-fail", "scope-refusal"),
        default="baseline",
    )
    args = parser.parse_args()
    payload = json.loads(args.fixture.read_text(encoding="utf-8"))
    analysis = payload["footing"]["analysis"]
    if args.family == "combined":
        build = combined_footing_api.build_symmetric_combined_footing_design_input
        design = combined_footing_api.design_symmetric_combined_footing_is456
        contract_error = combined_footing_api.CombinedFootingContractError
        scope_group = analysis["actions"]
        scope_flag = "distributed_carrier_cancellation_approved"
    else:
        build = strap_footing_api.build_property_line_strap_footing_design_input
        design = strap_footing_api.design_property_line_strap_footing_is456
        contract_error = strap_footing_api.StrapFootingContractError
        scope_group = analysis["approvals"]
        scope_flag = "column_and_strap_transfer_verified"
    if args.case == "bearing-fail":
        analysis["actions"]["allowable_gross_bearing_pressure_kn_per_m2"] = 100.0
    elif args.case == "scope-refusal":
        scope_group[scope_flag] = False

    output = {"family": args.family, "case": args.case, "request": payload}
    try:
        result = design(build(payload))
    except contract_error as error:
        if args.case != "scope-refusal" or scope_flag not in str(error):
            raise
        output["rejection"] = str(error)
    else:
        expected = {"baseline": "PASS", "bearing-fail": "FAIL"}
        if result.status.value != expected.get(args.case):
            raise AssertionError(f"Unexpected result for {args.case}: {result.status}")
        output["result"] = asdict(result)
    print(json.dumps(output, allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    main()
