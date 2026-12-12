"""Phase 1A workspace tests: derived prerequisite locking, unlock notifications, admin override, and blocking-reason."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict

from fastapi.testclient import TestClient

from app.api import create_app, create_signed_user_token, get_data_loader
from app.data_loader import LogisticsDataLoader
from app.schemas import StakeholderRole


def _build_client(tmp_path: Path, monkeypatch) -> tuple[TestClient, LogisticsDataLoader]:
    monkeypatch.setenv("USER_AUTH_SECRET", "phase1a-workspace-test-secret-0123456789")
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


def _setup_shipment_with_partners(client: TestClient):
    exp_h, exp = _register(
        client,
        {
            "name": "Exporter One",
            "company": "Nilgiri Spices Export",
            "email": "exp@nilgiri.com",
            "password": "Password123!",
            "role": "exporter",
        },
    )
    unassigned_h, _ = _register(
        client,
        {
            "name": "Outsider Exporter",
            "company": "Other Co",
            "email": "other@other.com",
            "password": "Password123!",
            "role": "exporter",
        },
    )
    ff_h, ff = _register(
        client,
        {
            "name": "Forwarder One",
            "company": "BayLine Freight",
            "email": "ff@bayline.com",
            "password": "Password123!",
            "role": "freight_forwarder",
            "location": "Chennai",
            "services_offered": ["Ocean Freight"],
        },
    )
    tr_h, tr = _register(
        client,
        {
            "name": "Transporter One",
            "company": "Deccan Roadways",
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
            "shipment_name": "Pepper Export INMAA -> DEHAM",
            "cargo_name": "Black Pepper",
            "origin": "Chennai, India",
            "destination": "Hamburg, Germany",
            "origin_port": "Chennai Port (INMAA)",
            "destination_port": "Port of Hamburg (DEHAM)",
            "transport_mode": "SEA_FREIGHT",
        },
    )
    assert ship.status_code == 201, ship.text
    shipment_id = ship.json()["shipment_id"]

    for role_cat, prov in [
        ("freight_forwarder", ff),
        ("transporter", tr),
        ("customs_broker", cb),
    ]:
        assign = client.post(
            f"/api/v1/ecosystem/shipments/{shipment_id}/assign",
            headers=exp_h,
            json={"provider_id": prov["provider"]["provider_id"], "category": role_cat},
        )
        assert assign.status_code == 200, assign.text

    return shipment_id, exp_h, ff_h, tr_h, cb_h, unassigned_h


def test_task_prerequisite_locking_unlock_notifications_and_blocking_reason(
    tmp_path: Path, monkeypatch, caplog
) -> None:
    client, _ = _build_client(tmp_path, monkeypatch)
    shipment_id, exp_h, ff_h, tr_h, cb_h, unassigned_h = _setup_shipment_with_partners(client)

    # Create STG-1 (exporter), STG-2 (forwarder), STG-3 (exporter), STG-4 (transporter), and unmapped task
    t1 = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/tasks",
        headers=exp_h,
        json={"title": "Create & Invite", "assigned_role": "exporter", "stage_id": "STG-1"},
    ).json()
    assert t1["is_locked"] is False

    t2 = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/tasks",
        headers=exp_h,
        json={"title": "Accept & Book Vessel", "assigned_role": "freight_forwarder", "stage_id": "STG-2"},
    ).json()
    assert t2["is_locked"] is True
    assert any(t1["task_id"] in b for b in t2["blocked_by_tasks"])

    t3 = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/tasks",
        headers=exp_h,
        json={"title": "Upload Invoice & Packing List", "assigned_role": "exporter", "stage_id": "STG-3"},
    ).json()
    assert t3["is_locked"] is True

    # Test title/role fallback logs warning when stage_id is omitted
    with caplog.at_level(logging.WARNING):
        t4 = client.post(
            f"/api/v1/ecosystem/shipments/{shipment_id}/tasks",
            headers=exp_h,
            json={"title": "Pick Up & Move to Port", "assigned_role": "transporter"},
        ).json()
    assert t4["is_locked"] is True
    assert "fallback" in caplog.text.lower()

    # Unmapped custom task stays unlocked
    t_custom = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/tasks",
        headers=exp_h,
        json={"title": "Confirm Warehouse Insurance", "assigned_role": "exporter"},
    ).json()
    assert t_custom["is_locked"] is False

    # Completing locked STG-2 is refused with message naming prerequisite
    refused = client.patch(
        f"/api/v1/ecosystem/tasks/{t2['task_id']}",
        headers=ff_h,
        json={"status": "Completed"},
    )
    assert refused.status_code == 400
    assert t1["task_id"] in refused.json()["message"]

    # Blocking-reason endpoint checks:
    # 1) Unassigned user -> 403; Unknown shipment -> exact same 403
    br_unauth = client.get(
        f"/api/v1/ecosystem/shipments/{shipment_id}/blocking-reason",
        headers=unassigned_h,
    )
    br_unknown = client.get(
        "/api/v1/ecosystem/shipments/SHP-UNKNOWN-999/blocking-reason",
        headers=unassigned_h,
    )
    assert br_unauth.status_code == 403
    assert br_unknown.status_code == 403
    assert br_unauth.json() == br_unknown.json()

    # 2) Exporter & Forwarder see all blockers
    br_exp = client.get(
        f"/api/v1/ecosystem/shipments/{shipment_id}/blocking-reason",
        headers=exp_h,
    )
    assert br_exp.status_code == 200
    br_exp_data = br_exp.json()
    assert br_exp_data["is_blocked"] is True
    assert br_exp_data["who_is_blocking"] == "exporter"
    assert len(br_exp_data["blockers"]) >= 3

    # 3) Transporter sees only blockers concerning transporter tasks
    br_tr = client.get(
        f"/api/v1/ecosystem/shipments/{shipment_id}/blocking-reason",
        headers=tr_h,
    )
    assert br_tr.status_code == 200
    br_tr_data = br_tr.json()
    assert br_tr_data["is_blocked"] is True
    assert all(
        b["responsible_role"] == "transporter" or b["blocked_task"] == "Pick Up & Move to Port"
        for b in br_tr_data["blockers"]
    )
    assert all(u["assigned_role"] == "transporter" for u in br_tr_data["unlocks_next"])

    # Complete STG-1 -> unlocks STG-2 and STG-3, writes activity, notifies forwarder once
    done_t1 = client.patch(
        f"/api/v1/ecosystem/tasks/{t1['task_id']}",
        headers=exp_h,
        json={"status": "Completed"},
    )
    assert done_t1.status_code == 200, done_t1.text
    unlocked_list = done_t1.json()["unlocked_tasks"]
    assert t2["task_id"] in unlocked_list
    assert t3["task_id"] in unlocked_list

    # Forwarder received exactly 1 unlock notification for (t2, t1)
    ff_ov = client.get("/api/v1/ecosystem/overview", headers=ff_h).json()
    unlock_notifs = [
        n
        for n in ff_ov["notifications"]
        if n["category"] == "task_unlocked" and n.get("idempotency_key") == f"unlock:{t2['task_id']}:{t1['task_id']}"
    ]
    assert len(unlock_notifs) == 1

    # Re-completing STG-1 does NOT create a duplicate unlock notification
    client.patch(
        f"/api/v1/ecosystem/tasks/{t1['task_id']}",
        headers=exp_h,
        json={"status": "Completed"},
    )
    ff_ov2 = client.get("/api/v1/ecosystem/overview", headers=ff_h).json()
    unlock_notifs2 = [
        n
        for n in ff_ov2["notifications"]
        if n["category"] == "task_unlocked" and n.get("idempotency_key") == f"unlock:{t2['task_id']}:{t1['task_id']}"
    ]
    assert len(unlock_notifs2) == 1

    # Activity log records TASK_UNLOCKED
    assert any(a["action"] == "TASK_UNLOCKED" for a in ff_ov2["activity"])


def test_task_locking_flag_off_admin_override_and_invalid_input(
    tmp_path: Path, monkeypatch
) -> None:
    client, _ = _build_client(tmp_path, monkeypatch)
    shipment_id, exp_h, ff_h, _, _, _ = _setup_shipment_with_partners(client)

    # Invalid stage_id -> 422
    bad = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/tasks",
        headers=exp_h,
        json={"title": "Bad Stage", "assigned_role": "exporter", "stage_id": "STG-99"},
    )
    assert bad.status_code == 422

    client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/tasks",
        headers=exp_h,
        json={"title": "Create & Invite", "assigned_role": "exporter", "stage_id": "STG-1"},
    )
    t2 = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/tasks",
        headers=exp_h,
        json={"title": "Accept & Book", "assigned_role": "freight_forwarder", "stage_id": "STG-2"},
    ).json()
    t3 = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/tasks",
        headers=exp_h,
        json={"title": "Upload Invoice", "assigned_role": "exporter", "stage_id": "STG-3"},
    ).json()

    adm_headers = {
        "Authorization": f"Bearer {create_signed_user_token('USR-ADM-1', role=StakeholderRole.ADMIN)}"
    }

    # Admin override WITHOUT reason -> 400
    no_reason = client.patch(
        f"/api/v1/ecosystem/tasks/{t2['task_id']}",
        headers=adm_headers,
        json={"status": "Completed"},
    )
    assert no_reason.status_code == 400

    # Admin override WITH reason -> 200 and records ADMIN_OVERRIDE_TASK_UNLOCKED
    with_reason = client.patch(
        f"/api/v1/ecosystem/tasks/{t2['task_id']}",
        headers=adm_headers,
        json={"status": "Completed", "admin_override_reason": "Urgent carrier cutoff"},
    )
    assert with_reason.status_code == 200, with_reason.text
    exp_ov = client.get("/api/v1/ecosystem/overview", headers=exp_h).json()
    assert any(
        a["action"] == "ADMIN_OVERRIDE_TASK_UNLOCKED" and "Urgent carrier cutoff" in a["description"]
        for a in exp_ov["activity"]
    )

    # ENFORCE_TASK_PREREQUISITES=false: computes is_locked=True, allows completion
    monkeypatch.setenv("ENFORCE_TASK_PREREQUISITES", "false")
    assert t3["is_locked"] is True
    flag_off = client.patch(
        f"/api/v1/ecosystem/tasks/{t3['task_id']}",
        headers=exp_h,
        json={"status": "Completed"},
    )
    assert flag_off.status_code == 200, flag_off.text
