"""Tests for GET/PUT /api/v1/auth/profile validation and persistence across roles."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from fastapi.testclient import TestClient

from app.api import create_app, get_data_loader
from app.data_loader import LogisticsDataLoader


def _build_client(tmp_path: Path, monkeypatch) -> TestClient:
    monkeypatch.setenv("USER_AUTH_SECRET", "profile-settings-test-secret-0123456789")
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


def test_profile_requires_authentication(tmp_path: Path, monkeypatch) -> None:
    client = _build_client(tmp_path, monkeypatch)
    assert client.get("/api/v1/auth/profile").status_code == 401
    assert client.put("/api/v1/auth/profile", json={"timezone": "UTC"}).status_code == 401


def test_profile_validation_rejects_invalid_inputs_with_422(tmp_path: Path, monkeypatch) -> None:
    client = _build_client(tmp_path, monkeypatch)
    ff_h, _ = _register(
        client,
        {
            "name": "Forwarder Test",
            "company": "Bayline Logistics",
            "email": "ff-val@bayline.com",
            "password": "Password123!",
            "role": "freight_forwarder",
        },
    )

    # name shorter than min_length=2
    r_short_name = client.put("/api/v1/auth/profile", headers=ff_h, json={"name": "A"})
    assert r_short_name.status_code == 422

    # max_vehicle_capacity_kg <= 0
    r_zero_cap = client.put("/api/v1/auth/profile", headers=ff_h, json={"max_vehicle_capacity_kg": 0})
    assert r_zero_cap.status_code == 422

    # unknown extra field (extra="forbid")
    r_extra = client.put("/api/v1/auth/profile", headers=ff_h, json={"unknown_extra_field": "x"})
    assert r_extra.status_code == 422


def test_freight_forwarder_profile_and_preferences_persist(tmp_path: Path, monkeypatch) -> None:
    client = _build_client(tmp_path, monkeypatch)
    ff_h, _ = _register(
        client,
        {
            "name": "Forwarder One",
            "company": "Coromandel Global Freight",
            "email": "ff@coromandel.com",
            "password": "Password123!",
            "role": "freight_forwarder",
        },
    )

    update_payload = {
        "name": "Forwarder Updated",
        "company": "Coromandel Global Freight Pvt Ltd",
        "timezone": "Asia/Kolkata",
        "date_format": "DD/MM/YYYY",
        "notification_preferences": {
            "emailAlerts": True,
            "milestoneUpdates": False,
            "blockerAlerts": True,
            "weeklyDigest": True,
        },
        "is_available": False,
        "max_vehicle_capacity_kg": 24000,
        "service_locations": ["Chennai Port (INMAA)", "Port of Hamburg (DEHAM)"],
        "operating_regions": ["Chennai Port (INMAA)", "Port of Hamburg (DEHAM)", "Port of Singapore (SGSIN)"],
        "trade_lanes": ["INMAA -> DEHAM", "INMAA -> SGSIN"],
        "supported_modes": ["SEA_FREIGHT", "AIR_FREIGHT"],
        "supported_cargo_types": ["Agricultural & Food Products", "General Cargo"],
        "special_handling_capabilities": ["Temperature monitoring", "Phytosanitary inspection"],
    }

    put_resp = client.put("/api/v1/auth/profile", headers=ff_h, json=update_payload)
    assert put_resp.status_code == 200, put_resp.text
    put_data = put_resp.json()
    assert put_data["user"]["name"] == "Forwarder Updated"
    assert put_data["user"]["timezone"] == "Asia/Kolkata"
    assert put_data["user"]["date_format"] == "DD/MM/YYYY"
    assert put_data["user"]["notification_preferences"]["milestoneUpdates"] is False
    assert put_data["user"]["notification_preferences"]["weeklyDigest"] is True
    assert put_data["provider"]["is_available"] is False
    assert put_data["provider"]["max_vehicle_capacity_kg"] == 24000
    assert "Chennai Port (INMAA)" in put_data["provider"]["service_locations"]
    assert "Temperature monitoring" in put_data["provider"]["special_handling_capabilities"]

    get_resp = client.get("/api/v1/auth/profile", headers=ff_h)
    assert get_resp.status_code == 200, get_resp.text
    get_data = get_resp.json()
    assert get_data["user"]["timezone"] == "Asia/Kolkata"
    assert get_data["user"]["date_format"] == "DD/MM/YYYY"
    assert get_data["user"]["notification_preferences"]["milestoneUpdates"] is False
    assert get_data["provider"]["is_available"] is False
    assert get_data["provider"]["max_vehicle_capacity_kg"] == 24000
    assert get_data["provider"]["trade_lanes"] == ["INMAA -> DEHAM", "INMAA -> SGSIN"]


def test_exporter_and_customs_broker_profile_persistence(tmp_path: Path, monkeypatch) -> None:
    client = _build_client(tmp_path, monkeypatch)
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
    cha_h, _ = _register(
        client,
        {
            "name": "Broker One",
            "company": "Deccan Customs House",
            "email": "cha@deccan.com",
            "password": "Password123!",
            "role": "customs_broker",
        },
    )

    exp_put = client.put(
        "/api/v1/auth/profile",
        headers=exp_h,
        json={
            "timezone": "Europe/Berlin",
            "date_format": "YYYY-MM-DD",
            "notification_preferences": {
                "emailAlerts": False,
                "milestoneUpdates": True,
                "blockerAlerts": True,
                "weeklyDigest": False,
            },
        },
    )
    assert exp_put.status_code == 200, exp_put.text

    exp_get = client.get("/api/v1/auth/profile", headers=exp_h)
    assert exp_get.status_code == 200
    assert exp_get.json()["user"]["timezone"] == "Europe/Berlin"
    assert exp_get.json()["user"]["date_format"] == "YYYY-MM-DD"
    assert exp_get.json()["user"]["notification_preferences"]["emailAlerts"] is False

    cha_put = client.put(
        "/api/v1/auth/profile",
        headers=cha_h,
        json={
            "is_available": True,
            "service_locations": ["Chennai Port (INMAA)"],
            "services_offered": ["customs_clearance"],
            "timezone": "Asia/Kolkata",
        },
    )
    assert cha_put.status_code == 200, cha_put.text

    cha_get = client.get("/api/v1/auth/profile", headers=cha_h)
    assert cha_get.status_code == 200
    assert cha_get.json()["user"]["timezone"] == "Asia/Kolkata"
    assert cha_get.json()["provider"]["service_locations"] == ["Chennai Port (INMAA)"]
