"""S3 calculation quantities and admission semantics across maintained wires."""

import json
from dataclasses import replace

import pytest
from jsonschema import Draft202012Validator

from fastapi_app.beam_projection import project_beam_design_result
from fastapi_app.routers.websocket import (
    beam_check_websocket_schema_v2,
    beam_design_websocket_schema_v1,
)
from fastapi_app.tests.conftest import unwrap
from fastapi_app.tests.test_websocket import _check_params, _design_params, _ws_path
from structural_lib.design.is456 import beam
from structural_lib.services.batch import design_project_beams_v1
from structural_lib.services.beam_api import design_beam_is456


@pytest.mark.parametrize(
    "diameter,support,overall,engineering",
    [
        (20, True, "PASS", "PASS"),
        (25, True, "FAIL", "FAIL"),
        (25, False, "HOLD", "FAIL"),
    ],
)
def test_supplied_physical_flexure_survives_both_transports(
    client, diameter, support, overall, engineering
):
    params = _check_params()
    params["actions"]["mu_knm"] = 150.0
    params["reinforcement"]["tension"]["diameter_mm"] = diameter
    params["section"]["effective_depth_basis"]["tension_bar_diameter_mm"] = diameter
    if not support:
        params["support"] = None
    expected = beam.check_supplied(beam.load_supplied_check(params)).to_dict()
    response = unwrap(client.post("/api/v1/design/beam/check", json=params))
    with client.websocket_connect(_ws_path("physical-flexure")) as ws:
        ws.send_json({"type": "check_beam", "params": params})
        frame = ws.receive_json()
    Draft202012Validator(beam_check_websocket_schema_v2()).validate(frame)
    assert frame["type"] == "check_result"
    assert frame["data"] == response == expected
    assert response["status"] == overall
    envelope = response["result_envelope"]
    assert envelope["engineering_status"] == engineering
    checks = response["longitudinal"]["checks"]
    assert checks["tension_area"]["is_adequate"]
    physical = checks["physical_flexure"]
    assert physical["status"] == engineering
    assert physical["equilibrium_moment_knm"] > 150
    if diameter == 25:
        assert physical["maximum_tension_strain"] < physical["minimum_tension_strain"]
        assert (
            physical["capacity_knm"]
            is physical["moment_pass"]
            is physical["utilization"]
            is None
        )
    else:
        assert physical["capacity_knm"] == physical["equilibrium_moment_knm"]
        assert physical["moment_pass"] is True
    assert (
        checks["physical_flexure"]["input_hash"]
        == envelope["result_identity"]["input_hash"]
    )
    assert checks["has_known_failure"] is (engineering == "FAIL")
    codes = {item["code"] for item in envelope["issues"]}
    assert ("FLEXURE.OVER_REINFORCED" in codes) is (diameter == 25)
    assert ("BEAM_SUPPORT_WIDTH_BASIS_NOT_SUPPLIED" in codes) is (not support)


@pytest.mark.parametrize(
    "moment,shear,status",
    [
        (0, 0, "PASS"),
        (150, 75, "PASS"),
        (150, 150, "PASS"),
        (150, 300, "FAIL"),
        (2000, 75, "FAIL"),
    ],
)
def test_http_websocket_share_actual_quantities_depth_status_and_identity(
    client, moment, shear, status
):
    params = _design_params(cover=25, moment=moment, shear=shear)
    http_params = {**params, "clear_cover": params["cover"]}
    del http_params["cover"]
    http = unwrap(client.post("/api/v1/design/beam", json=http_params))
    with client.websocket_connect(_ws_path("s3-parity")) as ws:
        ws.send_json({"type": "design_beam", "params": params})
        message = ws.receive_json()
    assert message["type"] == "design_result"
    schema = beam_design_websocket_schema_v1()
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(message)
    actual = message["data"]
    for name in (
        "flexure",
        "shear",
        "result_envelope",
        "effective_depth_basis",
        "governing_utilization",
        "unavailable_utilizations",
    ):
        assert actual[name] == http[name]
    assert actual["result_envelope"]["engineering_status"] == status
    assert (
        actual["evidence"]["calculation_identity"]
        == http["evidence"]["calculation_identity"]
    )
    assert actual["shear"]["asv_required_unit"] == "mm²/mm"
    if shear == 0:
        assert actual["shear"]["tau_v"] == 0.0
        assert actual["shear"]["tau_c"] == pytest.approx(0.304)
        assert actual["shear"]["stirrup_spacing"] == 300.0
        assert actual["governing_utilization"] == 0.0
        # M25 Table 19 at p = 0.17%, width 300 mm and effective depth 457 mm.
        # Two physical Ø8 legs at 300 mm, with the Cl 40.4 grade ceiling.
        from math import pi

        resistance = 0.304 * 300 * 457 + 0.87 * 415 * (32 * pi) * 457 / 300
        assert actual["shear"]["shear_capacity"] == pytest.approx(resistance / 1000)
    if moment == 150 and shear == 75:
        # F04 equilibrium gives 865.881312 mm² at d=457 mm. Interpolation
        # at p=0.63156916% gives 0.53210213 MPa before adding stirrups.
        assert actual["shear"]["tau_c"] == pytest.approx(0.532102129771)
        assert actual["shear"]["asv_required"] == pytest.approx(0.012416968914835)
    if moment == 150 and shear == 150:
        # Cl40.4 uses at most Fe415 for the published vertical-stirrup ratio.
        assert actual["shear"]["asv_required"] == pytest.approx(
            (actual["shear"]["tau_v"] - actual["shear"]["tau_c"])
            * params["width"]
            / (0.87 * 415)
        )
    if moment == 2000:
        assert actual["governing_utilization"] is None
        assert actual["unavailable_utilizations"]
    if shear == 300:
        assert actual["shear"]["shear_capacity"] is None
    json.dumps(actual, allow_nan=False)


