"""Phase 2 tests: derived document checklist, invoice vs packing list cross-check, and matching score breakdown."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from fastapi.testclient import TestClient

from app.api import create_app, create_signed_user_token, get_data_loader
from app.data_loader import LogisticsDataLoader
from app.schemas import StakeholderRole


def _build_client(tmp_path: Path, monkeypatch) -> tuple[TestClient, LogisticsDataLoader]:
    monkeypatch.setenv("USER_AUTH_SECRET", "phase2-docs-matching-test-secret-0123456789")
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


def test_document_checklist_and_cross_document_check(tmp_path: Path, monkeypatch) -> None:
    client, _ = _build_client(tmp_path, monkeypatch)
    exp_h, _ = _register(
        client,
        {
            "name": "Exporter One",
            "company": "Kaveri Exports",
            "email": "exp@kaveri.com",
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
    ff_h, ff = _register(
        client,
        {
            "name": "Forwarder One",
            "company": "Coromandel Freight",
            "email": "ff@coromandel.com",
            "password": "Password123!",
            "role": "freight_forwarder",
            "location": "Chennai",
            "services_offered": ["Ocean Freight"],
        },
    )

    ship = client.post(
        "/api/v1/ecosystem/shipments",
        headers=exp_h,
        json={
            "shipment_name": "Turmeric Export",
            "cargo_name": "Turmeric Powder",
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
        json={"provider_id": ff["provider"]["provider_id"], "category": "freight_forwarder"},
    )

    # Permission check + identical 403 for unknown vs unauthorized
    c_unauth = client.get(f"/api/v1/ecosystem/shipments/{shipment_id}/documents/checklist", headers=outsider_h)
    c_unknown = client.get("/api/v1/ecosystem/shipments/SHP-NOPE/documents/checklist", headers=outsider_h)
    assert c_unauth.status_code == 403
    assert c_unknown.status_code == 403
    assert c_unauth.json() == c_unknown.json()

    # Initial checklist -> all missing
    chk0 = client.get(f"/api/v1/ecosystem/shipments/{shipment_id}/documents/checklist", headers=exp_h)
    assert chk0.status_code == 200
    assert chk0.json()["counts"]["missing"] >= 1
    assert chk0.json()["counts"]["uploaded"] == 0

    # Initial cross-check -> insufficient_data
    cc0 = client.get(f"/api/v1/ecosystem/shipments/{shipment_id}/documents/cross-check", headers=exp_h)
    assert cc0.status_code == 200
    assert cc0.json()["status"] == "insufficient_data"

    # Upload matching Commercial Invoice & Packing List (.txt)
    inv_bytes = (
        b"Commercial Invoice\n"
        b"Consignee: Rheinland Botanicals GmbH\n"
        b"HS Code: 091030\n"
        b"Gross Weight: 2400 kg\n"
    )
    pkl_bytes = (
        b"Packing List\n"
        b"Consignee: Rheinland Botanicals GmbH\n"
        b"HS Code: 091030\n"
        b"Gross Weight: 2420 kg\n"
    )
    inv_up = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/documents/upload",
        headers=exp_h,
        data={"document_type": "commercial_invoice"},
        files={"file": ("invoice.txt", inv_bytes, "text/plain")},
    )
    assert inv_up.status_code == 201, inv_up.text
    inv_id = inv_up.json()["document_id"]

    pkl_up = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/documents/upload",
        headers=exp_h,
        data={"document_type": "packing_list"},
        files={"file": ("packing_list.txt", pkl_bytes, "text/plain")},
    )
    assert pkl_up.status_code == 201, pkl_up.text
    pkl_id = pkl_up.json()["document_id"]

    # Checklist shows both uploaded
    chk1 = client.get(f"/api/v1/ecosystem/shipments/{shipment_id}/documents/checklist", headers=exp_h).json()
    by_type = {i["document_type"]: i for i in chk1["items"]}
    assert by_type["commercial_invoice"]["state"] == "uploaded"
    assert by_type["packing_list"]["state"] == "uploaded"

    # Cross-check -> matched
    cc1 = client.get(f"/api/v1/ecosystem/shipments/{shipment_id}/documents/cross-check", headers=exp_h)
    assert cc1.status_code == 200
    assert cc1.json()["status"] == "matched"
    assert cc1.json()["flags"] == []

    # Reject invoice, approve packing list -> checklist reflects rejected & approved
    rej = client.post(
        f"/api/v1/ecosystem/documents/{inv_id}/review",
        headers=ff_h,
        json={"status": "REJECTED", "review_note": "Weight mismatch"},
    )
    assert rej.status_code == 200
    appv = client.post(
        f"/api/v1/ecosystem/documents/{pkl_id}/review",
        headers=ff_h,
        json={"status": "APPROVED", "review_note": "OK"},
    )
    assert appv.status_code == 200
    chk2 = client.get(f"/api/v1/ecosystem/shipments/{shipment_id}/documents/checklist", headers=exp_h).json()
    by_type2 = {i["document_type"]: i for i in chk2["items"]}
    assert by_type2["commercial_invoice"]["state"] == "rejected"
    assert by_type2["packing_list"]["state"] == "approved"

    # Upload mismatched v2 Commercial Invoice -> mismatch_flagged on weight, consignee, hs_code; doc stays uploaded
    inv_bad = (
        b"Commercial Invoice\n"
        b"Consignee: Unrelated Trading Corp\n"
        b"HS Code: 850440\n"
        b"Gross Weight: 3900 kg\n"
    )
    inv_up2 = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/documents/upload",
        headers=exp_h,
        data={"document_type": "commercial_invoice"},
        files={"file": ("invoice_v2.txt", inv_bad, "text/plain")},
    )
    assert inv_up2.status_code == 201
    cc2 = client.get(f"/api/v1/ecosystem/shipments/{shipment_id}/documents/cross-check", headers=exp_h).json()
    assert cc2["status"] == "mismatch_flagged"
    flagged_fields = {f["field"] for f in cc2["flags"]}
    assert {"gross_weight", "consignee", "hs_code"}.issubset(flagged_fields)
    # Cross-check never modifies document status
    docs_after = client.get(f"/api/v1/ecosystem/shipments/{shipment_id}/documents", headers=exp_h).json()
    v2_doc = next(d for d in docs_after if d["document_id"] == inv_up2.json()["document_id"])
    assert v2_doc["status"] == "UPLOADED"


def test_provider_matching_hard_filters_score_breakdown_and_null_metrics(
    tmp_path: Path, monkeypatch
) -> None:
    client, _ = _build_client(tmp_path, monkeypatch)
    adm_h = {"Authorization": f"Bearer {create_signed_user_token('USR-ADM-1', role=StakeholderRole.ADMIN)}"}

    # Register two real forwarders: one verified, one unverified
    _, ff_verified = _register(
        client,
        {
            "name": "Verified Forwarder",
            "company": "Chennai Verified Sea Freight",
            "email": "vff@sea.com",
            "password": "Password123!",
            "role": "freight_forwarder",
            "location": "Chennai, India",
            "services_offered": ["Ocean Freight", "Customs Coordination"],
            "supported_modes": ["SEA_FREIGHT"],
            "trade_lanes": ["India -> Germany"],
            "supported_cargo_types": ["Agricultural & Food Products"],
        },
    )
    _, ff_unverified = _register(
        client,
        {
            "name": "Unverified Forwarder",
            "company": "Mumbai Unverified Sea Freight",
            "email": "uff@sea.com",
            "password": "Password123!",
            "role": "freight_forwarder",
            "location": "Mumbai, India",
            "services_offered": ["Ocean Freight"],
            "supported_modes": ["SEA_FREIGHT"],
            "trade_lanes": ["India -> Germany"],
            "supported_cargo_types": ["Agricultural & Food Products"],
        },
    )
    # Admin verifies only ff_verified
    v_res = client.post(
        f"/api/v1/admin/providers/{ff_verified['provider']['provider_id']}/verify",
        headers=adm_h,
        json={"decision": "verified", "notes": "Checked docs"},
    )
    assert v_res.status_code == 200

    # Hard filter require_verified=true excludes unverified provider
    res = client.get(
        "/api/v1/ecosystem/providers",
        params={
            "origin": "Chennai",
            "cargo_type": "Agricultural & Food Products",
            "transport_mode": "SEA_FREIGHT",
            "require_verified": "true",
        },
    )
    assert res.status_code == 200, res.text
    data = res.json()
    ids = [item["provider"]["provider_id"] for item in data["providers"]]
    assert ff_verified["provider"]["provider_id"] in ids
    assert ff_unverified["provider"]["provider_id"] not in ids

    # Check score_breakdown & null response_time_hours when no real response data exists
    match_item = data["providers"][0]
    assert "score_breakdown" in match_item
    assert match_item["score_breakdown"]["location"] > 0
    assert match_item["score_breakdown"]["cargo"] > 0
    assert match_item["score_breakdown"]["past_performance"] == 0.0
    assert match_item["score_breakdown"]["response_time"] == 0.0
    assert match_item["provider"]["response_time_hours"] is None
    assert match_item["provider"]["rating"] is None
