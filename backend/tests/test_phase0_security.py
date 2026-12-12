"""Phase 0 security tests: route auth audit, workflow/evaluate access isolation, and admin-only demo guards."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Set, Tuple

from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.api import (
    create_app,
    create_signed_user_token,
    get_authenticated_actor_context,
    get_data_loader,
    get_legacy_route_actor_context,
    require_authenticated_actor_context,
    require_authenticated_agent,
    require_authenticated_shipment_actor,
    require_partner_api_key,
)
from app.data_loader import LogisticsDataLoader
from app.schemas import StakeholderRole

PUBLIC_ROUTE_ALLOWLIST: Set[Tuple[str, str]] = {
    ("GET", "/api/v1/health"),
    ("POST", "/auth/demo-login"),
    ("POST", "/api/v1/auth/demo-login"),
    ("POST", "/api/v1/auth/register"),
    ("POST", "/api/v1/auth/login"),
    ("GET", "/api/v1/ports"),
    ("GET", "/api/v1/partners"),
    ("GET", "/api/v1/routes"),
    ("GET", "/api/v1/ecosystem/providers"),
    ("POST", "/api/v1/ecosystem/providers/register"),
    ("GET", "/api/v1/integrations/status"),
    ("GET", "/api/v1/public/task-link/{token}"),
    ("POST", "/api/v1/public/task-link/{token}/acknowledge"),
    ("POST", "/api/v1/public/task-link/{token}/complete"),
    ("POST", "/api/v1/public/task-link/{token}/note"),
    ("POST", "/api/v1/public/task-link/{token}/proof"),
}

AUTH_DEPENDENCY_CALLABLES = {
    require_authenticated_actor_context,
    require_authenticated_shipment_actor,
    require_authenticated_agent,
    require_partner_api_key,
    get_legacy_route_actor_context,
    get_authenticated_actor_context,
}

WEBHOOK_SIGNATURE_ROUTES: Set[Tuple[str, str]] = {
    ("POST", "/api/v1/automation/webhooks/n8n/callback"),
}


def _collect_dependant_calls(dep: Dependant) -> Set[object]:
    calls: Set[object] = set()
    if dep.call is not None:
        calls.add(dep.call)
    for sub in dep.dependencies:
        calls.update(_collect_dependant_calls(sub))
    return calls


def _build_client(tmp_path: Path, monkeypatch) -> tuple[TestClient, LogisticsDataLoader]:
    monkeypatch.setenv("USER_AUTH_SECRET", "phase0-security-test-secret-0123456789")
    monkeypatch.setenv("APP_ENV", "development")
    loader = LogisticsDataLoader(backend="json", state_dir=tmp_path / "state")
    app = create_app()
    app.dependency_overrides[get_data_loader] = lambda: loader
    return TestClient(app), loader


def _auth_headers(user_id: str, role: StakeholderRole) -> Dict[str, str]:
    token = create_signed_user_token(user_id, role=role)
    return {"Authorization": f"Bearer {token}"}


def test_all_api_routes_have_auth_or_explicit_public_allowlist() -> None:
    """Fail if any API route is added without an auth dependency or explicit allowlist entry."""
    app = create_app()
    missing_auth: list[str] = []

    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        if not route.path.startswith("/api") and not route.path.startswith("/auth"):
            continue
        dep_calls = _collect_dependant_calls(route.dependant)
        has_auth = bool(dep_calls & AUTH_DEPENDENCY_CALLABLES)
        for method in sorted(route.methods or set()):
            if method in {"HEAD", "OPTIONS"}:
                continue
            if (method, route.path) in WEBHOOK_SIGNATURE_ROUTES:
                import inspect

                assert "verify_incoming_webhook" in inspect.getsource(route.endpoint)
                continue
            if not has_auth and (method, route.path) not in PUBLIC_ROUTE_ALLOWLIST:
                missing_auth.append(f"{method} {route.path}")

    assert missing_auth == [], f"Unprotected routes missing auth dependency: {missing_auth}"


def test_workflow_evaluate_requires_auth_and_hides_unknown_shipments(
    tmp_path: Path, monkeypatch
) -> None:
    client, _ = _build_client(tmp_path, monkeypatch)

    # Register owner exporter + unassigned exporter + forwarder
    r1 = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Exporter One",
            "company": "Org One Exports",
            "email": "exp1@org1.com",
            "password": "Password123!",
            "role": "exporter",
        },
    )
    assert r1.status_code == 201, r1.text
    exp1 = r1.json()
    exp1_headers = {"Authorization": f"Bearer {exp1['token']}"}

    r2 = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Exporter Two",
            "company": "Org Two Exports",
            "email": "exp2@org2.com",
            "password": "Password123!",
            "role": "exporter",
        },
    )
    assert r2.status_code == 201, r2.text
    exp2 = r2.json()
    exp2_headers = {"Authorization": f"Bearer {exp2['token']}"}

    r3 = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Forwarder One",
            "company": "FF One Logistics",
            "email": "ff1@ff1.com",
            "password": "Password123!",
            "role": "freight_forwarder",
            "location": "Chennai, India",
            "services_offered": ["Ocean Freight"],
        },
    )
    assert r3.status_code == 201, r3.text
    ff = r3.json()
    ff_headers = {"Authorization": f"Bearer {ff['token']}"}

    # Owner creates an ecosystem shipment and assigns forwarder
    ship_resp = client.post(
        "/api/v1/ecosystem/shipments",
        headers=exp1_headers,
        json={
            "shipment_name": "Auto Parts Chennai to Hamburg",
            "cargo_name": "Machined automotive components",
            "origin": "Chennai, India",
            "destination": "Hamburg, Germany",
            "origin_port": "Chennai Port (INMAA)",
            "destination_port": "Port of Hamburg (DEHAM)",
            "transport_mode": "SEA_FREIGHT",
        },
    )
    assert ship_resp.status_code == 201, ship_resp.text
    shipment_id = ship_resp.json()["shipment_id"]

    assign_resp = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/assign",
        headers=exp1_headers,
        json={"provider_id": ff["provider"]["provider_id"], "category": "freight_forwarder"},
    )
    assert assign_resp.status_code == 200, assign_resp.text

    # 1. Unauthenticated -> 401
    unauth = client.post("/api/analytics/workflow/evaluate", json={"shipmentId": shipment_id})
    assert unauth.status_code == 401

    # 2. Unassigned user from another org -> 403
    denied = client.post(
        "/api/analytics/workflow/evaluate",
        headers=exp2_headers,
        json={"shipmentId": shipment_id},
    )
    assert denied.status_code == 403

    # 3. Unknown shipment for non-admin -> exact same 403 error_code & message (no enumeration)
    unknown = client.post(
        "/api/analytics/workflow/evaluate",
        headers=exp2_headers,
        json={"shipmentId": "SHP-DOES-NOT-EXIST-999"},
    )
    assert unknown.status_code == 403
    assert unknown.json() == denied.json()

    # 4. Owner exporter -> 200
    owner_ok = client.post(
        "/api/analytics/workflow/evaluate",
        headers=exp1_headers,
        json={"shipmentId": shipment_id, "hoursToCutoff": 24.0},
    )
    assert owner_ok.status_code == 200, owner_ok.text
    assert owner_ok.json()["shipmentId"] == shipment_id

    # 5. Accepted participant (forwarder) -> 200
    partner_ok = client.post(
        "/api/analytics/workflow/evaluate",
        headers=ff_headers,
        json={"shipmentId": shipment_id},
    )
    assert partner_ok.status_code == 200, partner_ok.text

    # 6. Admin -> 200
    admin_ok = client.post(
        "/api/analytics/workflow/evaluate",
        headers=_auth_headers("USR-ADM-1", StakeholderRole.ADMIN),
        json={"shipmentId": shipment_id},
    )
    assert admin_ok.status_code == 200, admin_ok.text

    # 7. Invalid payload -> 422
    bad_payload = client.post(
        "/api/analytics/workflow/evaluate",
        headers=exp1_headers,
        json={"hoursToCutoff": "not-a-number"},
    )
    assert bad_payload.status_code == 422


def test_analytics_history_and_demo_provider_endpoints_security(
    tmp_path: Path, monkeypatch
) -> None:
    client, _ = _build_client(tmp_path, monkeypatch)

    # /api/analytics/history requires authentication
    assert client.post("/api/analytics/history", json={"mode": "month"}).status_code == 401
    hist_ok = client.post(
        "/api/analytics/history",
        headers=_auth_headers("USR-EXP-1", StakeholderRole.EXPORTER),
        json={"mode": "month"},
    )
    assert hist_ok.status_code == 200, hist_ok.text

    # Demo provider seed/clear require authenticated ADMIN
    assert client.post("/api/v1/ecosystem/demo-providers/seed").status_code == 401
    assert client.delete("/api/v1/ecosystem/demo-providers").status_code == 401

    exp_headers = _auth_headers("USR-EXP-1", StakeholderRole.EXPORTER)
    assert client.post("/api/v1/ecosystem/demo-providers/seed", headers=exp_headers).status_code == 403
    assert client.delete("/api/v1/ecosystem/demo-providers", headers=exp_headers).status_code == 403

    adm_headers = _auth_headers("USR-ADM-1", StakeholderRole.ADMIN)
    assert client.post("/api/v1/ecosystem/demo-providers/seed", headers=adm_headers).status_code == 200
    assert client.delete("/api/v1/ecosystem/demo-providers", headers=adm_headers).status_code == 200

    # Both blocked in APP_ENV=production even for admin
    monkeypatch.setenv("APP_ENV", "production")
    assert client.post("/api/v1/ecosystem/demo-providers/seed", headers=adm_headers).status_code == 400
    assert client.delete("/api/v1/ecosystem/demo-providers", headers=adm_headers).status_code == 400