def test_uncapped_finite_quantity_is_preserved_by_compatibility_projection():
    result = design_beam_is456(
        units="IS456",
        b_mm=300,
        D_mm=500,
        d_mm=450,
        mu_knm=150,
        vu_kn=75,
        fck_nmm2=25,
        fy_nmm2=500,
    )
    result = replace(result, governing_utilization=3.25)
    response = project_beam_design_result(result, evidence_inputs=result.design_inputs)
    assert response.utilization_ratio == 2.0
    assert response.governing_utilization == 3.25


@pytest.mark.parametrize(
    "update",
    [
        {"torsion": 100},
        {"effective_depth": 200},
        {"moment": True},
        {"fck": 41},
        {"cover": 25, "clear_cover": 40},
    ],
)
def test_ws_rejects_inputs_that_would_change_or_corrupt_the_basis(client, update):
    with client.websocket_connect(_ws_path("s3-invalid")) as ws:
        ws.send_json({"type": "design_beam", "params": _design_params(**update)})
        error = ws.receive_json()
        assert error["type"] == "error"
        assert error["error"]["code"] == "INPUT_CONTRACT_INVALID"
        ws.send_json({"type": "ping"})
        assert ws.receive_json()["type"] == "pong"


@pytest.mark.parametrize(
    "raw,code",
    [
        (
            '{"type":"design_beam","params":{"moment":150,"moment":100}}',
            "DUPLICATE_JSON_KEY",
        ),
        ('{"type":"design_beam","params":{"moment":NaN}}', "INPUT_NOT_FINITE"),
        ("[]", "INPUT_TYPE_INVALID"),
        ("{", "INPUT_JSON_INVALID"),
    ],
)
def test_invalid_json_does_not_discard_actions_or_break_the_connection(
    client, raw, code
):
    with client.websocket_connect(_ws_path("s3-json")) as ws:
        ws.send_text(raw)
        error = ws.receive_json()
        assert error["type"] == "error"
        assert any(
            issue["code"] == code for issue in error["error"]["details"]["issues"]
        )
        ws.send_json({"type": "ping"})
        assert ws.receive_json()["type"] == "pong"


def test_ws_legacy_numeric_strings_and_cover_alias_are_declared_and_supported(client):
    params = {k: str(v) for k, v in _design_params().items()}
    params["clear_cover"] = params.pop("cover")
    params["length"] = "4000"
    message = {"type": "design_beam", "params": params}
    Draft202012Validator(beam_design_websocket_schema_v1()).validate(message)
    with client.websocket_connect(_ws_path("s3-alias")) as ws:
        ws.send_json(message)
        assert ws.receive_json()["type"] == "design_result"


@pytest.mark.parametrize(
    "raw",
    [
        '{"type":"check_beam","params":{"schema_version":"beam-supplied-check/v2",'
        '"schema_version":"beam-supplied-check/v2"}}',
        '{"params":{"mu_knm":NaN},"type":"check_beam"}',
    ],
)
def test_rejected_check_frames_use_v2_terminal_error_contract(client, raw):
    with client.websocket_connect(_ws_path("v2-json")) as ws:
        ws.send_text(raw)
        failure = ws.receive_json()
        assert failure["schema_version"] == "beam-supplied-check-error/v2"
        assert failure["terminal_status"] == "ERROR"
        assert failure["correlation_id"] is None
        Draft202012Validator(beam_check_websocket_schema_v2()).validate(failure)
        ws.send_json({"type": "ping"})
        assert ws.receive_json()["type"] == "pong"


