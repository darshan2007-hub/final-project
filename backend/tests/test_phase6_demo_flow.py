"""Phase 6 end-to-end scripted demo flow using existing routes and demo/registered actors."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from fastapi.testclient import TestClient

from app.api import create_app, get_data_loader
from app.data_loader import LogisticsDataLoader


def _build_client(tmp_path: Path, monkeypatch) -> TestClient:
    monkeypatch.setenv("USER_AUTH_SECRET", "phase6-demo-flow-test-secret-0123456789")
    monkeypatch.setenv("TASK_LINK_SECRET", "phase6-task-link-secret-0123456789")
    monkeypatch.setenv("APP_ENV", "development")
    loader = LogisticsDataLoader(backend="json", state_dir=tmp_path / "state")
    app = create_app()
    app.dependency_overrides[get_data_loader] = lambda: loader
    return TestClient(app)


def _register(client: TestClient, payload: dict) -> tuple[Dict[str, str], dict]:
    resp = client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['token']}"}, data


def test_end_to_end_demo_flow_import_quote_link_mismatch_blocker_unlock(
    tmp_path: Path, monkeypatch
) -> None:
    client = _build_client(tmp_path, monkeypatch)

    exp_h, _ = _register(
        client,
        {
            "name": "Demo Exporter",
            "company": "Nilgiri Botanicals",
            "email": "exp@nilgiri.com",
            "password": "Password123!",
            "role": "exporter",
        },
    )
    ff1_h, ff1 = _register(
        client,
        {
            "name": "Forwarder A",
            "company": "BayLine Freight",
            "email": "ff1@bayline.com",
            "password": "Password123!",
            "role": "freight_forwarder",
            "location": "Chennai Port (INMAA)",
            "trade_lanes": ["India -> Germany"],
            "services_offered": ["Ocean Freight"],
        },
    )
    ff2_h, ff2 = _register(
        client,
        {
            "name": "Forwarder B",
            "company": "Coromandel Shipping",
            "email": "ff2@coromandel.com",
            "password": "Password123!",
            "role": "freight_forwarder",
            "location": "Chennai Port (INMAA)",
            "trade_lanes": ["India -> Germany"],
            "services_offered": ["Ocean Freight"],
        },
    )

    # 1. Import shipment via CSV
    csv_bytes = (
        "shipment_name,cargo_name,origin,destination,origin_port,destination_port,transport_mode,gross_weight_kg\n"
        "Demo Pepper Export,Black Pepper,Chennai,Hamburg,Chennai Port (INMAA),Port of Hamburg (DEHAM),SEA_FREIGHT,2400\n"
    ).encode("utf-8")
    imp = client.post(
        "/api/v1/ecosystem/shipments/import/commit",
        headers=exp_h,
        files={"file": ("demo.csv", csv_bytes, "text/csv")},
    )
    assert imp.status_code == 200, imp.text
    shipment_id = imp.json()["created_shipment_ids"][0]

    # 2. Invite two forwarders & compare quotes
    sr_ids = []
    for ff_prov in (ff1, ff2):
        sr_resp = client.post(
            "/api/v1/ecosystem/service-requests",
            headers=exp_h,
            json={
                "shipment_id": shipment_id,
                "service_category": "freight_quotation",
                "provider_id": ff_prov["provider"]["provider_id"],
                "required_service_date": "2026-12-22",
            },
        )
        assert sr_resp.status_code == 201, sr_resp.text
        sr_ids.append(sr_resp.json()["request_id"])

    q1_resp = client.post(
        "/api/v1/ecosystem/quotations",
        headers=ff1_h,
        json={
            "service_request_id": sr_ids[0],
            "total_cost": 55000,
            "freight_charges": 45000,
            "customs_charges": 10000,
            "transit_time_days": 22,
            "service_details": "FCL Chennai to Hamburg direct",
            "validity_until": "2026-12-30",
        },
    )
    assert q1_resp.status_code == 201, q1_resp.text
    q1 = q1_resp.json()

    q2_resp = client.post(
        "/api/v1/ecosystem/quotations",
        headers=ff2_h,
        json={
            "service_request_id": sr_ids[1],
            "total_cost": 64000,
            "freight_charges": 52000,
            "customs_charges": 12000,
            "transit_time_days": 25,
            "service_details": "FCL Chennai to Hamburg via Colombo",
            "validity_until": "2026-12-30",
        },
    )
    assert q2_resp.status_code == 201, q2_resp.text
    comp = client.get(f"/api/v1/ecosystem/shipments/{shipment_id}/quotations", headers=exp_h).json()
    assert len(comp["quotations"]) == 2
    assert client.post(f"/api/v1/ecosystem/quotations/{q1['quotation_id']}/accept", headers=exp_h).status_code == 200

    # 3. Create prerequisite STG-1 (exporter) & downstream STG-2 (forwarder), mint task link
    t1 = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/tasks",
        headers=exp_h,
        json={"title": "Create & Invite", "assigned_role": "exporter", "stage_id": "STG-1"},
    ).json()
    t2 = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/tasks",
        headers=exp_h,
        json={"title": "Accept & Book", "assigned_role": "freight_forwarder", "stage_id": "STG-2"},
    ).json()
    link = client.post(
        f"/api/v1/ecosystem/tasks/{t2['task_id']}/link",
        headers=exp_h,
        json={"recipient": "ops@bayline.com"},
    ).json()["token"]
    assert client.post(f"/api/v1/public/task-link/{link}/acknowledge").status_code == 200

    # 4. Upload mismatched Commercial Invoice & Packing List -> cross-check flags mismatch
    client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/documents/upload",
        headers=exp_h,
        data={"document_type": "commercial_invoice"},
        files={"file": ("inv.txt", b"Consignee: Hamburg GmbH\nHS Code: 090411\nGross Weight: 2400 kg\n", "text/plain")},
    )
    client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/documents/upload",
        headers=exp_h,
        data={"document_type": "packing_list"},
        files={"file": ("pkl.txt", b"Consignee: Hamburg GmbH\nHS Code: 090411\nGross Weight: 3100 kg\n", "text/plain")},
    )
    cc = client.get(f"/api/v1/ecosystem/shipments/{shipment_id}/documents/cross-check", headers=exp_h).json()
    assert cc["status"] == "mismatch_flagged"
    assert cc["flags"][0]["field"] == "gross_weight"

    # 5. Blocker appears with stated reason
    br = client.get(f"/api/v1/ecosystem/shipments/{shipment_id}/blocking-reason", headers=exp_h).json()
    assert br["is_blocked"] is True
    assert br["who_is_blocking"] == "exporter"
    assert t1["task_id"] in br["why"]

    # 6. Fix prerequisite (complete STG-1) -> STG-2 unlocks and completes via task link
    done_t1 = client.patch(
        f"/api/v1/ecosystem/tasks/{t1['task_id']}",
        headers=exp_h,
        json={"status": "Completed"},
    ).json()
    assert t2["task_id"] in done_t1["unlocked_tasks"]
    done_t2 = client.post(f"/api/v1/public/task-link/{link}/complete")
    assert done_t2.status_code == 200
    assert done_t2.json()["status"] == "Completed"
