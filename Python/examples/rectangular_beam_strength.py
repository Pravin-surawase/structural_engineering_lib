"""Replay two synthetic IS 456 strength benchmarks and three failure controls."""

from math import isclose

from structural_lib.design.is456 import beam


def main() -> None:
    """Compare the public beam facade with independently calculated targets."""
    inputs = {
        "member_id": "B-S03",
        "story": "L1",
        "case_id": "ULS",
        "span_mm": None,
        "b_mm": 300,
        "D_mm": 500,
        "d_mm": 450,
        "d_dash_mm": 43,
        "fck_nmm2": 25,
        "fy_nmm2": 500,
        "fy_transverse_nmm2": 415,
        "mu_knm": 120,
        "vu_kn": 100,
        "asv_mm2": 100,
        "pt_percent": 1.0,
    }
    single = beam.design(beam.input(**inputs))
    assert single.engineering_status.value == "PASS"
    assert single.qualified_review_required
    assert isclose(single.calculation.flexure.Ast_required, 683.2176592509274)
    assert isclose(single.calculation.flexure.xu, 110.0739562126494)
    assert isclose(single.calculation.shear.tau_v, 0.7407407407407407)
    assert isclose(single.calculation.shear.tau_c, 0.64)
    assert isclose(single.calculation.shear.Vus, 13.6)

    double_inputs = dict(inputs, case_id="ULS-D", mu_knm=250, d_dash_mm=150)
    double = beam.design(beam.input(**double_inputs))
    assert double.engineering_status.value == "PASS"
    assert isclose(double.calculation.flexure.Ast_required, 1645.6380536398467)
    assert isclose(double.calculation.flexure.Asc_required, 850.3015316572981)

    high_shear = beam.check(beam.input(**dict(inputs, vu_kn=450)))
    assert high_shear.engineering_status.value == "FAIL"
    assert [error.code for error in high_shear.calculation.shear.errors] == [
        "E_SHEAR_001",
    ]

    bad_compression_depth = beam.check(beam.input(**dict(double_inputs, d_dash_mm=207)))
    assert bad_compression_depth.engineering_status.value == "FAIL"
    assert [
        error.code for error in bad_compression_depth.calculation.flexure.errors
    ] == [
        "E_FLEXURE_004",
    ]

    outside_table = beam.check(
        beam.input(**dict(inputs, pt_percent=None, ast_mm2_for_shear=4100))
    )
    assert outside_table.engineering_status.value == "FAIL"
    assert outside_table.calculation.shear.errors[0].code == "E_SHEAR_006"
    assert outside_table.to_dict()["calculation"]["utilizations"]["shear"] is None

    print("Both benchmark calculations and all three failure controls matched.")


if __name__ == "__main__":
    main()