def test_overloaded_batch_is_strict_json_on_service_stream_and_polling(client):
    beam = dict(
        schema_version="project-beam-design/v1",
        member_id="B1",
        b_mm=300,
        D_mm=500,
        d_mm=450,
        mu_knm=2000,
        vu_kn=75,
        fck_nmm2=25,
        fy_nmm2=500,
    )
    result = design_project_beams_v1([beam], units="IS456").to_dict()
    json.dumps(result, allow_nan=False)
    calculation = result["members"][0]["calculation"]
    assert calculation["utilization_ratio"] is None
    assert calculation["unavailable_utilizations"]
    response = client.post("/stream/batch-design", json=[beam])
    data_lines = [
        line[5:].strip()
        for line in response.text.splitlines()
        if line.startswith("data:")
    ]
    events = [
        json.loads(
            line,
            parse_constant=lambda value: pytest.fail(f"Invalid JSON constant {value}"),
        )
        for line in data_lines
    ]
    member = next(event for event in events if event.get("beam_id") == "B1")
    assert member["status"] == "FAIL"
    assert member["governing_utilization"] is None
    job_id = next(event["job_id"] for event in events if "job_id" in event)
    polling = client.get(f"/stream/job/{job_id}")
    assert polling.status_code == 200
    json.dumps(polling.json(), allow_nan=False)


def test_dashboard_preserves_unknown_and_observed_uncapped_ratios(client):
    endpoint = "/api/v1/insights/dashboard"
    missing = unwrap(
        client.post(
            endpoint,
            json={
                "results": [{"beam_id": "B1", "is_valid": False, "utilization": None}]
            },
        )
    )
    assert missing["failed"] == 1
    assert missing["avg_utilization"] is None
    observed = unwrap(
        client.post(
            endpoint,
            json={
                "results": [
                    {"beam_id": "B1", "is_valid": False, "utilization": None},
                    {"beam_id": "B2", "utilization": 3.25},
                ]
            },
        )
    )
    assert observed["avg_utilization"] == observed["max_utilization"] == 3.25
    zero = unwrap(
        client.post(
            endpoint,
            json={
                "results": [
                    {"beam_id": "B1", "utilization": 0},
                    {"beam_id": "B2", "utilization": 1},
                ]
            },
        )
    )
    assert zero["avg_utilization"] == 0.5
    assert zero["min_utilization"] == 0


@pytest.mark.parametrize(
    "diameter,fy,moment,shear,tor,grade,legs,pitch,capacity",
    [
        # From the equivalent moment at each depth, Table 19 gives
        # 0.614472195, 0.523271366 and 0.597454035 MPa respectively.
        (8, 500, 195, 210, 0.5, None, 2, 125, 213.621883945),
        (6, 415, 120, 130, 0, None, 2, 150, 132.478511939),
        (6, 415, 160, 130, 0.5, 250, 2, 75, 155.138760801),
        (6, 500, 195, 250, 5, None, 2, 0, None),
    ],
)
def test_se8a_design_and_report_use_the_same_link(
    client, diameter, fy, moment, shear, tor, grade, legs, pitch, capacity
):
    payload = dict(
        width=300,
        depth=500,
        fck=25,
        main_bar_dia_mm=20,
        clear_cover=32,
        stirrup_dia_mm=diameter,
        fy=fy,
        moment=moment,
        shear=shear,
        torsion=tor,
        stirrup_legs=legs,
        fy_transverse_nmm2=grade,
    )
    data = unwrap(client.post("/api/v1/design/beam", json=payload))
    links = data["shear"]["stirrups"]
    assert data["success"] is bool(pitch)
    assert data["shear"]["stirrup_spacing"] == links["spacing_mm"] == pitch
    if tor:
        assert data["torsion"]["stirrup_spacing"] == pitch
        assert data["torsion"]["asv_total"] == links["required_rate_mm2_per_mm"]
    if capacity is None:
        assert data["shear"]["shear_capacity"] is None
    else:
        assert data["shear"]["shear_capacity"] == pytest.approx(capacity)
    req = dict(
        payload,
        format="json",
        calculation_identity=data["evidence"]["calculation_identity"],
    )
    report = client.post("/api/v1/export/report", json=req)
    assert report.status_code == 200
    assert report.json()["summary"]["stirrups"] == links
    stale = dict(req, fy_transverse_nmm2=415 if grade != 415 else 250)
    assert client.post("/api/v1/export/report", json=stale).status_code == 409


def test_se8a_ws_and_http_share_four_leg_area_and_grade(client):
    from math import pi

    inputs = _design_params(
        cover=32, moment=160, shear=210, stirrup_legs=4, fy_transverse_nmm2=250
    )
    http_inputs = dict(inputs)
    http_inputs["clear_cover"] = http_inputs.pop("cover")
    result = unwrap(client.post("/api/v1/design/beam", json=http_inputs))
    with client.websocket_connect(_ws_path("se8a")) as ws:
        ws.send_json({"type": "design_beam", "params": inputs})
        response = ws.receive_json()["data"]
    assert result["shear"] == response["shear"]
    links = result["shear"]["stirrups"]
    assert links["area_mm2"] == pytest.approx(64 * pi)
    assert links["shear_fy_nmm2"] == 250 and links["spacing_mm"] == 125
    invalid = client.post("/api/v1/design/beam", json=dict(http_inputs, torsion=0.5))
    assert invalid.status_code == 422
