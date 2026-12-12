"""Phase 4 tests: GSTIN/IEC format validators, port/lane/cargo filters, typed service requests, accept-to-task, contact invites."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from fastapi.testclient import TestClient

from app.api import create_app, create_signed_user_token, get_data_loader
from app.data_loader import LogisticsDataLoader
from app.ecosystem.ecosystem_schemas import validate_gstin_format, validate_iec_format
from app.schemas import StakeholderRole


def _build_client(tmp_path: Path, monkeypatch) -> tuple[TestClient, LogisticsDataLoader]:
    monkeypatch.setenv("USER_AUTH_SECRET", "phase4-discovery-test-secret-0123456789")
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


def _compute_valid_gstin(prefix14: str) -> str:
    chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    factor = 1
    total = 0
    for ch in prefix14:
        cp = chars.index(ch)
        d = cp * factor
        factor = 2 if factor == 1 else 1
        total += (d // 36) + (d % 36)
    return prefix14 + chars[(36 - (total % 36)) % 36]


def test_gstin_iec_validators_and_admin_only_verified(tmp_path: Path, monkeypatch) -> None:
    valid_gstin = _compute_valid_gstin("33AABCU9603R1Z")
    bad_gstin = valid_gstin[:-1] + ("0" if valid_gstin[-1] != "0" else "1")
    assert validate_gstin_format(valid_gstin) is True
    assert validate_gstin_format(bad_gstin) is False
    assert validate_gstin_format("INVALID") is False
    assert validate_iec_format("AAACC1234D") is True
    assert validate_iec_format("SHORT") is False

    client, _ = _build_client(tmp_path, monkeypatch)
    cb_h, cb = _register(
        client,
        {
            "name": "CHA One",
            "company": "Madras CHA Logistics",
            "email": "cha@madras.com",
            "password": "Password123!",
            "role": "customs_broker",
            "location": "Chennai Port (INMAA)",
            "trade_lanes": ["India -> Germany"],
            "supported_cargo_types": ["General Cargo"],
            "services_offered": ["Export Customs"],
        },
    )

    # Submit valid GSTIN + IEC -> FORMAT_VALID, NOT VERIFIED
    sub = client.post(
        "/api/v1/ecosystem/providers/me/verification",
        headers=cb_h,
        json={
            "registration_number": "AAACC1234D",
            "tax_id": valid_gstin,
            "verification_notes": "CHA Licence: MAA/CHA/2026/001",
            "document_references": ["DOC-CHA-1"],
        },
    )
    assert sub.status_code == 200, sub.text
    p_data = sub.json()
    assert p_data["gstin_format_valid"] is True
    assert p_data["iec_format_valid"] is True
    assert p_data["format_validation_status"] == "FORMAT_VALID"
    assert p_data["verification_status"] == "pending_verification"

    # Filter by port, trade_lane, cargo_type -> rating & response_time_hours remain None
    listed = client.get(
        "/api/v1/ecosystem/providers",
        params={"port": "Chennai", "trade_lane": "Germany", "cargo_type": "General Cargo"},
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    prov = listed.json()["providers"][0]["provider"]
    assert prov["format_validation_status"] == "FORMAT_VALID"
    assert prov["rating"] is None
    assert prov["response_time_hours"] is None

    # Only admin sets VERIFIED
    adm_h = {"Authorization": f"Bearer {create_signed_user_token('USR-ADM-1', role=StakeholderRole.ADMIN)}"}
    ver = client.post(
        f"/api/v1/admin/providers/{cb['provider']['provider_id']}/verify",
        headers=adm_h,
        json={"decision": "verified", "notes": "Approved"},
    )
    assert ver.status_code == 200
    assert ver.json()["format_validation_status"] == "VERIFIED"
    assert ver.json()["verification_status"] == "verified"


def test_typed_service_requests_accept_to_task_and_contact_invite(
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
    outsider_h, _ = _register(
        client,
        {
            "name": "Outsider",
            "company": "Other Co",
            "email": "out@other.com",
            "password": "Password123!",
            "role": "exporter",
        },
    )
    tr_h, tr = _register(
        client,
        {
            "name": "Transporter One",
            "company": "Deccan Haulage",
            "email": "tr@deccan.com",
            "password": "Password123!",
            "role": "transporter",
            "location": "Chennai",
            "services_offered": ["Container Haulage"],
        },
    )
    wh_h, wh = _register(
        client,
        {
            "name": "Warehouse One",
            "company": "Chennai CFS Hub",
            "email": "wh@chennaicfs.com",
            "password": "Password123!",
            "role": "warehouse",
            "location": "Chennai",
            "services_offered": ["Bonded Warehousing"],
        },
    )

    ship = client.post(
        "/api/v1/ecosystem/shipments",
        headers=exp_h,
        json={
            "shipment_name": "Pepper INMAA -> DEHAM",
            "cargo_name": "Black Pepper",
            "origin": "Chennai, India",
            "destination": "Hamburg, Germany",
            "origin_port": "Chennai Port (INMAA)",
            "destination_port": "Port of Hamburg (DEHAM)",
            "transport_mode": "SEA_FREIGHT",
        },
    ).json()
    shipment_id = ship["shipment_id"]

    # TRANSPORT request missing pickup/drop -> 400
    bad_tr = client.post(
        "/api/v1/ecosystem/service-requests",
        headers=exp_h,
        json={
            "shipment_id": shipment_id,
            "service_category": "cargo_transportation",
            "provider_id": tr["provider"]["provider_id"],
            "required_service_date": "2026-12-20",
            "request_type": "TRANSPORT",
        },
    )
    assert bad_tr.status_code == 400

    # WAREHOUSING request missing storage_type/days -> 400
    bad_wh = client.post(
        "/api/v1/ecosystem/service-requests",
        headers=exp_h,
        json={
            "shipment_id": shipment_id,
            "service_category": "warehousing",
            "provider_id": wh["provider"]["provider_id"],
            "required_service_date": "2026-12-20",
            "request_type": "WAREHOUSING",
        },
    )
    assert bad_wh.status_code == 400

    # Valid TRANSPORT request -> accept adds transporter as participant & creates assigned task
    ok_tr = client.post(
        "/api/v1/ecosystem/service-requests",
        headers=exp_h,
        json={
            "shipment_id": shipment_id,
            "service_category": "cargo_transportation",
            "provider_id": tr["provider"]["provider_id"],
            "required_service_date": "2026-12-20",
            "request_type": "TRANSPORT",
            "pickup_location": "Coimbatore ICD",
            "drop_location": "Chennai Port (INMAA)",
        },
    )
    assert ok_tr.status_code == 201, ok_tr.text
    tr_req_id = ok_tr.json()["request_id"]

    acc = client.post(
        f"/api/v1/ecosystem/service-requests/{tr_req_id}/respond",
        headers=tr_h,
        json={"action": "accept"},
    )
    assert acc.status_code == 200, acc.text

    exp_ov = client.get("/api/v1/ecosystem/overview", headers=exp_h).json()
    assert exp_ov["shipments"][0]["assigned_providers"]["transporter"]["provider_id"] == tr["provider"]["provider_id"]
    assert any(
        t["assigned_role"] == "transporter" and tr_req_id in t["description"]
        for t in exp_ov["shipment_tasks"]
    )

    # Contact invite: outsider -> 403, missing email & phone -> 400, valid -> 200 signed token
    assert (
        client.post(
            f"/api/v1/ecosystem/shipments/{shipment_id}/invite-contact",
            headers=outsider_h,
            json={"email": "partner@cha.com", "category": "customs_broker"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/ecosystem/shipments/{shipment_id}/invite-contact",
            headers=exp_h,
            json={"category": "customs_broker"},
        ).status_code
        == 400
    )
    inv = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/invite-contact",
        headers=exp_h,
        json={"email": "partner@cha.com", "category": "customs_broker", "recipient_name": "Harbour CHA"},
    )
    assert inv.status_code == 200, inv.text
    assert inv.json()["invite_token"]
    assert inv.json()["contact"] == "partner@cha.com"
