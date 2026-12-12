"""End-to-end test: Freight Forwarder incomplete profile diagnostics, capability update, and discovery."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from fastapi.testclient import TestClient

from app.api import create_app, get_data_loader
from app.data_loader import LogisticsDataLoader


def _build_client(tmp_path: Path, monkeypatch) -> TestClient:
    monkeypatch.setenv("USER_AUTH_SECRET", "onboarding-discovery-test-secret-0123456789")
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


def test_incomplete_forwarder_diagnostics_and_capability_onboarding_flow(
    tmp_path: Path, monkeypatch
) -> None:
    client = _build_client(tmp_path, monkeypatch)

    # 1. One registered Exporter and one registered Freight Forwarder (with minimal default profile)
    exp_h, _ = _register(
        client,
        {
            "name": "Exporter One",
            "company": "Nilgiri Exports",
            "email": "exp@nilgiri.com",
            "password": "Password123!",
            "role": "exporter",
        },
    )
    ff_h, ff = _register(
        client,
        {
            "name": "Forwarder One",
            "company": "Coromandel Global Freight",
            "email": "ff@coromandel.com",
            "password": "Password123!",
            "role": "freight_forwarder",
        },
    )
    assert ff["provider"]["profile_complete"] is False
    assert "trade_lanes" in ff["provider"]["missing_profile_fields"]

    # 2. Exporter creates Chennai -> Hamburg Sea Freight Agricultural & Food Products shipment
    ship = client.post(
        "/api/v1/ecosystem/shipments",
        headers=exp_h,
        json={
            "shipment_name": "Pepper Lot INMAA -> DEHAM",
            "cargo_name": "Black Pepper",
            "cargo_type": "Agricultural & Food Products",
            "origin": "Chennai, India",
            "destination": "Hamburg, Germany",
            "origin_port": "Chennai Port (INMAA)",
            "destination_port": "Port of Hamburg (DEHAM)",
            "transport_mode": "SEA_FREIGHT",
        },
    )
    assert ship.status_code == 201, ship.text

    # 3. Before capability configuration: hard filter excludes forwarder, diagnostic explains why
    res_before = client.get(
        "/api/v1/ecosystem/providers",
        params={
            "category": "freight_forwarder",
            "transport_mode": "SEA_FREIGHT",
            "cargo_type": "Agricultural & Food Products",
            "origin": "Chennai Port (INMAA)",
            "destination": "Port of Hamburg (DEHAM)",
        },
    )
    assert res_before.status_code == 200
    b_json = res_before.json()
    assert b_json["total"] == 0
    assert len(b_json["unmatched_registered_providers"]) == 1
    diag = b_json["unmatched_registered_providers"][0]
    assert diag["company_name"] == "Coromandel Global Freight"
    assert diag["profile_complete"] is False
    assert "trade_lanes" in diag["missing_profile_fields"]
    assert any("Incomplete provider profile" in r for r in diag["exclusion_reasons"])

    # 4. Freight Forwarder configures capabilities via PUT /api/v1/auth/profile
    upd = client.put(
        "/api/v1/auth/profile",
        headers=ff_h,
        json={
            "supported_modes": ["SEA_FREIGHT", "AIR_FREIGHT"],
            "supported_cargo_types": ["Agricultural & Food Products", "General Cargo"],
            "service_locations": [
                "Chennai Port (INMAA)",
                "Port of Hamburg (DEHAM)",
                "Singapore (SGSIN)",
            ],
            "operating_regions": ["Chennai", "Hamburg", "Singapore"],
            "trade_lanes": ["Chennai -> Hamburg", "Chennai -> Singapore"],
            "services_offered": ["Ocean Freight", "Air Freight", "Export Consolidation"],
            "special_handling_capabilities": ["Phytosanitary inspection", "Moisture barrier"],
            "max_vehicle_capacity_kg": 28000,
            "is_available": True,
            "availability_note": "Weekly FCL/LCL sailings from Chennai",
        },
    )
    assert upd.status_code == 200, upd.text
    assert upd.json()["provider"]["profile_complete"] is True
    assert upd.json()["provider"]["missing_profile_fields"] == []

    # 5. Exporter queries again -> Forwarder appears & is recommended with accurate score breakdown
    res_after = client.get(
        "/api/v1/ecosystem/providers",
        params={
            "category": "freight_forwarder",
            "transport_mode": "SEA_FREIGHT",
            "cargo_type": "Agricultural & Food Products",
            "origin": "Chennai Port (INMAA)",
            "destination": "Port of Hamburg (DEHAM)",
        },
    )
    assert res_after.status_code == 200
    a_json = res_after.json()
    assert a_json["total"] == 1
    assert a_json["unmatched_registered_providers"] == []
    match = a_json["providers"][0]
    assert match["provider"]["company_name"] == "Coromandel Global Freight"
    assert match["provider"]["profile_complete"] is True
    assert match["is_recommended"] is True
    assert match["match_score"] == 90
    assert match["score_breakdown"]["location"] == 40.0
    assert match["score_breakdown"]["cargo"] == 20.0
    assert match["score_breakdown"]["mode"] == 15.0
    assert match["score_breakdown"]["service"] == 10.0
    assert match["score_breakdown"]["availability"] == 5.0
