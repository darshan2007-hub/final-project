"""Tests for Chat JWT auth, /ws/ecosystem WebSocket, and Socket.IO ASGI mounting."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.api import app as root_asgi_app, create_app, create_signed_user_token, get_data_loader
from app.data_loader import LogisticsDataLoader


def _build_fastapi_client(tmp_path: Path, monkeypatch) -> TestClient:
    monkeypatch.setenv("USER_AUTH_SECRET", "ws-chat-socketio-test-secret-0123456789")
    monkeypatch.setenv("APP_ENV", "development")
    loader = LogisticsDataLoader(backend="json", state_dir=tmp_path / "state")
    fapp = create_app()
    fapp.dependency_overrides[get_data_loader] = lambda: loader
    return TestClient(fapp)


def test_chat_requires_auth_and_accepts_bearer_token(tmp_path: Path, monkeypatch) -> None:
    client = _build_fastapi_client(tmp_path, monkeypatch)

    unauth = client.post("/api/v1/chat", json={"question": "What is my shipment status?"})
    assert unauth.status_code == 401

    token = create_signed_user_token(user_id="EXP-TEST-01", role="exporter")
    authed = client.post(
        "/api/v1/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"question": "What is my shipment status?"},
    )
    assert authed.status_code != 401


def test_chat_works_for_ecosystem_shipment_without_404(tmp_path: Path, monkeypatch) -> None:
    client = _build_fastapi_client(tmp_path, monkeypatch)
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Exporter Chat",
            "company": "Nilgiri Exports",
            "email": "exp-chat@nilgiri.com",
            "password": "Password123!",
            "role": "exporter",
        },
    )
    assert reg.status_code == 201
    hdrs = {"Authorization": f"Bearer {reg.json()['token']}"}
    shp = client.post(
        "/api/v1/ecosystem/shipments",
        headers=hdrs,
        json={
            "shipment_name": "Chat Ecosystem Test",
            "cargo_name": "Pepper",
            "cargo_type": "Agricultural & Food Products",
            "origin": "Chennai, India",
            "destination": "Hamburg, Germany",
            "origin_port": "Chennai Port (INMAA)",
            "destination_port": "Port of Hamburg (DEHAM)",
            "transport_mode": "SEA_FREIGHT",
        },
    )
    assert shp.status_code == 201
    shipment_id = shp.json()["shipment_id"]

    chat = client.post(
        "/api/v1/chat",
        headers=hdrs,
        json={"shipment_id": shipment_id, "question": "What is my shipment status?"},
    )
    assert chat.status_code != 404, chat.text
    assert chat.status_code != 401, chat.text


def test_ecosystem_websocket_connects_and_validates_token(tmp_path: Path, monkeypatch) -> None:
    client = _build_fastapi_client(tmp_path, monkeypatch)
    token = create_signed_user_token(user_id="EXP-TEST-01", role="exporter")

    with client.websocket_connect(f"/ws/ecosystem?token={token}") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "connected"
        assert hello["channel"] == "ecosystem"
        assert hello["authenticated"] is True
        ws.send_text("ping")
        pong = ws.receive_json()
        assert pong["type"] == "pong"

    with pytest.raises(Exception):
        with client.websocket_connect("/ws/ecosystem?token=invalid.jwt.token"):
            pass


def test_socketio_asgi_handshake_polling_available() -> None:
    client = TestClient(root_asgi_app)
    resp = client.get("/socket.io/?EIO=4&transport=polling")
    assert resp.status_code == 200
    assert resp.text.startswith("0{")
