"""Tests for restricting public registration to Exporter, Freight Forwarder, and Transporter."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.api import create_app, get_data_loader, get_ecosystem_service
from app.data_loader import LogisticsDataLoader
from app.ecosystem.ecosystem_schemas import AuthRegisterRequest


def _build_client(tmp_path: Path, monkeypatch) -> TestClient:
    monkeypatch.setenv("USER_AUTH_SECRET", "three-role-reg-test-secret-0123456789")
    monkeypatch.setenv("APP_ENV", "development")
    loader = LogisticsDataLoader(backend="json", state_dir=tmp_path / "state")
    app = create_app()
    app.dependency_overrides[get_data_loader] = lambda: loader
    return TestClient(app)


def test_public_registration_allows_three_primary_roles(tmp_path: Path, monkeypatch) -> None:
    client = _build_client(tmp_path, monkeypatch)

    for role, email, company in [
        ("exporter", "exp-reg@nilgiri.com", "Nilgiri Exports"),
        ("freight_forwarder", "ff-reg@coromandel.com", "Coromandel Freight"),
        ("transporter", "tr-reg@deccan.com", "Deccan Roadlines"),
    ]:
        resp = client.post(
            "/api/v1/auth/register",
            json={
                "name": f"{role} User",
                "company": company,
                "email": email,
                "password": "Password123!",
                "role": role,
            },
        )
        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["user"]["role"] == role
        assert data["token"]


def test_public_registration_rejects_secondary_roles(tmp_path: Path, monkeypatch) -> None:
    client = _build_client(tmp_path, monkeypatch)

    for forbidden_role in [
        "customs_broker",
        "customs",
        "warehouse",
        "shipping_line",
        "shipping_liner",
        "airline",
        "ground_handler",
        "destination_agent",
        "importer",
        "admin",
    ]:
        resp = client.post(
            "/api/v1/auth/register",
            json={
                "name": "Blocked User",
                "company": "Secondary Co",
                "email": f"{forbidden_role}@secondary.com",
                "password": "Password123!",
                "role": forbidden_role,
            },
        )
        assert resp.status_code == 403, f"Expected 403 for {forbidden_role}, got {resp.status_code}"


def test_existing_secondary_role_login_and_partner_invite_still_work(tmp_path: Path, monkeypatch) -> None:
    client = _build_client(tmp_path, monkeypatch)

    # Register an Exporter publicly
    exp_resp = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Exporter One",
            "company": "Nilgiri Exports",
            "email": "exp@nilgiri.com",
            "password": "Password123!",
            "role": "exporter",
        },
    )
    assert exp_resp.status_code == 201
    exp_token = exp_resp.json()["token"]
    exp_headers = {"Authorization": f"Bearer {exp_token}"}

    # Provision an existing Customs Broker account via internal service state (e.g. invited/onboarded)
    eco_svc = client.app.dependency_overrides.get(get_ecosystem_service)
    with client:
        # Resolve active EcosystemService from app dependency graph
        from app.api import get_ecosystem_service as _get_eco

        state_loader = client.app.dependency_overrides[get_data_loader]()
        svc = _get_eco(data_loader=state_loader)
        # Direct internal user creation bypassing public route restriction
        from app.ecosystem.ecosystem_service import _hash_password
        from app.ecosystem.ecosystem_schemas import RegisteredUserRecord

        pw_hash, pw_salt = _hash_password("Password123!")
        state = svc._load_state()
        state.users.append(
            RegisteredUserRecord(
                user_id="USR-CUS-EXISTING1",
                email="cha@deccan.com",
                password_hash=pw_hash,
                password_salt=pw_salt,
                name="Existing Customs Broker",
                company="Deccan CHA",
                role="customs_broker",
                title="Licensed CHA",
            )
        )
        svc._save_state(state)

    # Existing secondary-role account login must still succeed
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "cha@deccan.com", "password": "Password123!"},
    )
    assert login_resp.status_code == 200, login_resp.text
    assert login_resp.json()["user"]["role"] == "customs_broker"
    assert login_resp.json()["token"]

    # Partner invitation continues working
    shp_resp = client.post(
        "/api/v1/ecosystem/shipments",
        headers=exp_headers,
        json={
            "shipment_name": "Invite Check",
            "cargo_name": "Spices",
            "cargo_type": "Agricultural & Food Products",
            "origin": "Chennai, India",
            "destination": "Hamburg, Germany",
            "origin_port": "Chennai Port (INMAA)",
            "destination_port": "Port of Hamburg (DEHAM)",
            "transport_mode": "SEA_FREIGHT",
        },
    )
    assert shp_resp.status_code == 201, shp_resp.text
    shipment_id = shp_resp.json()["shipment_id"]

    invite_resp = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/invite-contact",
        headers=exp_headers,
        json={
            "email": "cha@deccan.com",
            "category": "customs_broker",
            "recipient_name": "Deccan CHA",
        },
    )
    assert invite_resp.status_code == 200, invite_resp.text
