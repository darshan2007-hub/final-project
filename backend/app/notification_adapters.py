"""Pluggable notification channel adapters (In-App + Mock Email / Mock SMS only for Stage 9.1)."""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional

from app.schemas import (
    NotificationChannel,
    NotificationRecord,
    NotificationStatus,
)


@dataclass(frozen=True)
class NotificationDispatchResult:
    """Result returned by a NotificationAdapter dispatch attempt."""

    status: NotificationStatus
    delivery_note: Optional[str] = None
    error_detail: Optional[str] = None


class NotificationAdapter(ABC):
    """Abstract interface for stakeholder notification channels."""

    channel: NotificationChannel

    @abstractmethod
    def dispatch(self, notification: NotificationRecord) -> NotificationDispatchResult:
        """Prepare or dispatch a NotificationRecord cleanly without blocking other channels."""


class InAppNotificationAdapter(NotificationAdapter):
    """In-app workspace notification adapter backed by ShipmentUpdate/Notification persistence."""

    channel = NotificationChannel.IN_APP

    def dispatch(self, notification: NotificationRecord) -> NotificationDispatchResult:
        return NotificationDispatchResult(
            status=NotificationStatus.SENT,
            delivery_note="Persisted for in-app stakeholder inbox.",
        )


class MockEmailNotificationAdapter(NotificationAdapter):
    """Safe mock email adapter preparing outbound email payloads without sending real email."""

    channel = NotificationChannel.EMAIL_MOCK

    def __init__(self, *, simulate_failure: bool = False) -> None:
        self.simulate_failure = simulate_failure
        self.prepared_messages: List[dict] = []

    def dispatch(self, notification: NotificationRecord) -> NotificationDispatchResult:
        if self.simulate_failure:
            return NotificationDispatchResult(
                status=NotificationStatus.FAILED,
                error_detail="Mock email transport failure simulated.",
            )
        self.prepared_messages.append(
            {
                "notification_id": notification.notification_id,
                "shipment_id": notification.shipment_id,
                "recipient_role": notification.recipient_role.value,
                "recipient_user_id": notification.recipient_user_id,
                "subject": notification.title,
                "body": notification.message,
            }
        )
        return NotificationDispatchResult(
            status=NotificationStatus.PREPARED,
            delivery_note="Mock email payload prepared only; external SMTP delivery not integrated.",
        )


class MockSMSNotificationAdapter(NotificationAdapter):
    """Safe mock SMS adapter preparing concise SMS text without sending real SMS messages."""

    channel = NotificationChannel.SMS_MOCK

    def __init__(self, *, simulate_failure: bool = False) -> None:
        self.simulate_failure = simulate_failure
        self.prepared_messages: List[dict] = []

    def dispatch(self, notification: NotificationRecord) -> NotificationDispatchResult:
        if self.simulate_failure:
            return NotificationDispatchResult(
                status=NotificationStatus.FAILED,
                error_detail="Mock SMS transport failure simulated.",
            )
        self.prepared_messages.append(
            {
                "notification_id": notification.notification_id,
                "shipment_id": notification.shipment_id,
                "recipient_role": notification.recipient_role.value,
                "recipient_user_id": notification.recipient_user_id,
                "sms_text": notification.message[:160],
            }
        )
        return NotificationDispatchResult(
            status=NotificationStatus.PREPARED,
            delivery_note="Mock SMS payload prepared only; external SMS gateway not integrated.",
        )


class SimulatedWhatsAppNotificationAdapter(NotificationAdapter):
    """Simulated WhatsApp adapter (default log-only; sandbox only via WHATSAPP_ADAPTER_MODE=sandbox)."""

    channel = NotificationChannel.WHATSAPP_SIMULATED
    simulated = True

    def __init__(self, *, mode: Optional[str] = None, simulate_failure: bool = False) -> None:
        self.mode = (mode or os.getenv("WHATSAPP_ADAPTER_MODE", "simulated")).strip().lower()
        if self.mode not in {"simulated", "sandbox"}:
            self.mode = "simulated"
        self.simulate_failure = simulate_failure
        self.prepared_messages: List[dict] = []

    def dispatch(self, notification: NotificationRecord) -> NotificationDispatchResult:
        if self.simulate_failure:
            return NotificationDispatchResult(
                status=NotificationStatus.FAILED,
                error_detail="Simulated WhatsApp transport failure.",
            )
        self.prepared_messages.append(
            {
                "notification_id": notification.notification_id,
                "shipment_id": notification.shipment_id,
                "recipient_role": notification.recipient_role.value,
                "recipient_user_id": notification.recipient_user_id,
                "whatsapp_text": notification.message[:300],
                "mode": self.mode,
                "simulated": True,
            }
        )
        return NotificationDispatchResult(
            status=NotificationStatus.PREPARED,
            delivery_note=f"WhatsApp notification recorded in '{self.mode}' mode (simulated=true).",
        )


def default_notification_adapters(
    channels_csv: Optional[str] = None,
) -> List[NotificationAdapter]:
    """Instantiate configured Stage 9.1 notification adapters (In-App always included first)."""
    raw = (
        channels_csv
        if channels_csv is not None
        else os.getenv("UPDATE_NOTIFICATION_CHANNELS", "in_app,email_mock,sms_mock")
    )
    selected = {item.strip().lower() for item in raw.split(",") if item.strip()}
    adapters: List[NotificationAdapter] = [InAppNotificationAdapter()]
    if NotificationChannel.EMAIL_MOCK.value in selected:
        adapters.append(MockEmailNotificationAdapter())
    if NotificationChannel.SMS_MOCK.value in selected:
        adapters.append(MockSMSNotificationAdapter())
    if NotificationChannel.WHATSAPP_SIMULATED.value in selected:
        adapters.append(SimulatedWhatsAppNotificationAdapter())
    return adapters
