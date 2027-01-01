"""F14. Verify the original wire representation and recover after rejection."""

from fastapi_app.tests.conftest import unwrap


def test_ambiguous_case_is_rejected_and_unavailable_utilization_survives(client):
    path = "/api/v1/design/beam/compliance"
    body = (
        '{"b_mm":300,"D_mm":500,"d_mm":457,"d_dash_mm":43,'
        '"fck_nmm2":25,"fy_nmm2":500,"cases":['
        '{"case_id":"S","mu_knm":150,"vu_kn":75},'
        '{"case_id":"U","mu_knm":2000,"vu_kn":75}]}'
    )
    headers = {"content-type": "application/json"}
    ambiguous = body.replace('"mu_knm":2000', '"mu_knm":2000,"mu_knm":80')
    response = client.post(path, content=ambiguous, headers=headers)
    assert response.status_code == 422
    issue = response.json()["error"]["details"]["issues"][0]
    assert (issue["code"], issue["path"]) == ("DUPLICATE_JSON_KEY", "cases.1.mu_knm")

    response = client.post(path, content=body, headers=headers)
    assert response.status_code == 200
    result = unwrap(response)
    assert not result["is_ok"] and result["governing_case_id"] == "U"
    assert result["governing_utilization"] is None
    assert result["summary"]["max_util_shear"] is None
    first, second = result["cases"]
    assert first["is_ok"] and 0 < first["governing_utilization"] < 1
    assert not second["is_ok"] and second["utilizations"]["shear"] is None
    assert (
        second["utilizations"]["flexure"] == result["summary"]["max_util_flexure"] > 9
    )
    for record in (result, second):
        reason = record["unavailable_utilizations"]["governing_utilization"]
        assert reason["code"] == "UTILIZATION_NOT_EVALUATED" and reason["reason"]


def test_column_cannot_drop_a_moment_or_take_two_steel_grades(client):
    path = "/api/v1/design/column"
    payload = {
        "Pu_kN": 800,
        "Mux_kNm": 120,
        "Muy_kNm": 0,
        "b_mm": 300,
        "D_mm": 450,
        "l_mm": 3000,
        "fck": 25,
        "fy": 415,
        "Asc_mm2": 2400,
        "d_prime_mm": 50,
    }
    for edits in ({"fy_nmm2": 500}, {"muy_knm": 700}, {"Pu_kN": True}):
        assert client.post(path, json={**payload, **edits}).status_code == 422
    response = client.post(path, json=payload)
    assert response.status_code == 200
    assert unwrap(response)["Mux_applied_kNm"] == 120


def test_overload_report_keeps_original_failure_and_reasons(client):
    inputs = {
        "width": 300,
        "depth": 500,
        "moment": 2000,
        "shear": 75,
        "clear_cover": 25,
        "main_bar_dia_mm": 20,
        "stirrup_dia_mm": 8,
        "fck": 25,
        "fy": 500,
    }
    design = unwrap(client.post("/api/v1/design/beam", json=inputs))
    request = dict(
        inputs,
        calculation_identity=design["evidence"]["calculation_identity"],
        format="json",
    )
    response = client.post("/api/v1/export/report", json=request)
    assert response.status_code == 200 and "Infinity" not in response.text
    result = response.json()
    assert result["result_envelope"] == design["result_envelope"]
    assert result["is_ok"] is False
    assert result["governing_utilization"] is result["cases"][0]["utilization"] is None
    assert result["unavailable_utilizations"] == design["unavailable_utilizations"]
    assert result["cases"][0]["failed_checks"]
    assert (
        client.post("/api/v1/export/report", json=dict(request, moment=100)).status_code
        == 409
    )


def test_building_summary_cannot_promote_unchecked_rows(client):
    import csv
    import io

    states = ["HOLD", "FAIL", "pending", "STALE", "PASS"]
    rows = [
        {
            "beam_id": f"B{i}",
            "width": 300,
            "depth": 500,
            "ast_required": 651,
            "status": state,
        }
        for i, state in enumerate(states)
    ]
    url = "/api/v1/export/building-summary"
    response = client.post(url, json={"format": "csv", "beams": rows})
    data = list(csv.DictReader(io.StringIO(response.text.split("\n\n")[0])))
    assert [row["status"] for row in data] == [
        "HOLD",
        "Fail",
        "Pending",
        "STALE",
        "Unverified",
    ]
    assert all(not row["utilization"] for row in data)
    assert "\nPass,0\nFail,1\nUnresolved,4" in response.text
    html = client.post(url, json={"format": "html", "beams": rows}).text
    assert "Unchecked preview" in html and "Unavailable" in html
    assert all(">" + row["status"] + "<" in html for row in data)
