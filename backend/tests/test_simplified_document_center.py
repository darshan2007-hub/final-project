"""Tests for the Simplified Shipment Document Upload Center across all 6 roles."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from fastapi.testclient import TestClient

from app.api import create_app, get_data_loader, get_ecosystem_service
from app.data_loader import LogisticsDataLoader
from app.ecosystem.ecosystem_schemas import (
    ProviderAccount,
    ProviderCategory,
    RegisteredUserRecord,
    VerificationStatusEnum,
)
from app.ecosystem.ecosystem_service import _hash_password


def _build_client(tmp_path: Path, monkeypatch) -> TestClient:
    monkeypatch.setenv("USER_AUTH_SECRET", "doc-center-test-secret-0123456789")
    monkeypatch.setenv("APP_ENV", "development")
    loader = LogisticsDataLoader(backend="json", state_dir=tmp_path / "state")
    app = create_app()
    app.dependency_overrides[get_data_loader] = lambda: loader
    return TestClient(app)


def _provision_and_login(
    client: TestClient,
    *,
    role: str,
    category: ProviderCategory | None,
    email: str,
    company: str,
) -> tuple[Dict[str, str], str]:
    loader = client.app.dependency_overrides[get_data_loader]()
    svc = get_ecosystem_service(data_loader=loader)
    state = svc._load_state()
    pw_hash, pw_salt = _hash_password("Password123!")
    user_id = f"USR-{role[:3].upper()}-{len(state.users)+1}"
    provider_id = None
    if category is not None:
        provider_id = f"PRV-{role[:3].upper()}-{len(state.providers)+1}"
        state.providers.append(
            ProviderAccount(
                provider_id=provider_id,
                user_id=user_id,
                role=role,
                company_name=company,
                logo_initials="LC",
                category=category,
                location="Chennai",
                country="India",
                latitude=13.0827,
                longitude=80.2707,
                services_offered=[category.value],
                supported_modes=["SEA_FREIGHT", "AIR_FREIGHT"],
                operating_regions=["Chennai Port (INMAA)", "Port of Hamburg (DEHAM)"],
                trade_lanes=["INMAA -> DEHAM"],
                supported_cargo_types=["Agricultural & Food Products", "General Cargo"],
                contact_name=company,
                contact_email=email,
                contact_phone="",
                verification_status=VerificationStatusEnum.VERIFIED,
                is_available=True,
            )
        )
    state.users.append(
        RegisteredUserRecord(
            user_id=user_id,
            email=email,
            password_hash=pw_hash,
            password_salt=pw_salt,
            name=company,
            company=company,
            role=role,
            provider_id=provider_id,
        )
    )
    svc._save_state(state)

    login = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['token']}"}, user_id


def test_simplified_document_center_all_roles_ai_and_permissions(
    tmp_path: Path, monkeypatch
) -> None:
    client = _build_client(tmp_path, monkeypatch)

    exp_h, _ = _provision_and_login(
        client, role="exporter", category=None, email="exp@doc.com", company="Nilgiri Exports"
    )
    ff_h, _ = _provision_and_login(
        client, role="freight_forwarder", category=ProviderCategory.FREIGHT_FORWARDER, email="ff@doc.com", company="Coromandel FF"
    )
    cha_h, _ = _provision_and_login(
        client, role="customs_broker", category=ProviderCategory.CUSTOMS_BROKER, email="cha@doc.com", company="Deccan CHA"
    )
    tr_h, _ = _provision_and_login(
        client, role="transporter", category=ProviderCategory.TRANSPORTER, email="tr@doc.com", company="Kaveri Transport"
    )
    wh_h, _ = _provision_and_login(
        client, role="warehouse", category=ProviderCategory.WAREHOUSE, email="wh@doc.com", company="Ennore CFS"
    )
    sl_h, _ = _provision_and_login(
        client, role="shipping_line", category=ProviderCategory.SHIPPING_LINE, email="sl@doc.com", company="IndoOcean Line"
    )
    outsider_h, _ = _provision_and_login(
        client, role="exporter", category=None, email="outsider@doc.com", company="Outsider Co"
    )

    # Create shipment & assign all 5 partners
    shp_resp = client.post(
        "/api/v1/ecosystem/shipments",
        headers=exp_h,
        json={
            "shipment_name": "Pepper Export",
            "cargo_name": "Black Pepper",
            "cargo_type": "Agricultural & Food Products",
            "origin": "Chennai, India",
            "destination": "Hamburg, Germany",
            "origin_port": "Chennai Port (INMAA)",
            "destination_port": "Port of Hamburg (DEHAM)",
            "transport_mode": "SEA_FREIGHT",
            "gross_weight_kg": 4000,
        },
    )
    assert shp_resp.status_code == 201, shp_resp.text
    shipment_id = shp_resp.json()["shipment_id"]

    # Assign providers directly in state for clean test setup
    loader = client.app.dependency_overrides[get_data_loader]()
    svc = get_ecosystem_service(data_loader=loader)
    state = svc._load_state()
    shp = svc._find_shipment(state, shipment_id)
    from app.ecosystem.ecosystem_schemas import AssignedProviderSlot

    for prv in state.providers:
        shp.assigned_providers[prv.category.value] = AssignedProviderSlot(
            category=prv.category,
            provider_id=prv.provider_id,
            provider_user_id=prv.user_id,
            company_name=prv.company_name,
            assigned_by=shp.exporter_id,
        )
    svc._save_state(state)

    # 1. Exporter AI auto-classify upload (omitting document_type)
    ai_pdf_bytes = b"%PDF-1.4\nCommercial Invoice No: INV-2026-99\nOrigin: Chennai Port\nDestination: Hamburg\nTotal Value: USD 12500\n"
    up_ai = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/documents/upload",
        headers=exp_h,
        files={"file": ("commercial_invoice_lot1.pdf", ai_pdf_bytes, "application/pdf")},
        data={"summary": ""},
    )
    assert up_ai.status_code == 201, up_ai.text
    ai_doc = up_ai.json()
    assert ai_doc["document_type"] == "commercial_invoice"
    assert ai_doc["category"] == "Commercial Documents"
    assert ai_doc["ai_detected_type"] == "commercial_invoice"
    assert ai_doc["extracted_fields"].get("invoice_number") == "INV-2026-99"

    # 2. Role-specific uploads across all 6 roles
    role_uploads = [
        (exp_h, "product_certificate", "phyto.pdf", "Certificates & Others"),
        (ff_h, "freight_quotation_doc", "quote.pdf", "Commercial Documents"),
        (cha_h, "customs_declaration", "customs_dec.pdf", "Customs Documents"),
        (tr_h, "delivery_challan", "challan.pdf", "Pickup & Delivery Documents"),
        (wh_h, "goods_received_note", "grn.pdf", "Pickup & Delivery Documents"),
        (sl_h, "other_shipment_documents", "liner_note.pdf", "Certificates & Others"),
    ]
    created_ids = [ai_doc["document_id"]]
    for hdrs, dtype, fname, expected_cat in role_uploads:
        r = client.post(
            f"/api/v1/ecosystem/shipments/{shipment_id}/documents/upload",
            headers=hdrs,
            files={"file": (fname, b"%PDF-1.4 test content", "application/pdf")},
            data={"document_type": dtype},
        )
        assert r.status_code == 201, f"{dtype} failed: {r.text}"
        assert r.json()["category"] == expected_cat
        created_ids.append(r.json()["document_id"])

    # 3. Manual correction (PATCH) + Presigned URL + Access control + Delete
    patch_resp = client.patch(
        f"/api/v1/ecosystem/documents/{ai_doc['document_id']}",
        headers=exp_h,
        json={
            "document_type": "packing_list",
            "extracted_fields": {"package_count": "100"},
            "shared_categories": ["freight_forwarder", "customs_broker"],
        },
    )
    assert patch_resp.status_code == 200, patch_resp.text
    assert patch_resp.json()["document_type"] == "packing_list"
    assert patch_resp.json()["category"] == "Cargo Documents"
    assert patch_resp.json()["extracted_fields"]["package_count"] == "100"

    # Presigned URL works for authorized participant, denied for outsider
    presign_ok = client.get(
        f"/api/v1/ecosystem/documents/{ai_doc['document_id']}/presigned-url",
        headers=ff_h,
    )
    assert presign_ok.status_code == 200, presign_ok.text
    assert presign_ok.json()["url"]

    presign_denied = client.get(
        f"/api/v1/ecosystem/documents/{ai_doc['document_id']}/presigned-url",
        headers=outsider_h,
    )
    assert presign_denied.status_code == 403

    # Customs Broker can run AI document analysis on an uploaded document
    analyze_resp = client.post(
        f"/api/v1/ecosystem/documents/{ai_doc['document_id']}/analyze",
        headers=cha_h,
    )
    assert analyze_resp.status_code == 200, analyze_resp.text
    assert analyze_resp.json()["ai_processing_status"] in {"processed", "needs_review"}
    assert "field_comparison" in analyze_resp.json()

    # Outsider cannot delete; Exporter can delete
    del_denied = client.delete(
        f"/api/v1/ecosystem/documents/{created_ids[-1]}",
        headers=outsider_h,
    )
    assert del_denied.status_code == 403

    del_ok = client.delete(
        f"/api/v1/ecosystem/documents/{created_ids[-1]}",
        headers=exp_h,
    )
    assert del_ok.status_code == 200
