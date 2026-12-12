"""Regression tests for Freight Forwarder Recommendation Engine Audit (Scenarios A-E & edge cases)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.api import create_app, create_signed_user_token, get_data_loader
from app.data_loader import LogisticsDataLoader
from app.schemas import StakeholderRole


def _build_client(tmp_path: Path, monkeypatch) -> TestClient:
    monkeypatch.setenv("USER_AUTH_SECRET", "rec-audit-test-secret-0123456789")
    monkeypatch.setenv("APP_ENV", "development")
    loader = LogisticsDataLoader(backend="json", state_dir=tmp_path / "state")
    app = create_app()
    app.dependency_overrides[get_data_loader] = lambda: loader
    return TestClient(app)


def test_five_scenarios_and_non_route_provider_not_recommended(
    tmp_path: Path, monkeypatch
) -> None:
    client = _build_client(tmp_path, monkeypatch)
    adm_h = {"Authorization": f"Bearer {create_signed_user_token('USR-ADM-1', role=StakeholderRole.ADMIN)}"}
    assert client.post("/api/v1/ecosystem/demo-providers/seed", headers=adm_h).status_code == 200

    # A. Chennai -> Hamburg, Sea, Agricultural & Food Products
    a = client.get(
        "/api/v1/ecosystem/providers",
        params={
            "category": "freight_forwarder",
            "origin": "Chennai Port (INMAA)",
            "destination": "Port of Hamburg (DEHAM)",
            "transport_mode": "SEA_FREIGHT",
            "cargo_type": "Agricultural & Food Products",
        },
    ).json()
    assert a["total"] >= 1
    assert a["providers"][0]["is_recommended"] is True
    assert a["providers"][0]["match_score"] <= 100

    # B. Chennai -> Singapore, Sea, General Cargo: non-route provider has location=0 & is_recommended=False
    b = client.get(
        "/api/v1/ecosystem/providers",
        params={
            "category": "freight_forwarder",
            "origin": "Chennai Port (INMAA)",
            "destination": "Singapore (SGSIN)",
            "transport_mode": "SEA_FREIGHT",
            "cargo_type": "General Cargo",
        },
    ).json()
    for item in b["providers"]:
        if item["score_breakdown"]["location"] == 0.0:
            assert item["is_recommended"] is False

    # C. Chennai -> Dubai, Air, Agricultural & Food Products
    c = client.get(
        "/api/v1/ecosystem/providers",
        params={
            "category": "freight_forwarder",
            "origin": "Chennai International Airport (MAA)",
            "destination": "Dubai International Airport (DXB)",
            "transport_mode": "AIR_FREIGHT",
            "cargo_type": "Agricultural & Food Products",
        },
    ).json()
    assert c["total"] >= 1
    assert c["providers"][0]["is_recommended"] is True

    # D. Chennai -> Hamburg, Sea, Refrigerated Cargo (normalized to temperature-controlled cargo)
    d = client.get(
        "/api/v1/ecosystem/providers",
        params={
            "category": "freight_forwarder",
            "origin": "Chennai Port (INMAA)",
            "destination": "Port of Hamburg (DEHAM)",
            "transport_mode": "SEA_FREIGHT",
            "cargo_type": "Refrigerated Cargo",
        },
    ).json()
    assert d["total"] >= 1
    assert d["providers"][0]["is_recommended"] is True

    # E. Unsupported destination port
    e = client.get(
        "/api/v1/ecosystem/providers",
        params={
            "category": "freight_forwarder",
            "origin": "Chennai Port (INMAA)",
            "destination": "Port of Ulaanbaatar (MNULN)",
            "transport_mode": "SEA_FREIGHT",
            "cargo_type": "General Cargo",
        },
    ).json()
    for item in e["providers"]:
        if item["score_breakdown"]["location"] == 0.0:
            assert item["is_recommended"] is False


def test_duplicate_provider_prevention_and_unavailable_not_recommended(
    tmp_path: Path, monkeypatch
) -> None:
    client = _build_client(tmp_path, monkeypatch)
    reg_payload = {
        "company_name": "Kaveri Ocean Freight",
        "category": "freight_forwarder",
        "location": "Chennai, India",
        "country": "India",
        "services_offered": ["Ocean Freight"],
        "supported_modes": ["SEA_FREIGHT"],
        "trade_lanes": ["Chennai -> Hamburg"],
        "supported_cargo_types": ["General Cargo"],
        "is_available": False,
        "contact_name": "Ravi",
        "contact_email": "ravi@kaveri.com",
    }
    r1 = client.post("/api/v1/ecosystem/providers/register", json=reg_payload)
    assert r1.status_code == 201, r1.text
    # Duplicate registration prevented (400)
    r2 = client.post("/api/v1/ecosystem/providers/register", json=reg_payload)
    assert r2.status_code == 400

    # Unavailable provider is NOT recommended even if route matches
    listed = client.get(
        "/api/v1/ecosystem/providers",
        params={
            "category": "freight_forwarder",
            "origin": "Chennai",
            "destination": "Hamburg",
            "transport_mode": "SEA_FREIGHT",
            "cargo_type": "General Cargo",
        },
    ).json()
    assert listed["total"] == 1
    assert listed["providers"][0]["is_recommended"] is False
