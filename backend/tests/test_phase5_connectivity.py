"""Phase 5 tests: CSV/XLSX import, assisted intake, derived Partner API keys, and MockCarrierAdapter."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Dict

import openpyxl
from fastapi.testclient import TestClient

from app.api import create_app, get_data_loader
from app.data_loader import LogisticsDataLoader


def _build_client(tmp_path: Path, monkeypatch) -> tuple[TestClient, LogisticsDataLoader]:
    monkeypatch.setenv("USER_AUTH_SECRET", "phase5-connectivity-test-secret-0123456789")
    monkeypatch.setenv("PARTNER_API_SECRET", "phase5-partner-api-secret-0123456789")
    monkeypatch.setenv("PARTNER_API_KEY_VERSION", "1")
    monkeypatch.setenv("APP_ENV", "development")
    loader = LogisticsDataLoader(backend="json", state_dir=tmp_path / "state")
    app = create_app()
    app.dependency_overrides[get_data_loader] = lambda: loader
    return TestClient(app), loader


def _register(client: TestClient, payload: dict) -> tuple[Dict[str, str], dict]:
    resp = client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['token']}"}, data


def test_csv_and_xlsx_shipment_import_preview_commit_and_injection_guard(
    tmp_path: Path, monkeypatch
) -> None:
    client, _ = _build_client(tmp_path, monkeypatch)
    exp_h, _ = _register(
        client,
        {
            "name": "Exporter One",
            "company": "Nilgiri Spices",
            "email": "exp@nilgiri.com",
            "password": "Password123!",
            "role": "exporter",
        },
    )
    ff_h, _ = _register(
        client,
        {
            "name": "Forwarder One",
            "company": "BayLine",
            "email": "ff@bayline.com",
            "password": "Password123!",
            "role": "freight_forwarder",
            "location": "Chennai",
            "services_offered": ["Ocean Freight"],
        },
    )

    # Template download
    tpl = client.get("/api/v1/ecosystem/shipments/import/template", headers=exp_h)
    assert tpl.status_code == 200
    assert "shipment_name,cargo_name" in tpl.text

    # Forwarder cannot import shipments (403)
    assert (
        client.post(
            "/api/v1/ecosystem/shipments/import/preview",
            headers=ff_h,
            files={"file": ("imp.csv", tpl.content, "text/csv")},
        ).status_code
        == 403
    )

    # CSV with 1 good row + 1 bad row containing CSV formula injection (=CMD|...)
    csv_data = (
        "shipment_name,cargo_name,origin,destination,origin_port,destination_port,transport_mode,gross_weight_kg\n"
        "Spices Lot 1,Black Pepper,Chennai,Hamburg,Chennai Port (INMAA),Port of Hamburg (DEHAM),SEA_FREIGHT,2400\n"
        "Bad Lot,Turmeric,Chennai,Hamburg,Chennai Port (INMAA),Port of Hamburg (DEHAM),SEA_FREIGHT,=CMD|calc\n"
    ).encode("utf-8")

    prev = client.post(
        "/api/v1/ecosystem/shipments/import/preview",
        headers=exp_h,
        files={"file": ("shipments.csv", csv_data, "text/csv")},
    )
    assert prev.status_code == 200, prev.text
    p_json = prev.json()
    assert p_json["dry_run"] is True
    assert p_json["valid_count"] == 1
    assert p_json["error_count"] == 1
    assert p_json["created_shipment_ids"] == []
    assert p_json["errors"][0]["raw_value"].startswith("'")
    # Preview writes nothing
    assert len(client.get("/api/v1/ecosystem/shipments", headers=exp_h).json()) == 0

    # Commit creates only the 1 valid row; bad row does not block good row
    comm = client.post(
        "/api/v1/ecosystem/shipments/import/commit",
        headers=exp_h,
        files={"file": ("shipments.csv", csv_data, "text/csv")},
    )
    assert comm.status_code == 200, comm.text
    assert comm.json()["valid_count"] == 1
    assert len(comm.json()["created_shipment_ids"]) == 1
    assert len(client.get("/api/v1/ecosystem/shipments", headers=exp_h).json()) == 1

    # XLSX import works and bad magic bytes rejected
    assert (
        client.post(
            "/api/v1/ecosystem/shipments/import/preview",
            headers=exp_h,
            files={"file": ("fake.xlsx", b"not-a-zip", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        ).status_code
        == 400
    )

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["shipment_name", "cargo_name", "origin", "destination", "origin_port", "destination_port"])
    ws.append(["XLSX Lot 1", "Cardamom", "Kochi", "Hamburg", "Cochin Port (INCOK)", "Port of Hamburg (DEHAM)"])
    xlsx_buf = io.BytesIO()
    wb.save(xlsx_buf)
    xlsx_res = client.post(
        "/api/v1/ecosystem/shipments/import/commit",
        headers=exp_h,
        files={"file": ("ok.xlsx", xlsx_buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert xlsx_res.status_code == 200, xlsx_res.text
    assert len(xlsx_res.json()["created_shipment_ids"]) == 1


def test_assisted_intake_partner_api_and_mock_carrier_adapter(
    tmp_path: Path, monkeypatch
) -> None:
    client, _ = _build_client(tmp_path, monkeypatch)
    exp_h, _ = _register(
        client,
        {
            "name": "Exporter One",
            "company": "Nilgiri Spices",
            "email": "exp@nilgiri.com",
            "password": "Password123!",
            "role": "exporter",
        },
    )
    sl_h, sl = _register(
        client,
        {
            "name": "Liner One",
            "company": "Pacific Meridian",
            "email": "sl@pacific.com",
            "password": "Password123!",
            "role": "shipping_line",
            "location": "Chennai",
            "services_offered": ["Ocean Carriage"],
        },
    )
    other_h, _ = _register(
        client,
        {
            "name": "Other Liner",
            "company": "Other Line",
            "email": "sl2@other.com",
            "password": "Password123!",
            "role": "shipping_line",
            "location": "Mumbai",
            "services_offered": ["Ocean Carriage"],
        },
    )

    # Assisted intake returns proposed fields and writes nothing
    intake = client.post(
        "/api/v1/ecosystem/intake/extract",
        headers=exp_h,
        files={
            "file": (
                "draft_inv.txt",
                b"Consignee: Hamburg Spice GmbH\nHS Code: 090411\nGross Weight: 3200 kg\n",
                "text/plain",
            )
        },
    )
    assert intake.status_code == 200, intake.text
    assert intake.json()["review_required"] is True
    assert intake.json()["proposed_shipment_fields"]["hs_tariff_code"] == "090411"
    assert len(client.get("/api/v1/ecosystem/shipments", headers=exp_h).json()) == 0

    # Create shipment & assign sl
    ship = client.post(
        "/api/v1/ecosystem/shipments",
        headers=exp_h,
        json={
            "shipment_name": "Cardamom INMAA -> DEHAM",
            "cargo_name": "Cardamom",
            "origin": "Chennai, India",
            "destination": "Hamburg, Germany",
            "origin_port": "Chennai Port (INMAA)",
            "destination_port": "Port of Hamburg (DEHAM)",
            "transport_mode": "SEA_FREIGHT",
        },
    ).json()
    shipment_id = ship["shipment_id"]
    client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/assign",
        headers=exp_h,
        json={"provider_id": sl["provider"]["provider_id"], "category": "shipping_line"},
    )
    client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/tasks",
        headers=exp_h,
        json={"title": "Confirm Vessel Loading", "assigned_role": "shipping_line"},
    )

    # Partner API key issuance & usage
    key_resp = client.post("/api/v1/partner-api/keys", headers=sl_h)
    assert key_resp.status_code == 200, key_resp.text
    api_key = key_resp.json()["api_key"]
    other_key = client.post("/api/v1/partner-api/keys", headers=other_h).json()["api_key"]

    # Missing/tampered X-API-Key -> 401/403
    assert client.get("/api/v1/partner-api/tasks").status_code == 401
    assert client.get("/api/v1/partner-api/tasks", headers={"X-API-Key": api_key + "bad"}).status_code == 403

    # Assigned partner lists tasks, posts milestone & document ref
    tasks = client.get("/api/v1/partner-api/tasks", headers={"X-API-Key": api_key})
    assert tasks.status_code == 200
    assert len(tasks.json()) == 1

    # Unassigned partner cannot push milestone (403)
    assert (
        client.post(
            f"/api/v1/partner-api/shipments/{shipment_id}/milestones",
            headers={"X-API-Key": other_key},
            json={"stage": "VESSEL_LOADED", "notes": "Unauthorized"},
        ).status_code
        == 403
    )

    # CarrierSync (MockCarrierAdapter, simulated=true) advances milestone cleanly
    sync = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/carrier-sync",
        headers=sl_h,
    )
    assert sync.status_code == 200, sync.text
    assert sync.json()["simulated"] is True
    assert sync.json()["applied_milestone"] == "BOOKING_CONFIRMED"

    # Partner API milestone & document ref
    ms = client.post(
        f"/api/v1/partner-api/shipments/{shipment_id}/milestones",
        headers={"X-API-Key": api_key},
        json={"stage": "VESSEL_LOADED", "notes": "Loaded via Partner API"},
    )
    assert ms.status_code == 200
    assert ms.json()["current_milestone"] == "VESSEL_LOADED"

    doc_ref = client.post(
        f"/api/v1/partner-api/shipments/{shipment_id}/document-refs",
        headers={"X-API-Key": api_key},
        json={
            "document_type": "bill_of_lading",
            "file_name": "bl_123.pdf",
            "mime_type": "application/pdf",
            "file_size_bytes": 1024,
            "summary": "B/L via Partner API",
        },
    )
    assert doc_ref.status_code == 201, doc_ref.text

    # Revoking key by bumping PARTNER_API_KEY_VERSION blocks old key
    monkeypatch.setenv("PARTNER_API_KEY_VERSION", "2")
    assert client.get("/api/v1/partner-api/tasks", headers={"X-API-Key": api_key}).status_code == 403
