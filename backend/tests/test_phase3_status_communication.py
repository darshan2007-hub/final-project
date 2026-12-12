"""Phase 3 tests: no-login task links, task queries & role-scoped threads, daily reminders, WhatsApp adapter, post-shipment milestones."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict

from fastapi.testclient import TestClient

from app.api import create_app, create_signed_user_token, get_data_loader
from app.data_loader import LogisticsDataLoader
from app.notification_adapters import SimulatedWhatsAppNotificationAdapter, default_notification_adapters
from app.schemas import NotificationChannel, NotificationRecord, NotificationStatus, StakeholderRole, UpdateSeverity


def _build_client(tmp_path: Path, monkeypatch) -> tuple[TestClient, LogisticsDataLoader]:
    monkeypatch.setenv("USER_AUTH_SECRET", "phase3-status-comm-test-secret-0123456789")
    monkeypatch.setenv("TASK_LINK_SECRET", "phase3-task-link-secret-0123456789")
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


def _setup_shipment(client: TestClient):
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
    cb_h, cb = _register(
        client,
        {
            "name": "Customs One",
            "company": "Harbour CHA",
            "email": "cb@harbourcha.com",
            "password": "Password123!",
            "role": "customs_broker",
            "location": "Chennai",
            "services_offered": ["Export Customs"],
        },
    )

    ship = client.post(
        "/api/v1/ecosystem/shipments",
        headers=exp_h,
        json={
            "shipment_name": "Spices INMAA -> DEHAM",
            "cargo_name": "Black Pepper",
            "origin": "Chennai, India",
            "destination": "Hamburg, Germany",
            "origin_port": "Chennai Port (INMAA)",
            "destination_port": "Port of Hamburg (DEHAM)",
            "transport_mode": "SEA_FREIGHT",
        },
    ).json()
    shipment_id = ship["shipment_id"]
    for cat, prov in [("transporter", tr), ("customs_broker", cb)]:
        client.post(
            f"/api/v1/ecosystem/shipments/{shipment_id}/assign",
            headers=exp_h,
            json={"provider_id": prov["provider"]["provider_id"], "category": cat},
        )
    return shipment_id, exp_h, tr_h, cb_h, outsider_h


def test_no_login_task_link_flow_security_and_rate_limit(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("TASK_LINK_RATE_LIMIT_PER_MIN", "25")
    client, _ = _build_client(tmp_path, monkeypatch)
    shipment_id, exp_h, tr_h, _, outsider_h = _setup_shipment(client)

    t1 = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/tasks",
        headers=exp_h,
        json={"title": "Create & Invite", "assigned_role": "exporter", "stage_id": "STG-1"},
    ).json()
    t2 = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/tasks",
        headers=exp_h,
        json={"title": "Accept & Book", "assigned_role": "transporter", "stage_id": "STG-2"},
    ).json()

    # Outsider cannot mint link
    assert (
        client.post(
            f"/api/v1/ecosystem/tasks/{t2['task_id']}/link",
            headers=outsider_h,
            json={"recipient": "driver@deccan.com"},
        ).status_code
        == 403
    )

    # Mint link for locked task t2
    link_resp = client.post(
        f"/api/v1/ecosystem/tasks/{t2['task_id']}/link",
        headers=exp_h,
        json={"recipient": "driver@deccan.com"},
    )
    assert link_resp.status_code == 200, link_resp.text
    link_data = link_resp.json()
    assert link_data["single_use_supported"] is False
    assert link_data["revocation_supported"] is False
    tok2 = link_data["token"]

    # View minimal info without login
    view = client.get(f"/api/v1/public/task-link/{tok2}")
    assert view.status_code == 200
    assert view.json()["task_id"] == t2["task_id"]
    assert view.json()["is_locked"] is True

    # Acknowledge, add note, upload proof
    ack = client.post(f"/api/v1/public/task-link/{tok2}/acknowledge")
    assert ack.status_code == 200
    assert ack.json()["status"] == "In Progress"

    note = client.post(f"/api/v1/public/task-link/{tok2}/note", json={"body": "Truck arriving at gate 3"})
    assert note.status_code == 200
    assert note.json()["sender_user_id"] == "link:driver@deccan.com"

    proof = client.post(
        f"/api/v1/public/task-link/{tok2}/proof",
        files={"file": ("pod.txt", b"Signed POD receipt", "text/plain")},
    )
    assert proof.status_code == 201, proof.text
    assert proof.json()["uploaded_by_user_id"] == "link:driver@deccan.com"

    # Completing locked t2 via link is refused (400)
    assert client.post(f"/api/v1/public/task-link/{tok2}/complete").status_code == 400

    # Complete t1 normally -> now t2 unlocks and completes via link
    assert client.patch(f"/api/v1/ecosystem/tasks/{t1['task_id']}", headers=exp_h, json={"status": "Completed"}).status_code == 200
    done = client.post(f"/api/v1/public/task-link/{tok2}/complete")
    assert done.status_code == 200
    assert done.json()["status"] == "Completed"

    # Tampered token -> 403
    assert client.get(f"/api/v1/public/task-link/{tok2}tampered").status_code == 403

    # Expired token -> 403
    expired_tok = client.post(
        f"/api/v1/ecosystem/tasks/{t1['task_id']}/link",
        headers=exp_h,
        json={"recipient": "exp@nilgiri.com", "ttl_hours": 1},
    ).json()["token"]
    import time
    monkeypatch.setattr("app.ecosystem.ecosystem_service.datetime", type("MockDT", (), {
        "now": staticmethod(lambda tz=None: datetime.now(timezone.utc) + timedelta(hours=3)),
        "fromtimestamp": datetime.fromtimestamp,
        "strptime": datetime.strptime,
    }))
    assert client.get(f"/api/v1/public/task-link/{expired_tok}").status_code == 403
    monkeypatch.undo()

    # IP rate limit triggers 429
    monkeypatch.setenv("TASK_LINK_RATE_LIMIT_PER_MIN", "2")
    assert client.get(f"/api/v1/public/task-link/{tok2}").status_code in {200, 429}
    got_429 = any(client.get(f"/api/v1/public/task-link/{tok2}").status_code == 429 for _ in range(5))
    assert got_429 is True


def test_task_threads_queries_reminders_whatsapp_and_post_shipment_milestones(
    tmp_path: Path, monkeypatch
) -> None:
    client, _ = _build_client(tmp_path, monkeypatch)
    shipment_id, exp_h, tr_h, cb_h, outsider_h = _setup_shipment(client)

    today = datetime.now(timezone.utc).date()
    yesterday_str = (today - timedelta(days=1)).isoformat()
    tomorrow_str = (today + timedelta(days=1)).isoformat()

    # Create overdue task for transporter & due-soon task for customs_broker
    t_over = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/tasks",
        headers=exp_h,
        json={"title": "Gate-In Pickup", "assigned_role": "transporter", "due_date": yesterday_str},
    ).json()
    t_soon = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/tasks",
        headers=exp_h,
        json={"title": "File Shipping Bill", "assigned_role": "customs_broker", "due_date": tomorrow_str},
    ).json()

    # Task assignment notification emitted to transporter
    tr_ov = client.get("/api/v1/ecosystem/overview", headers=tr_h).json()
    assert any(
        n["category"] == "task_assigned" and n.get("idempotency_key") == f"assigned:{t_over['task_id']}"
        for n in tr_ov["notifications"]
    )

    # Task-scoped query (OPEN -> RESOLVED) & role visibility
    q_msg = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/communications",
        headers=exp_h,
        json={
            "message_type": "document_query",
            "body": "Please confirm container seal number.",
            "target_provider_category": "transporter",
            "task_title": t_over["title"],
        },
    ).json()

    # Transporter sees query, Customs Broker does NOT (targeted to transporter), Outsider gets 403
    assert client.get(f"/api/v1/ecosystem/shipments/{shipment_id}/communications", headers=outsider_h).status_code == 403
    tr_open = client.get(
        f"/api/v1/ecosystem/shipments/{shipment_id}/communications",
        headers=tr_h,
        params={"task_title": t_over["title"], "query_status": "OPEN"},
    ).json()
    assert len(tr_open) == 1
    cb_threads = client.get(
        f"/api/v1/ecosystem/shipments/{shipment_id}/communications",
        headers=cb_h,
        params={"task_title": t_over["title"]},
    ).json()
    assert cb_threads == []

    # Resolve query via acknowledge
    assert client.post(f"/api/v1/ecosystem/communications/{q_msg['message_id']}/acknowledge", headers=tr_h).status_code == 200
    tr_resolved = client.get(
        f"/api/v1/ecosystem/shipments/{shipment_id}/communications",
        headers=tr_h,
        params={"query_status": "RESOLVED"},
    ).json()
    assert len(tr_resolved) == 1

    # Reminders endpoint: exporter denied (403), admin runs once -> 1 overdue + 1 due_soon; 2nd run deduped
    assert client.post("/api/v1/ecosystem/reminders/run", headers=exp_h).status_code == 403
    adm_h = {"Authorization": f"Bearer {create_signed_user_token('USR-ADM-1', role=StakeholderRole.ADMIN)}"}
    r1 = client.post("/api/v1/ecosystem/reminders/run", headers=adm_h)
    assert r1.status_code == 200, r1.text
    assert r1.json()["overdue_sent"] == 1
    assert r1.json()["due_soon_sent"] == 1
    assert r1.json()["deduped_skipped"] == 0

    r2 = client.post("/api/v1/ecosystem/reminders/run", headers=adm_h)
    assert r2.status_code == 200
    assert r2.json()["overdue_sent"] == 0
    assert r2.json()["due_soon_sent"] == 0
    assert r2.json()["deduped_skipped"] == 2

    # Post-shipment milestones BANK_DOCUMENTS_SUBMITTED & PAYMENT_REALISED
    m1 = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/milestones",
        headers=exp_h,
        json={"stage": "BANK_DOCUMENTS_SUBMITTED", "notes": "Submitted e-BRC docs to AD bank"},
    )
    assert m1.status_code == 200, m1.text
    m2 = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/milestones",
        headers=exp_h,
        json={"stage": "PAYMENT_REALISED", "notes": "FIRC received"},
    )
    assert m2.status_code == 200, m2.text
    assert m2.json()["current_milestone"] == "PAYMENT_REALISED"

    # SimulatedWhatsAppNotificationAdapter
    wa = SimulatedWhatsAppNotificationAdapter()
    assert wa.simulated is True
    assert wa.mode == "simulated"
    rec = NotificationRecord(
        notification_id="NTF-WA-1",
        update_id="UPD-1",
        shipment_id=shipment_id,
        event_id="EVT-1",
        recipient_user_id="USR-1",
        recipient_role=StakeholderRole.TRANSPORTER,
        channel=NotificationChannel.WHATSAPP_SIMULATED,
        title="Test WA",
        message="Pickup due",
        severity=UpdateSeverity.INFO,
        status=NotificationStatus.PREPARED,
        idempotency_key="wa:test:1",
    )
    wa_res = wa.dispatch(rec)
    assert wa_res.status == NotificationStatus.PREPARED
    assert wa.prepared_messages[0]["simulated"] is True
    adapters = default_notification_adapters("in_app,whatsapp_simulated")
    assert any(isinstance(a, SimulatedWhatsAppNotificationAdapter) for a in adapters)
