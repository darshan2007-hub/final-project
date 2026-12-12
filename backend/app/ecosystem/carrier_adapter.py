"""CarrierAdapter interface and deterministic MockCarrierAdapter (simulated=True)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import List

from pydantic import BaseModel, ConfigDict

from app.ecosystem.ecosystem_schemas import ShipmentMilestoneStage, ShipmentTransportMode


class CarrierEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str
    shipment_id: str
    event_type: str
    milestone_stage: ShipmentMilestoneStage
    location: str
    timestamp: datetime
    vessel_or_flight: str
    voyage_or_flight_no: str
    simulated: bool = True
    source: str = "MockCarrierAdapter"


class CarrierAdapter(ABC):
    """Abstract interface for ocean/air carrier milestone feeds."""

    @abstractmethod
    def fetch_events(
        self,
        shipment_id: str,
        *,
        transport_mode: ShipmentTransportMode,
        origin_port: str,
        destination_port: str,
        current_milestone: ShipmentMilestoneStage,
    ) -> List[CarrierEvent]:
        """Return carrier milestone events for a shipment."""


class MockCarrierAdapter(CarrierAdapter):
    """Deterministic DCSA-style mock carrier adapter returning simulated=True events."""

    def fetch_events(
        self,
        shipment_id: str,
        *,
        transport_mode: ShipmentTransportMode,
        origin_port: str,
        destination_port: str,
        current_milestone: ShipmentMilestoneStage,
    ) -> List[CarrierEvent]:
        base_dt = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)
        if transport_mode == ShipmentTransportMode.AIR_FREIGHT:
            sequence = [
                ("BOOKING_CONFIRMED", ShipmentMilestoneStage.AIR_BOOKING_CONFIRMED, origin_port, "AI-121"),
                ("EQUIPMENT_LOADED", ShipmentMilestoneStage.CARGO_LOADED, origin_port, "AI-121"),
                ("DEPARTURE", ShipmentMilestoneStage.FLIGHT_DEPARTED, origin_port, "AI-121"),
                ("ARRIVAL", ShipmentMilestoneStage.FLIGHT_ARRIVED, destination_port, "AI-121"),
            ]
            carrier_label = "Mock Air Cargo Carrier"
        else:
            sequence = [
                ("BOOKING_CONFIRMED", ShipmentMilestoneStage.BOOKING_CONFIRMED, origin_port, "VOY-402E"),
                ("EQUIPMENT_LOADED", ShipmentMilestoneStage.VESSEL_LOADED, origin_port, "VOY-402E"),
                ("DEPARTURE", ShipmentMilestoneStage.VESSEL_DEPARTED, origin_port, "VOY-402E"),
                ("ARRIVAL", ShipmentMilestoneStage.DESTINATION_ARRIVED, destination_port, "VOY-402E"),
            ]
            carrier_label = "MV Simulated Horizon"

        events: List[CarrierEvent] = []
        for idx, (ev_type, stage, loc, voy) in enumerate(sequence, start=1):
            events.append(
                CarrierEvent(
                    event_id=f"SIM-DCSA-{shipment_id}-{idx}",
                    shipment_id=shipment_id,
                    event_type=ev_type,
                    milestone_stage=stage,
                    location=loc,
                    timestamp=base_dt.replace(day=15 + idx),
                    vessel_or_flight=carrier_label,
                    voyage_or_flight_no=voy,
                    simulated=True,
                    source="MockCarrierAdapter",
                )
            )
        return events
