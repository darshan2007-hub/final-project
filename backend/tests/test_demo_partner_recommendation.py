"""Regression tests for Static Demo Provider Dataset & AI Smart Partner Recommendation."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Dict

import pytest
from fastapi.testclient import TestClient

from app.api import create_app, create_signed_user_token, get_data_loader
from app.data_loader import LogisticsDataLoader
from app.ecosystem.demo_providers import build_static_demo_providers
from app.ecosystem.ecosystem_schemas import VerificationStatusEnum
from app.ecosystem.ecosystem_service import EcosystemService, EcosystemValidationError
from app.schemas import StakeholderRole


def _admin_headers() -> Dict[str, str]:
    token = create_signed_user_token("USR-ADM-TEST", role=StakeholderRole.ADMIN)
    return {"Authorization": f"Bearer {token}"}


def _build_client(tmp_path: Path, monkeypatch) -> tuple[TestClient, LogisticsDataLoader]:
    monkeypatch.setenv("USER_AUTH_SECRET", "demo-provider-test-secret-0123456789")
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


def test_static_demo_dataset_structure_and_fictional_guards() -> None:
    providers = build_static_demo_providers()
    assert len(providers) == 27

    counts = Counter(p.category.value for p in providers)
    assert counts["freight_forwarder"] == 5
    assert counts["customs_broker"] == 4
    assert counts["transporter"] == 5
    assert counts["warehouse"] == 4
    assert counts["shipping_line"] == 3
    assert counts["airline"] == 3
    assert counts["ground_handler"] == 3

    expected_cities = {
        "Chennai",
        "Mumbai",
        "Delhi",
        "Bengaluru",
        "Coimbatore",
        "Hyderabad",
        "Kochi",
        "Kolkata",
        "Ahmedabad",
        "Visakhapatnam",
        "Tuticorin",
    }
    covered_cities = set()
    covered_cargo = set()
    for p in providers:
        assert p.is_demo is True
        assert p.rating_is_demo is True
        assert p.verification_status == VerificationStatusEnum.UNVERIFIED
        assert p.verification_label == "DEMO / NOT VERIFIED"
        assert p.contact_email.endswith("@demo.logiconnect.invalid")
        assert "Demo" in p.company_name
        assert p.description
        assert p.indicative_pricing_note
        covered_cities.add(p.location)
        covered_cities.update(p.service_locations)
        covered_cargo.update(p.supported_cargo_types)

    assert expected_cities.issubset(covered_cities)

    expected_11_cargo = {
        "Agricultural & Food Products",
        "Perishable Cargo",
        "Temperature-Controlled Cargo",
        "Dangerous Goods",
        "Fragile Cargo",
        "General Cargo",
        "Industrial Machinery & Components",
        "Pharmaceuticals & Medical Supplies",
        "Textiles & Apparel",
        "Electronics & Energy Systems",
        "Chemicals & Specialty Materials",
    }
    assert expected_11_cargo.issubset(covered_cargo)


def test_seed_idempotency_preserves_real_accounts_and_blocks_production(
    tmp_path: Path, monkeypatch
) -> None:
    client, loader = _build_client(tmp_path, monkeypatch)

    # Clean start starts with zero providers
    assert client.get("/api/v1/ecosystem/providers").json()["total"] == 0

    # Register a genuine provider account first
    _, real_ff = _register(
        client,
        {
            "name": "Ananya Iyer",
            "email": "real@chennaifreight.in",
            "password": "Password123",
            "company": "Chennai Real Logistics Pvt Ltd",
            "role": "freight_forwarder",
            "location": "Chennai",
            "country": "India",
            "supported_modes": ["SEA_FREIGHT"],
            "trade_lanes": ["Chennai - Singapore"],
            "supported_cargo_types": ["Perishable Cargo"],
        },
    )
    assert client.get("/api/v1/ecosystem/providers").json()["total"] == 1

    # Seed twice via API -> 27 added first, 0 added second, real provider kept
    res1 = client.post("/api/v1/ecosystem/demo-providers/seed", headers=_admin_headers())
    assert res1.status_code == 200, res1.text
    assert res1.json()["inserted"] == 27
    assert res1.json()["total_demo_providers"] == 27
    assert res1.json()["total_providers"] == 28

    res2 = client.post("/api/v1/ecosystem/demo-providers/seed", headers=_admin_headers())
    assert res2.status_code == 200, res2.text
    assert res2.json()["inserted"] == 0
    assert res2.json()["skipped_existing"] == 27
    assert res2.json()["total_providers"] == 28

    # Clear demo providers -> leaves genuine provider intact
    cleared = client.delete("/api/v1/ecosystem/demo-providers", headers=_admin_headers())
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["removed"] == 27
    assert cleared.json()["remaining_providers"] == 1
    remaining = client.get("/api/v1/ecosystem/providers").json()["providers"]
    assert remaining[0]["provider"]["company_name"] == "Chennai Real Logistics Pvt Ltd"
    assert remaining[0]["provider"]["user_id"] == real_ff["user"]["user_id"]

    # Production guard
    monkeypatch.setenv("APP_ENV", "production")
    assert client.post("/api/v1/ecosystem/demo-providers/seed", headers=_admin_headers()).status_code == 400
    service = EcosystemService(data_loader=loader)
    with pytest.raises(EcosystemValidationError, match="production"):
        service.seed_demo_providers()


def test_scenario_1_sea_export_perishable_chennai_to_singapore(
    tmp_path: Path, monkeypatch
) -> None:
    client, _ = _build_client(tmp_path, monkeypatch)
    assert client.post("/api/v1/ecosystem/demo-providers/seed", headers=_admin_headers()).status_code == 200

    resp = client.get(
        "/api/v1/ecosystem/providers",
        params={
            "origin": "Chennai Port (INMAA)",
            "destination": "Singapore (SGSIN)",
            "cargo_type": "Perishable Cargo",
            "transport_mode": "SEA_FREIGHT",
        },
    )
    assert resp.status_code == 200, resp.text
    matches = resp.json()["providers"]
    assert len(matches) >= 3

    categories = {m["provider"]["category"] for m in matches}
    assert "freight_forwarder" in categories
    assert "shipping_line" in categories
    assert "airline" not in categories
    assert "ground_handler" not in categories

    for m in matches:
        p = m["provider"]
        assert "Perishable Cargo" in p["supported_cargo_types"]
        assert "SEA_FREIGHT" in p["supported_modes"]
        assert p["verification_status"] == "unverified"
        assert p["is_demo"] is True
        assert any("Perishable" in reason or "cargo category" in reason.lower() for reason in m["match_reasons"])


def test_scenario_2_air_export_pharma_mumbai_to_dubai(
    tmp_path: Path, monkeypatch
) -> None:
    client, _ = _build_client(tmp_path, monkeypatch)
    assert client.post("/api/v1/ecosystem/demo-providers/seed", headers=_admin_headers()).status_code == 200

    resp = client.get(
        "/api/v1/ecosystem/providers",
        params={
            "origin": "Mumbai Airport (BOM)",
            "destination": "Dubai (DXB)",
            "cargo_type": "Pharmaceuticals & Medical Supplies",
            "transport_mode": "AIR_FREIGHT",
            "special_handling": "Temperature monitoring",
        },
    )
    assert resp.status_code == 200, resp.text
    matches = resp.json()["providers"]
    assert len(matches) >= 3

    categories = {m["provider"]["category"] for m in matches}
    assert "freight_forwarder" in categories
    assert "airline" in categories
    assert "ground_handler" in categories
    assert "shipping_line" not in categories

    for m in matches:
        p = m["provider"]
        assert "Pharmaceuticals & Medical Supplies" in p["supported_cargo_types"]
        assert "AIR_FREIGHT" in p["supported_modes"]
        assert m["match_score"] > 0


def test_scenario_3_road_transport_industrial_machinery_coimbatore_to_mumbai(
    tmp_path: Path, monkeypatch
) -> None:
    client, _ = _build_client(tmp_path, monkeypatch)
    assert client.post("/api/v1/ecosystem/demo-providers/seed", headers=_admin_headers()).status_code == 200

    resp = client.get(
        "/api/v1/ecosystem/providers",
        params={
            "origin": "Coimbatore",
            "destination": "Mumbai",
            "cargo_type": "Industrial Machinery & Components",
            "transport_mode": "ROAD_TRANSPORT",
            "weight_kg": 18000,
        },
    )
    assert resp.status_code == 200, resp.text
    matches = resp.json()["providers"]
    assert len(matches) >= 1

    for m in matches:
        p = m["provider"]
        assert p["category"] == "transporter"
        assert "Industrial Machinery & Components" in p["supported_cargo_types"]
        assert p["max_vehicle_capacity_kg"] >= 18000
        assert any("capacity" in r.lower() or "transporter" in r.lower() for r in m["match_reasons"])

    # Heavy weight 35,000 kg should filter out lighter 16-24t fleets
    heavy_resp = client.get(
        "/api/v1/ecosystem/providers",
        params={
            "origin": "Coimbatore",
            "destination": "Mumbai",
            "cargo_type": "Industrial Machinery & Components",
            "transport_mode": "ROAD_TRANSPORT",
            "weight_kg": 35000,
        },
    )
    assert heavy_resp.status_code == 200
    heavy_matches = heavy_resp.json()["providers"]
    assert len(heavy_matches) >= 1
    assert len(heavy_matches) <= len(matches)
    assert all((m["provider"]["max_vehicle_capacity_kg"] or 0) >= 35000 for m in heavy_matches)
    assert any(m["provider"]["provider_id"] == "PRV-DEMO-TR01" for m in heavy_matches)


def test_scenario_4_customs_broker_match_and_service_request_dispatch(
    tmp_path: Path, monkeypatch
) -> None:
    client, _ = _build_client(tmp_path, monkeypatch)
    assert client.post("/api/v1/ecosystem/demo-providers/seed", headers=_admin_headers()).status_code == 200

    exp_hdr, _ = _register(
        client,
        {
            "name": "Karthik Exporter",
            "email": "karthik@textileexport.in",
            "password": "Password123",
            "company": "Tiruppur Textile Exports",
            "role": "exporter",
            "location": "Chennai",
            "country": "India",
        },
    )

    # Create shipment
    create_resp = client.post(
        "/api/v1/ecosystem/shipments",
        headers=exp_hdr,
        json={
            "shipment_id": "SHP-DEMO-SCEN4",
            "transport_mode": "SEA_FREIGHT",
            "shipment_name": "Tiruppur Apparel Export",
            "origin": "Tiruppur, Tamil Nadu",
            "origin_port": "Chennai Port (INMAA)",
            "destination": "Hamburg, Germany",
            "destination_port": "Port of Hamburg (DEHAM)",
            "cargo_name": "Cotton knitted garments",
            "cargo_type": "Textiles & Apparel",
            "hs_code": "61091000",
            "packages_count": 120,
            "gross_weight_kg": 4200,
            "cargo_ready_date": "2026-12-20",
            "required_service_date": "2026-12-24",
            "container_type": "20ft Dry Container",
            "service_mode_detail": "FCL",
            "container_quantity": 1,
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    shipment_id = create_resp.json()["shipment_id"]

    # Query recommended customs brokers for Chennai + Textiles
    cb_resp = client.get(
        "/api/v1/ecosystem/providers",
        params={
            "origin": "Chennai",
            "cargo_type": "Textiles & Apparel",
            "service_category": "customs_clearance",
        },
    )
    assert cb_resp.status_code == 200
    cb_matches = cb_resp.json()["providers"]
    assert len(cb_matches) >= 1
    assert all(m["provider"]["category"] == "customs_broker" for m in cb_matches)
    chosen_broker = cb_matches[0]["provider"]["provider_id"]

    # Send real service request to matched customs broker
    req_resp = client.post(
        "/api/v1/ecosystem/service-requests",
        headers=exp_hdr,
        json={
            "shipment_id": shipment_id,
            "service_category": "customs_clearance",
            "provider_id": chosen_broker,
            "required_service_date": "2026-12-22",
            "additional_instructions": "Verify Shipping Bill & Drawback classification.",
        },
    )
    assert req_resp.status_code == 201, req_resp.text
    assert req_resp.json()["provider_id"] == chosen_broker


def test_strict_cargo_exclusion_no_general_cargo_catch_all(
    tmp_path: Path, monkeypatch
) -> None:
    client, _ = _build_client(tmp_path, monkeypatch)
    assert client.post("/api/v1/ecosystem/demo-providers/seed", headers=_admin_headers()).status_code == 200

    resp = client.get(
        "/api/v1/ecosystem/providers",
        params={"cargo_type": "Dangerous Goods"},
    )
    assert resp.status_code == 200
    matches = resp.json()["providers"]
    assert len(matches) >= 1
    for m in matches:
        assert "Dangerous Goods" in m["provider"]["supported_cargo_types"]
