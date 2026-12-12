"""Pydantic schemas for the LogiTHON Logistics Planning Agent."""

from __future__ import annotations

from datetime import date, datetime, timezone
from enum import Enum
import re
from typing import Dict, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ShippingMode(str, Enum):
    """Supported international freight modes."""

    SEA = "sea"
    AIR = "air"
    AUTO = "auto"


class PortType(str, Enum):
    """Facility classification for ports and air cargo hubs."""

    SEA = "sea"
    AIR = "air"
    MULTIMODAL = "multimodal"


class RouteType(str, Enum):
    """Shipping lane connectivity type."""

    DIRECT = "direct"
    TRANSSHIPMENT = "transshipment"


class PartnerServiceType(str, Enum):
    """Logistics partner roles discovered during planning."""

    FREIGHT_FORWARDER = "freight_forwarder"
    ORIGIN_CUSTOMS_BROKER = "origin_customs_broker"
    DESTINATION_CUSTOMS_BROKER = "destination_customs_broker"
    TRANSPORTER = "transporter"


class DataSourceType(str, Enum):
    """Distinguishes verified production records from demo data."""

    VERIFIED = "verified"
    DEMO = "demo"
    MIXED = "mixed"


class VerificationStatus(str, Enum):
    """Partner or record verification state."""

    VERIFIED = "verified"
    DEMO_UNVERIFIED = "demo_unverified"
    PENDING = "pending"


class AvailabilityStatus(str, Enum):
    """Partner availability; must remain unverified unless backed by live/verified data."""

    AVAILABLE = "available"
    LIMITED = "limited"
    UNAVAILABLE = "unavailable"
    UNVERIFIED = "unverified"


class CollaborationStatus(str, Enum):
    """Lifecycle states for a partner collaboration invitation."""

    INVITED = "invited"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class PlanningStatus(str, Enum):
    """Overall status of a logistics planning run."""

    NEEDS_CLARIFICATION = "needs_clarification"
    RECOMMENDATIONS_GENERATED = "recommendations_generated"
    NO_VIABLE_OPTIONS = "no_viable_options"


class Dimensions(BaseModel):
    """Package or shipment dimensions in centimeters."""

    model_config = ConfigDict(extra="forbid")

    length_cm: float = Field(..., gt=0, description="Length in centimeters")
    width_cm: float = Field(..., gt=0, description="Width in centimeters")
    height_cm: float = Field(..., gt=0, description="Height in centimeters")
    scope: Literal["per_package", "total_shipment"] = Field(
        default="per_package",
        description="Clarifies whether dimensions represent each package or the entire shipment",
    )

    @property
    def unit_volume_cbm(self) -> float:
        """Volume of the measured unit (one package or total shipment) in cubic meters."""
        return (self.length_cm * self.width_cm * self.height_cm) / 1_000_000.0


class FreightCalculationConfig(BaseModel):
    """Configurable freight conversion factors and advisory container thresholds."""

    model_config = ConfigDict(extra="forbid")

    air_volumetric_factor_kg_per_cbm: float = Field(
        default=166.67,
        gt=0,
        description="Air volumetric conversion factor in kg/CBM (e.g., 166.67 for 6000 cm3/kg, 200.0 for 5000 cm3/kg)",
    )
    sea_cbm_per_metric_tonne: float = Field(
        default=1.0,
        gt=0,
        description="Sea LCL W/M convention: CBM equivalent per 1 metric tonne (1,000 kg)",
    )
    lcl_advisory_max_cbm: float = Field(
        default=15.0,
        gt=0,
        description="Advisory threshold below which LCL consolidation is typically considered",
    )
    fcl_20ft_advisory_max_cbm: float = Field(
        default=28.0,
        gt=0,
        description="Advisory volumetric reference for a 20ft container before considering 40ft",
    )


class ShipmentValidationConfig(BaseModel):
    """Configurable validation rules for optional vs required planning fields."""

    model_config = ConfigDict(extra="forbid")

    require_package_count: bool = False
    require_package_type: bool = False
    require_total_weight_kg: bool = False
    require_dimensions: bool = False
    require_cargo_ready_date: bool = False
    require_shipping_mode: bool = False
    max_recommendations_per_category: int = Field(default=3, ge=1, le=10)


class ShipmentRequest(BaseModel):
    """Exporter shipment input accepted by the planning agent."""

    model_config = ConfigDict(extra="forbid")

    exporter_id: str = Field(..., min_length=1, description="Unique exporter identifier")
    shipment_id: str = Field(..., min_length=1, description="Unique shipment identifier")
    cargo_location: str = Field(..., min_length=2, description="Origin city and country")
    destination: str = Field(..., min_length=2, description="Destination city or country")
    product_description: str = Field(..., min_length=2, description="Plain-text description of goods")

    package_count: Optional[int] = Field(default=None, gt=0, description="Number of packages")
    package_type: Optional[str] = Field(default=None, min_length=1, description="e.g., Cartons, Pallets")
    total_weight_kg: Optional[float] = Field(default=None, gt=0, description="Gross weight in kg")
    dimensions: Optional[Dimensions] = Field(
        default=None,
        description="Dimensions in cm; defaults to per-package unless dimensions.scope='total_shipment'",
    )
    cargo_ready_date: Optional[date] = Field(default=None, description="ISO date when cargo is ready")
    shipping_mode: Optional[ShippingMode] = Field(
        default=None,
        description="Preferred mode ('sea', 'air', or 'auto'); omitted lets the agent recommend",
    )

    urgency: Literal["standard", "urgent"] = Field(
        default="standard",
        description="Delivery urgency used when recommending sea vs air mode",
    )
    hazardous: bool = Field(default=False, description="Whether goods require DG handling")
    temperature_controlled: bool = Field(
        default=False, description="Whether goods require reefer/cold-chain handling"
    )
    include_llm_summary: bool = Field(
        default=True,
        description="Use OpenAI-compatible LLM (when configured) for readable explanations",
    )

    @field_validator(
        "exporter_id",
        "shipment_id",
        "cargo_location",
        "destination",
        "product_description",
        "package_type",
        mode="before",
    )
    @classmethod
    def strip_text_fields(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            return value.strip()
        return value


class ScoreBreakdown(BaseModel):
    """Transparent component scores explaining why a recommendation was ranked."""

    model_config = ConfigDict(extra="forbid")

    geographic_suitability: float = Field(..., ge=0.0, le=100.0)
    cargo_compatibility: float = Field(..., ge=0.0, le=100.0)
    service_coverage: float = Field(..., ge=0.0, le=100.0)
    route_connectivity: float = Field(..., ge=0.0, le=100.0)
    verification_status: float = Field(..., ge=0.0, le=100.0)
    availability: float = Field(..., ge=0.0, le=100.0)
    total_score: float = Field(..., ge=0.0, le=100.0)
    weights: Dict[str, float] = Field(default_factory=dict)
    explanation: str = ""
    is_advisory: bool = Field(
        default=True,
        description="Indicates this score is an advisory heuristic, never a factual guarantee",
    )
    scoring_disclaimer: str = Field(
        default=(
            "Advisory heuristic suitability score derived from structured attributes; "
            "not a guarantee of carrier schedule, freight rate, or partner capacity."
        )
    )


class PortRecord(BaseModel):
    """Structured port or air-cargo hub record loaded from demo JSON or PostgreSQL."""

    model_config = ConfigDict(extra="forbid")

    port_id: str = Field(..., min_length=1)
    port_code: str = Field(..., min_length=3, max_length=10, description="UN/LOCODE or IATA airport code")
    name: str = Field(..., min_length=2)
    city: str = Field(..., min_length=1)
    state_or_region: str = Field(..., min_length=1)
    country: str = Field(..., min_length=2)
    port_type: PortType
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    supported_cargo_types: List[str] = Field(default_factory=list)
    services: List[str] = Field(default_factory=list)
    connectivity_tier: Literal["hub", "major", "regional"] = "major"
    verified: bool = False
    data_source: Literal["demo", "verified"] = "demo"
    source_note: Optional[str] = None

    @field_validator("port_id", "port_code", "name", "city", "state_or_region", "country", mode="before")
    @classmethod
    def strip_port_text(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            return value.strip()
        return value


class RouteRecord(BaseModel):
    """Structured shipping route record; unknown transit times remain None."""

    model_config = ConfigDict(extra="forbid")

    route_id: str = Field(..., min_length=1)
    origin_port_id: str = Field(..., min_length=1, description="Foreign key referencing PortRecord.port_id")
    destination_port_id: str = Field(
        ..., min_length=1, description="Foreign key referencing PortRecord.port_id"
    )
    origin_port_code: str = Field(..., min_length=3, max_length=10)
    destination_port_code: str = Field(..., min_length=3, max_length=10)
    mode: Literal["sea", "air"]
    route_type: RouteType
    transshipment_port_ids: List[str] = Field(default_factory=list)
    transshipment_ports: List[str] = Field(default_factory=list)
    transshipment_count: Optional[int] = Field(default=None, ge=0)
    estimated_transit_days_min: Optional[int] = Field(default=None, ge=1)
    estimated_transit_days_max: Optional[int] = Field(default=None, ge=1)
    service_frequency: Optional[str] = None
    notes: Optional[str] = None
    verified: bool = False
    data_source: Literal["demo", "verified"] = "demo"

    @model_validator(mode="after")
    def validate_route_consistency(self) -> "RouteRecord":
        if self.origin_port_id == self.destination_port_id:
            raise ValueError("origin_port_id and destination_port_id must differ")
        if (
            self.estimated_transit_days_min is not None
            and self.estimated_transit_days_max is not None
            and self.estimated_transit_days_max < self.estimated_transit_days_min
        ):
            raise ValueError("estimated_transit_days_max cannot be less than estimated_transit_days_min")
        if self.route_type == RouteType.DIRECT:
            if self.transshipment_ports or self.transshipment_port_ids:
                raise ValueError("Direct routes cannot list transshipment ports")
            if self.transshipment_count not in (None, 0):
                raise ValueError("Direct routes must have transshipment_count of 0 or None")
        if len(self.transshipment_port_ids) != len(self.transshipment_ports):
            raise ValueError("transshipment_port_ids and transshipment_ports must have equal length")
        return self


class ContactInfo(BaseModel):
    """Structured partner contact channels."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(..., min_length=3)
    phone: Optional[str] = None
    website: Optional[str] = None


class PartnerRecord(BaseModel):
    """Structured logistics partner directory entry."""

    model_config = ConfigDict(extra="forbid")

    partner_id: str = Field(..., min_length=1)
    organization_name: str = Field(..., min_length=2)
    service_type: PartnerServiceType
    service_areas: List[str] = Field(default_factory=list)
    supported_port_ids: List[str] = Field(default_factory=list)
    supported_port_codes: List[str] = Field(default_factory=list)
    supported_cargo_types: List[str] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    verification_status: VerificationStatus = VerificationStatus.DEMO_UNVERIFIED
    contact_info: ContactInfo
    availability_status: AvailabilityStatus = AvailabilityStatus.UNVERIFIED
    is_fictional_demo: bool = Field(
        default=False,
        description="Explicitly marks fictional demonstration organizations",
    )
    data_source: Literal["demo", "verified"] = "demo"
    notes: Optional[str] = None


class ShipmentAnalysis(BaseModel):
    """Structured result of shipment analysis and missing-information detection."""

    model_config = ConfigDict(extra="forbid")

    cargo_type: str
    cargo_category: str
    shipping_mode: Optional[ShippingMode] = None
    recommended_mode: Literal["sea", "air"]
    mode_recommendation_reason: str
    package_count: Optional[int] = None
    package_type: Optional[str] = None
    dimensions_scope: Optional[Literal["per_package", "total_shipment"]] = None
    total_weight_kg: Optional[float] = None
    total_weight_tonnes: Optional[float] = None
    total_volume_cbm: Optional[float] = None
    air_volumetric_weight_kg: Optional[float] = None
    air_chargeable_weight_kg: Optional[float] = Field(
        default=None,
        description="Greater of gross weight and air volumetric weight (kg); subject to carrier rules",
    )
    sea_revenue_tonnes: Optional[float] = Field(
        default=None,
        description="Indicative sea LCL W/M revenue tonnes under configured CBM-to-tonne convention",
    )
    sea_wm_basis: Optional[str] = None
    freight_calculation_note: Optional[str] = None
    load_type_hint: Optional[str] = Field(
        default=None,
        description="Advisory load/consolidation hint only; confirm container fit with forwarder",
    )
    cargo_ready_date: Optional[date] = None
    missing_information: List[str] = Field(default_factory=list)
    clarification_questions: List[str] = Field(default_factory=list)
    is_complete_for_planning: bool = True
    warnings: List[str] = Field(default_factory=list)


class PortRecommendation(BaseModel):
    """Scored origin or destination port recommendation."""

    model_config = ConfigDict(extra="forbid")

    port_id: str
    port_code: str
    port_name: str
    city: str
    country: str
    port_type: PortType
    distance_km: Optional[float] = None
    supported_services: List[str] = Field(default_factory=list)
    match_score: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Advisory suitability score (0-100); not a guarantee of slot or rate",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Data completeness and verification confidence (0.0-1.0), not a guarantee",
    )
    score_breakdown: ScoreBreakdown
    reason: str
    verified: bool
    data_source: Literal["demo", "verified"]


class RouteRecommendation(BaseModel):
    """Scored shipping route recommendation between candidate origin and destination ports."""

    model_config = ConfigDict(extra="forbid")

    route_id: str
    origin_port_id: str
    destination_port_id: str
    origin_port_code: str
    destination_port_code: str
    mode: Literal["sea", "air"]
    route_type: RouteType
    transshipment_port_ids: List[str] = Field(default_factory=list)
    transshipment_ports: List[str] = Field(default_factory=list)
    transshipment_count: Optional[int] = None
    estimated_transit_days_min: Optional[int] = None
    estimated_transit_days_max: Optional[int] = None
    service_frequency: Optional[str] = None
    match_score: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Advisory suitability score (0-100); not a guarantee of transit time",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Data completeness and verification confidence (0.0-1.0), not a guarantee",
    )
    score_breakdown: ScoreBreakdown
    reason: str
    warnings: List[str] = Field(default_factory=list)
    verified: bool
    data_source: Literal["demo", "verified"]


class PartnerRecommendation(BaseModel):
    """Scored logistics partner recommendation."""

    model_config = ConfigDict(extra="forbid")

    partner_id: str
    organization_name: str
    service_type: PartnerServiceType
    service_areas: List[str] = Field(default_factory=list)
    supported_port_ids: List[str] = Field(default_factory=list)
    supported_port_codes: List[str] = Field(default_factory=list)
    supported_cargo_types: List[str] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    verification_status: VerificationStatus
    availability_status: AvailabilityStatus
    is_fictional_demo: bool = False
    contact_info: ContactInfo
    match_score: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Advisory suitability score (0-100); not a guarantee of availability",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Data completeness and verification confidence (0.0-1.0), not a guarantee",
    )
    score_breakdown: ScoreBreakdown
    reason: str
    data_source: Literal["demo", "verified"]


class PartnerRecommendationsGroup(BaseModel):
    """Partner recommendations grouped by logistics role."""

    model_config = ConfigDict(extra="forbid")

    freight_forwarders: List[PartnerRecommendation] = Field(default_factory=list)
    origin_customs_brokers: List[PartnerRecommendation] = Field(default_factory=list)
    destination_customs_brokers: List[PartnerRecommendation] = Field(default_factory=list)
    transporters: List[PartnerRecommendation] = Field(default_factory=list)


class ShipmentAnalyzeResponse(BaseModel):
    """Response returned by POST /planning/analyze."""

    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    exporter_id: str
    planning_status: PlanningStatus
    shipment_analysis: ShipmentAnalysis
    explanation: Optional[str] = None


class LogisticsPlanResponse(BaseModel):
    """Complete structured logistics plan returned by POST /planning/recommendations and GET /planning/{shipment_id}."""

    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    exporter_id: str
    planning_status: PlanningStatus
    shipment_analysis: ShipmentAnalysis
    origin_port_recommendations: List[PortRecommendation] = Field(default_factory=list)
    destination_port_recommendations: List[PortRecommendation] = Field(default_factory=list)
    route_recommendations: List[RouteRecommendation] = Field(default_factory=list)
    partner_recommendations: PartnerRecommendationsGroup = Field(
        default_factory=PartnerRecommendationsGroup
    )
    summary: Optional[str] = None
    next_steps: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    data_source: DataSourceType = DataSourceType.DEMO
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class CollaborationInviteRequest(BaseModel):
    """Request to invite a recommended partner to collaborate on a shipment."""

    model_config = ConfigDict(extra="forbid")

    shipment_id: str = Field(..., min_length=1)
    partner_id: str = Field(..., min_length=1)
    partner_service_type: PartnerServiceType
    partner_user_id: Optional[str] = Field(
        default=None,
        min_length=1,
        description="Optional authenticated user account ID linked to the invited partner organization",
    )
    invited_by: Optional[str] = Field(
        default=None,
        min_length=1,
        description="Actor ID issuing the invitation (replaced by authenticated user in main backend)",
    )
    exporter_id: Optional[str] = Field(
        default=None,
        min_length=1,
        description="Optional exporter ID alias when invited_by is omitted",
    )
    requested_responsibility: Optional[str] = Field(
        default=None,
        min_length=3,
        description="Specific role requested, e.g., 'Ocean freight forwarding from INMAA to SGSIN'",
    )
    selected_origin_port_id: Optional[str] = None
    selected_destination_port_id: Optional[str] = None
    selected_origin_port_code: Optional[str] = None
    selected_destination_port_code: Optional[str] = None
    message: Optional[str] = None
    message_to_partner: Optional[str] = None

    @field_validator("shipment_id", "partner_id", "partner_user_id", "invited_by", "exporter_id", mode="before")
    @classmethod
    def strip_invite_ids(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            return value.strip()
        return value

    @model_validator(mode="after")
    def ensure_actor_present(self) -> "CollaborationInviteRequest":
        if not (self.invited_by or self.exporter_id):
            raise ValueError("Either invited_by or exporter_id must be provided.")
        return self


class CollaborationRespondRequest(BaseModel):
    """Partner action to accept or reject an existing collaboration invitation."""

    model_config = ConfigDict(extra="forbid")

    collaboration_id: str = Field(..., min_length=1)
    partner_id: str = Field(..., min_length=1)
    partner_user_id: Optional[str] = Field(
        default=None,
        min_length=1,
        description="Authenticated user account ID of the responding collaborator (distinct from partner_id)",
    )
    response: Literal["accepted", "rejected"]
    response_message: Optional[str] = None

    @field_validator("collaboration_id", "partner_id", "partner_user_id", mode="before")
    @classmethod
    def strip_respond_ids(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            return value.strip()
        return value


class CollaborationRecord(BaseModel):
    """Stored collaboration request between an exporter and a logistics partner."""

    model_config = ConfigDict(extra="forbid")

    collaboration_id: str
    shipment_id: str
    exporter_id: str
    invited_by: Optional[str] = None
    partner_id: str
    partner_user_id: Optional[str] = Field(
        default=None,
        description="Authenticated user account ID for the collaborator (distinct from business partner_id)",
    )
    partner_name: str
    partner_service_type: PartnerServiceType
    requested_responsibility: str
    shipment_snapshot: Dict[str, object] = Field(default_factory=dict)
    selected_origin_port_id: Optional[str] = None
    selected_destination_port_id: Optional[str] = None
    selected_origin_port_code: Optional[str] = None
    selected_destination_port_code: Optional[str] = None
    message_to_partner: Optional[str] = None
    status: CollaborationStatus = CollaborationStatus.INVITED
    partner_note: Optional[str] = None
    is_fictional_demo: bool = False
    data_source: Literal["demo", "verified"] = "demo"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    responded_at: Optional[datetime] = None


class ShipmentCollaborationsResponse(BaseModel):
    """Response returned by GET /api/v1/planning/{shipment_id}/collaborations."""

    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    count: int
    collaborations: List[CollaborationRecord] = Field(default_factory=list)
    note: str = (
        "Stored collaboration records only; invitations do not confirm bookings automatically."
    )


class ActivityAction(str, Enum):
    """Tracked collaboration and shipment planning lifecycle events."""

    INVITATION_CREATED = "invitation_created"
    INVITATION_ACCEPTED = "invitation_accepted"
    INVITATION_REJECTED = "invitation_rejected"
    SHIPMENT_STATUS_UPDATED = "shipment_status_updated"
    TASK_CREATED = "task_created"
    TASK_UPDATED = "task_updated"
    TASK_COMPLETED = "task_completed"
    TASK_CANCELLED = "task_cancelled"
    DOCUMENT_UPLOADED = "document_uploaded"
    DOCUMENT_REVIEWED = "document_reviewed"
    DOCUMENT_REQUIREMENTS_UPDATED = "document_requirements_updated"
    BLOCKER_DETECTED = "blocker_detected"
    BLOCKER_UPDATED = "blocker_updated"
    BLOCKER_ACKNOWLEDGED = "blocker_acknowledged"
    BLOCKER_ASSIGNED = "blocker_assigned"
    BLOCKER_RESOLVED = "blocker_resolved"
    BLOCKER_DISMISSED = "blocker_dismissed"
    BLOCKER_ESCALATED = "blocker_escalated"
    BLOCKER_REOPENED = "blocker_reopened"
    STAKEHOLDER_UPDATE_CREATED = "stakeholder_update_created"
    NOTIFICATION_MARKED_READ = "notification_marked_read"
    COORDINATION_UPDATED = "coordination_updated"


class ActivityLogRecord(BaseModel):
    """Audit event stored for shipment planning, collaborations, and tasks."""

    model_config = ConfigDict(extra="forbid")

    activity_id: str
    shipment_id: str
    actor_id: str
    action: ActivityAction
    description: str
    related_record_id: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ActivityListResponse(BaseModel):
    """Response returned by GET /api/v1/planning/{shipment_id}/activities."""

    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    count: int
    activities: List[ActivityLogRecord] = Field(default_factory=list)


class TaskStatus(str, Enum):
    """Lifecycle states for shipment preparation tasks."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    FAILED = "failed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


TaskPriority = Literal["low", "medium", "high", "critical"]


class ShipmentTaskCreateRequest(BaseModel):
    """Request to create a task linked to a shipment."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=2)
    description: Optional[str] = None
    assigned_to: Optional[str] = None
    created_by: str = Field(..., min_length=1)
    due_date: Optional[date] = None
    priority: Optional[TaskPriority] = None
    category: Optional[str] = Field(default=None, max_length=64)
    idempotency_key: Optional[str] = Field(default=None, min_length=1, max_length=128)

    @field_validator("title", "created_by", "assigned_to", "category", "idempotency_key", mode="before")
    @classmethod
    def strip_task_create_fields(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            return value.strip()
        return value


class ShipmentTaskUpdateRequest(BaseModel):
    """Partial update request for a shipment task."""

    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=2)
    description: Optional[str] = None
    assigned_to: Optional[str] = None
    status: Optional[TaskStatus] = None
    due_date: Optional[date] = None
    priority: Optional[TaskPriority] = None
    category: Optional[str] = Field(default=None, max_length=64)
    updated_by: str = Field(..., min_length=1)

    @field_validator("title", "updated_by", "assigned_to", "category", mode="before")
    @classmethod
    def strip_task_update_fields(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            return value.strip()
        return value

    @model_validator(mode="after")
    def ensure_at_least_one_update(self) -> "ShipmentTaskUpdateRequest":
        if (
            self.title is None
            and self.description is None
            and self.assigned_to is None
            and self.status is None
            and self.due_date is None
            and self.priority is None
            and self.category is None
        ):
            raise ValueError("At least one task field must be provided for update.")
        return self


class ShipmentTaskRecord(BaseModel):
    """Stored task associated with a shipment."""

    model_config = ConfigDict(extra="forbid")

    task_id: str
    shipment_id: str
    title: str
    description: Optional[str] = None
    assigned_to: Optional[str] = None
    created_by: str
    status: TaskStatus = TaskStatus.PENDING
    due_date: Optional[date] = None
    priority: Optional[TaskPriority] = None
    category: Optional[str] = None
    idempotency_key: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ShipmentTasksListResponse(BaseModel):
    """Response returned by GET /api/v1/planning/{shipment_id}/tasks."""

    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    count: int
    tasks: List[ShipmentTaskRecord] = Field(default_factory=list)


class AgentName(str, Enum):
    """Known agents and platform producers participating in the multi-agent logistics platform."""

    LOGISTICS_PLANNING_AGENT = "logistics_planning_agent"
    DOCUMENT_AGENT = "document_agent"
    BLOCKER_AGENT = "blocker_agent"
    UPDATE_AGENT = "update_agent"
    COORDINATOR_AGENT = "coordinator_agent"
    PLATFORM_SERVICE = "platform_service"


class EventDeliveryStatus(str, Enum):
    """Delivery and processing states for inter-agent events."""

    PENDING = "pending"
    DELIVERED = "delivered"
    PROCESSED = "processed"
    FAILED = "failed"


class AgentEventType(str, Enum):
    """Supported structured domain event types for inter-agent communication."""

    SHIPMENT_CREATED = "SHIPMENT_CREATED"
    SHIPMENT_ANALYZED = "SHIPMENT_ANALYZED"
    PLAN_GENERATED = "PLAN_GENERATED"
    DOCUMENT_UPLOADED = "DOCUMENT_UPLOADED"
    DOCUMENT_MISSING = "DOCUMENT_MISSING"
    DOCUMENT_VALIDATION_FAILED = "DOCUMENT_VALIDATION_FAILED"
    DOCUMENT_VALIDATION_PASSED = "DOCUMENT_VALIDATION_PASSED"
    DOCUMENT_NEEDS_REVIEW = "DOCUMENT_NEEDS_REVIEW"
    DOCUMENT_PROCESSING_FAILED = "DOCUMENT_PROCESSING_FAILED"
    BLOCKER_DETECTED = "BLOCKER_DETECTED"
    BLOCKER_UPDATED = "BLOCKER_UPDATED"
    BLOCKER_ACKNOWLEDGED = "BLOCKER_ACKNOWLEDGED"
    BLOCKER_RESOLVED = "BLOCKER_RESOLVED"
    BLOCKER_DISMISSED = "BLOCKER_DISMISSED"
    BLOCKER_ESCALATED = "BLOCKER_ESCALATED"
    BLOCKER_REOPENED = "BLOCKER_REOPENED"
    PARTNER_INVITED = "PARTNER_INVITED"
    PARTNER_ACCEPTED = "PARTNER_ACCEPTED"
    PARTNER_REJECTED = "PARTNER_REJECTED"
    TASK_CREATED = "TASK_CREATED"
    TASK_UPDATED = "TASK_UPDATED"
    TASK_COMPLETED = "TASK_COMPLETED"
    SHIPMENT_STATUS_CHANGED = "SHIPMENT_STATUS_CHANGED"
    STAKEHOLDER_UPDATE_REQUIRED = "STAKEHOLDER_UPDATE_REQUIRED"


EventScalarOrList = Union[str, int, float, bool, None, List[str]]
_DISALLOWED_EVENT_KEYS = {"password", "secret", "api_key", "token", "authorization"}
_VALID_DETAIL_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


class AgentEventPayload(BaseModel):
    """Validated structured payload carried by an AgentEvent."""

    model_config = ConfigDict(extra="forbid")

    summary: str = Field(..., min_length=1, max_length=1000)
    data_source: Literal["demo", "verified", "system"] = "demo"
    is_fictional_demo: Optional[bool] = None
    related_record_id: Optional[str] = Field(default=None, min_length=1, max_length=128)
    status: Optional[str] = Field(default=None, min_length=1, max_length=64)
    details: Dict[str, EventScalarOrList] = Field(default_factory=dict)

    @field_validator("summary", "related_record_id", "status", mode="before")
    @classmethod
    def strip_payload_text(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("details")
    @classmethod
    def validate_details_keys(
        cls, value: Dict[str, EventScalarOrList]
    ) -> Dict[str, EventScalarOrList]:
        for key in value:
            if not _VALID_DETAIL_KEY_RE.match(key):
                raise ValueError(
                    f"Invalid event detail key '{key}'; expected lowercase snake_case identifier."
                )
            if any(bad in key for bad in _DISALLOWED_EVENT_KEYS):
                raise ValueError(f"Unsafe event detail key '{key}' is not allowed.")
        return value


class AgentEventCreateRequest(BaseModel):
    """Input schema for publishing a validated inter-agent event."""

    model_config = ConfigDict(extra="forbid")

    shipment_id: str = Field(..., min_length=1, max_length=64)
    event_type: AgentEventType
    source_agent: AgentName
    target_agent: Optional[AgentName] = Field(
        default=None,
        description="Target agent for directed events; null for broadcast events",
    )
    broadcast_recipients: Optional[List[AgentName]] = Field(
        default=None,
        description=(
            "Optional explicit recipient list for broadcast events (when target_agent is null); "
            "if omitted, all known agents except source_agent receive independent deliveries."
        ),
    )
    payload: AgentEventPayload
    correlation_id: Optional[str] = Field(default=None, min_length=1, max_length=128)
    idempotency_key: str = Field(..., min_length=3, max_length=128)
    schema_version: str = Field(default="1.0", pattern=r"^\d+\.\d+$")
    timestamp: Optional[datetime] = None

    @field_validator("shipment_id", "correlation_id", "idempotency_key", mode="before")
    @classmethod
    def strip_event_identifiers(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("timestamp")
    @classmethod
    def normalize_timestamp(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def validate_broadcast_targeting(self) -> "AgentEventCreateRequest":
        if self.target_agent is not None and self.broadcast_recipients is not None:
            raise ValueError("broadcast_recipients cannot be set when target_agent is specified.")
        if self.broadcast_recipients is not None and len(self.broadcast_recipients) == 0:
            raise ValueError("broadcast_recipients must contain at least one recipient when provided.")
        return self


class AgentEvent(BaseModel):
    """Persisted structured event shared across agents."""

    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(..., min_length=1, max_length=64)
    shipment_id: str = Field(..., min_length=1, max_length=64)
    event_type: AgentEventType
    source_agent: AgentName
    target_agent: Optional[AgentName] = None
    payload: AgentEventPayload
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    correlation_id: str = Field(..., min_length=1, max_length=128)
    idempotency_key: str = Field(..., min_length=3, max_length=128)
    delivery_status: EventDeliveryStatus = EventDeliveryStatus.PENDING
    schema_version: str = Field(default="1.0", pattern=r"^\d+\.\d+$")
    error_detail: Optional[str] = Field(default=None, max_length=500)
    processed_at: Optional[datetime] = None
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AgentEventStatusUpdateRequest(BaseModel):
    """Request to update event delivery status."""

    model_config = ConfigDict(extra="forbid")

    delivery_status: Literal["delivered", "processed", "failed"]
    error_detail: Optional[str] = Field(default=None, max_length=500)

    @field_validator("error_detail", mode="before")
    @classmethod
    def strip_error_detail(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            return value.strip()
        return value

    @model_validator(mode="after")
    def validate_failed_requires_error_detail(self) -> "AgentEventStatusUpdateRequest":
        if self.delivery_status == "failed" and not self.error_detail:
            raise ValueError("error_detail is required when delivery_status is 'failed'.")
        return self


class AgentEventListResponse(BaseModel):
    """Structured list response for shipment or agent event queries."""

    model_config = ConfigDict(extra="forbid")

    count: int
    shipment_id: Optional[str] = None
    agent_name: Optional[AgentName] = None
    events: List[AgentEvent] = Field(default_factory=list)


class DeliveryStatus(str, Enum):
    """Independent per-recipient delivery lifecycle states (at-least-once semantics)."""

    PENDING = "pending"
    PROCESSING = "processing"
    PROCESSED = "processed"
    RETRY_SCHEDULED = "retry_scheduled"
    FAILED = "failed"


class EventDelivery(BaseModel):
    """Independent per-recipient delivery record linked to an immutable AgentEvent."""

    model_config = ConfigDict(extra="forbid")

    delivery_id: str = Field(..., min_length=1, max_length=64)
    event_id: str = Field(..., min_length=1, max_length=64)
    shipment_id: str = Field(..., min_length=1, max_length=64)
    recipient_agent: AgentName
    consumer_idempotency_key: str = Field(..., min_length=3, max_length=128)
    delivery_status: DeliveryStatus = DeliveryStatus.PENDING
    attempt_count: int = Field(default=0, ge=0)
    max_attempts: int = Field(default=3, ge=1, le=20)
    worker_id: Optional[str] = Field(default=None, max_length=128)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    delivered_at: Optional[datetime] = None
    processing_started_at: Optional[datetime] = None
    lease_expires_at: Optional[datetime] = None
    processed_at: Optional[datetime] = None
    next_retry_at: Optional[datetime] = None
    error_detail: Optional[str] = Field(default=None, max_length=500)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    version: int = Field(default=1, ge=1)


class DeliveryClaimRequest(BaseModel):
    """Request by a recipient agent worker to atomically claim an event delivery."""

    model_config = ConfigDict(extra="forbid")

    worker_id: Optional[str] = Field(default=None, min_length=1, max_length=128)
    lease_seconds: Optional[int] = Field(default=None, ge=1, le=3600)

    @field_validator("worker_id", mode="before")
    @classmethod
    def strip_worker_id(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            return value.strip()
        return value


class DeliveryUpdateRequest(BaseModel):
    """Request to mark a claimed delivery processed or failed (retryable or terminal)."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["processed", "failed"]
    retryable: bool = True
    error_detail: Optional[str] = Field(default=None, max_length=500)

    @field_validator("error_detail", mode="before")
    @classmethod
    def strip_delivery_error(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            return value.strip()
        return value

    @model_validator(mode="after")
    def validate_failure_detail(self) -> "DeliveryUpdateRequest":
        if self.status == "failed" and not self.error_detail:
            raise ValueError("error_detail is required when status is 'failed'.")
        return self


class EventDeliveryListResponse(BaseModel):
    """Response listing per-recipient deliveries for an event or agent."""

    model_config = ConfigDict(extra="forbid")

    count: int
    event_id: Optional[str] = None
    agent_name: Optional[AgentName] = None
    delivery_guarantee: str = "at_least_once"
    deliveries: List[EventDelivery] = Field(default_factory=list)


class LeaseRecoveryResponse(BaseModel):
    """Summary of expired processing leases recovered for retry or marked failed."""

    model_config = ConfigDict(extra="forbid")

    recovered_count: int
    recovered_delivery_ids: List[str] = Field(default_factory=list)


class DocumentType(str, Enum):
    """Supported international trade document categories (extensible via OTHER)."""

    COMMERCIAL_INVOICE = "COMMERCIAL_INVOICE"
    PACKING_LIST = "PACKING_LIST"
    SHIPPING_INSTRUCTIONS = "SHIPPING_INSTRUCTIONS"
    BILL_OF_LADING = "BILL_OF_LADING"
    CERTIFICATE_OF_ORIGIN = "CERTIFICATE_OF_ORIGIN"
    OTHER = "OTHER"


class DocumentStatus(str, Enum):
    """Document processing and validation lifecycle statuses."""

    UPLOADED = "uploaded"
    PROCESSING = "processing"
    EXTRACTED = "extracted"
    VALIDATION_PASSED = "validation_passed"
    NEEDS_REVIEW = "needs_review"
    VALIDATION_FAILED = "validation_failed"
    REJECTED = "rejected"
    QUARANTINED = "quarantined"
    PROCESSING_FAILED = "processing_failed"


class MalwareScanStatus(str, Enum):
    """Malware scanning outcome; NOT_PERFORMED when no scanner is configured."""

    NOT_PERFORMED = "not_performed"
    CLEAN = "clean"
    QUARANTINED = "quarantined"
    FAILED = "failed"


class ExtractionStatus(str, Enum):
    """Field extraction completion status."""

    PENDING = "pending"
    COMPLETED = "completed"
    PARTIAL = "partial"
    OCR_UNAVAILABLE = "ocr_unavailable"
    FAILED = "failed"


class DocumentValidationStatus(str, Enum):
    """Document validation outcome status."""

    PENDING = "pending"
    PASSED = "passed"
    NEEDS_REVIEW = "needs_review"
    FAILED = "failed"


class ClassificationMethod(str, Enum):
    """How a document's type was classified."""

    KEYWORD_RULES = "keyword_rules"
    FILENAME_HINT = "filename_hint"
    HYBRID = "hybrid"
    LLM = "llm"
    UNCERTAIN = "uncertain"


class DocumentClassificationResult(BaseModel):
    """Structured result from DocumentClassifier."""

    model_config = ConfigDict(extra="forbid")

    document_type: DocumentType
    custom_document_type_label: Optional[str] = Field(default=None, max_length=128)
    confidence: float = Field(..., ge=0.0, le=1.0)
    classification_method: ClassificationMethod
    review_required: bool = False
    matched_signals: List[str] = Field(default_factory=list)


class DocumentMetadata(BaseModel):
    """API-safe document metadata; never exposes internal storage paths or raw contents."""

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(..., min_length=1, max_length=64)
    shipment_id: str = Field(..., min_length=1, max_length=64)
    original_filename: str = Field(..., min_length=1, max_length=255)
    document_type: DocumentType = DocumentType.OTHER
    custom_document_type_label: Optional[str] = Field(default=None, max_length=128)
    classification_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    classification_method: Optional[ClassificationMethod] = None
    file_format: str = Field(..., min_length=1, max_length=16)
    mime_type: str = Field(..., min_length=3, max_length=128)
    file_size: int = Field(..., ge=1)
    checksum_sha256: str = Field(..., min_length=64, max_length=64)
    upload_timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    uploaded_by: str = Field(..., min_length=1, max_length=128)
    processing_status: DocumentStatus = DocumentStatus.UPLOADED
    validation_status: DocumentValidationStatus = DocumentValidationStatus.PENDING
    extraction_status: ExtractionStatus = ExtractionStatus.PENDING
    malware_scan_status: MalwareScanStatus = MalwareScanStatus.NOT_PERFORMED
    malware_scan_detail: Optional[str] = Field(default=None, max_length=255)
    review_required: bool = False
    processing_attempts: int = Field(default=0, ge=0)
    last_error: Optional[str] = Field(default=None, max_length=500)
    version: int = Field(default=1, ge=1)
    version_group_id: Optional[str] = Field(default=None, max_length=64)
    previous_version_id: Optional[str] = Field(default=None, max_length=64)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class DocumentStorageLink(BaseModel):
    """Internal-only mapping between document_id and storage abstraction key (never API-exposed)."""

    model_config = ConfigDict(extra="forbid")

    document_id: str
    shipment_id: str
    storage_key: str


DocumentFieldValue = Union[str, float, int, bool, List[str]]


class ExtractedField(BaseModel):
    """Normalized extracted field with confidence, source reference, and review tracking."""

    model_config = ConfigDict(extra="forbid")

    field_name: str = Field(..., min_length=1, max_length=128)
    value: Optional[DocumentFieldValue] = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    source_reference: Optional[str] = Field(default=None, max_length=255)
    review_required: bool = False
    reviewed_by: Optional[str] = Field(default=None, max_length=128)
    review_status: Optional[Literal["confirmed", "corrected"]] = None
    original_extracted_value: Optional[DocumentFieldValue] = None


class DocumentExtractionResult(BaseModel):
    """Normalized extraction payload across TXT, PDF, DOCX, XLSX, and OCR adapters."""

    model_config = ConfigDict(extra="forbid")

    document_id: str
    shipment_id: str
    document_type: DocumentType
    extraction_status: ExtractionStatus
    ocr_used: bool = False
    ocr_status: Literal["not_needed", "completed", "mocked", "unavailable", "failed"] = "not_needed"
    page_count: Optional[int] = Field(default=None, ge=0)
    fields: Dict[str, ExtractedField] = Field(default_factory=dict)
    warnings: List[str] = Field(default_factory=list)
    extracted_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ValidationIssueType(str, Enum):
    """Categorized validation error and warning codes."""

    MISSING_REQUIRED_FIELD = "missing_required_field"
    INVALID_FORMAT = "invalid_format"
    SHIPMENT_DATA_MISMATCH = "shipment_data_mismatch"
    LOW_EXTRACTION_CONFIDENCE = "low_extraction_confidence"
    POLICY_REQUIREMENT_MISSING = "policy_requirement_missing"
    MANUAL_REVIEW_REQUIRED = "manual_review_required"


class ValidationIssue(BaseModel):
    """Single validation finding with evidence."""

    model_config = ConfigDict(extra="forbid")

    issue_type: ValidationIssueType
    field_name: Optional[str] = None
    severity: Literal["error", "warning"]
    message: str
    evidence: Optional[str] = None


class DocumentValidationResult(BaseModel):
    """Structured validation outcome for a processed document."""

    model_config = ConfigDict(extra="forbid")

    document_id: str
    shipment_id: str
    document_type: DocumentType
    passed: bool
    validation_status: DocumentValidationStatus
    errors: List[ValidationIssue] = Field(default_factory=list)
    warnings: List[ValidationIssue] = Field(default_factory=list)
    review_required: bool = False
    field_evidence: Dict[str, str] = Field(default_factory=dict)
    compliance_disclaimer: str = (
        "Automated structural and shipment cross-check validation only; "
        "does not certify legal or customs regulatory compliance."
    )
    validated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ShipmentDocumentRequirementsRequest(BaseModel):
    """Explicit expected-document checklist configuration for a shipment."""

    model_config = ConfigDict(extra="forbid")

    required_document_types: List[DocumentType] = Field(..., min_length=1)
    configured_by: Optional[str] = Field(default=None, min_length=1, max_length=128)
    notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("configured_by", "notes", mode="before")
    @classmethod
    def strip_req_text(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            return value.strip()
        return value


class ShipmentDocumentRequirementsRecord(BaseModel):
    """Stored shipment document checklist and dynamically evaluated missing types."""

    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    required_document_types: List[DocumentType] = Field(default_factory=list)
    missing_document_types: List[DocumentType] = Field(default_factory=list)
    configured_by: str
    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class DocumentFieldReviewItem(BaseModel):
    """Reviewer confirmation or correction for an extracted document field."""

    model_config = ConfigDict(extra="forbid")

    field_name: str = Field(..., min_length=1, max_length=128)
    action: Literal["confirmed", "corrected"]
    corrected_value: Optional[DocumentFieldValue] = None
    note: Optional[str] = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_corrected_value(self) -> "DocumentFieldReviewItem":
        if self.action == "corrected" and self.corrected_value is None:
            raise ValueError("corrected_value is required when action is 'corrected'.")
        return self


class DocumentReviewRequest(BaseModel):
    """Human review submission confirming or correcting extracted document fields."""

    model_config = ConfigDict(extra="forbid")

    reviewed_by: Optional[str] = Field(default=None, min_length=1, max_length=128)
    decisions: List[DocumentFieldReviewItem] = Field(default_factory=list)
    overall_approval: Optional[Literal["approved", "rejected"]] = None
    review_note: Optional[str] = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def ensure_review_content(self) -> "DocumentReviewRequest":
        if not self.decisions and self.overall_approval is None:
            raise ValueError("At least one field decision or overall_approval must be provided.")
        return self


class DocumentReviewHistoryRecord(BaseModel):
    """Audit record of a reviewer's field confirmations/corrections."""

    model_config = ConfigDict(extra="forbid")

    review_id: str
    document_id: str
    shipment_id: str
    reviewed_by: str
    decisions: List[DocumentFieldReviewItem] = Field(default_factory=list)
    overall_approval: Optional[Literal["approved", "rejected"]] = None
    review_note: Optional[str] = None
    reviewed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class DocumentListResponse(BaseModel):
    """Response listing documents for a shipment."""

    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    count: int
    documents: List[DocumentMetadata] = Field(default_factory=list)


class DocumentVersionHistoryResponse(BaseModel):
    """Response listing all versions of a logical document."""

    model_config = ConfigDict(extra="forbid")

    document_id: str
    shipment_id: str
    versions: List[DocumentMetadata] = Field(default_factory=list)


class PresignDocumentUploadRequest(BaseModel):
    """Request to generate a short-lived S3 presigned upload URL."""

    model_config = ConfigDict(extra="forbid")

    filename: str = Field(..., min_length=1, max_length=255)
    content_type: str = Field(..., min_length=3, max_length=128)
    file_size: int = Field(..., ge=1)
    document_type: DocumentType = DocumentType.OTHER
    replaces_document_id: Optional[str] = Field(default=None, max_length=64)


class PresignDocumentUploadResponse(BaseModel):
    """Short-lived S3 presigned upload URL and server-assigned object key."""

    model_config = ConfigDict(extra="forbid")

    upload_url: str
    object_key: str
    method: Literal["PUT"] = "PUT"
    headers: Dict[str, str] = Field(default_factory=dict)
    expires_in_seconds: int
    canonical_mime_type: str
    safe_filename: str


class ConfirmDocumentUploadRequest(BaseModel):
    """Confirm direct S3 upload so backend can verify the object and persist metadata."""

    model_config = ConfigDict(extra="forbid")

    object_key: str = Field(..., min_length=1, max_length=512)
    filename: str = Field(..., min_length=1, max_length=255)
    content_type: str = Field(..., min_length=3, max_length=128)
    file_size: int = Field(..., ge=1)
    document_type: DocumentType = DocumentType.OTHER
    auto_process: bool = True
    replaces_document_id: Optional[str] = Field(default=None, max_length=64)


class PresignDocumentDownloadResponse(BaseModel):
    """Short-lived authorized download URL (presigned S3 URL or local API fallback)."""

    model_config = ConfigDict(extra="forbid")

    document_id: str
    download_url: str
    expires_in_seconds: int
    filename: str
    mime_type: str


class DocumentDeleteResponse(BaseModel):
    """Confirmation of authorized document deletion."""

    model_config = ConfigDict(extra="forbid")

    document_id: str
    shipment_id: str
    deleted: bool = True


class DocumentProcessResponse(BaseModel):
    """Combined result returned by DocumentAgent and POST /documents/{document_id}/process."""

    model_config = ConfigDict(extra="forbid")

    document: DocumentMetadata
    classification: Optional[DocumentClassificationResult] = None
    extraction: Optional[DocumentExtractionResult] = None
    validation: Optional[DocumentValidationResult] = None
    published_event_ids: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Stage 8: Blocker Agent Schemas
# ---------------------------------------------------------------------------


class BlockerCategory(str, Enum):
    """Extensible blocker categories covering logistics, customs, documents, and system issues."""

    DOCUMENT_BLOCKER = "DOCUMENT_BLOCKER"
    CUSTOMS_BLOCKER = "CUSTOMS_BLOCKER"
    LOGISTICS_BLOCKER = "LOGISTICS_BLOCKER"
    TRANSPORT_BLOCKER = "TRANSPORT_BLOCKER"
    STAKEHOLDER_BLOCKER = "STAKEHOLDER_BLOCKER"
    SHIPMENT_INFORMATION_BLOCKER = "SHIPMENT_INFORMATION_BLOCKER"
    SYSTEM_BLOCKER = "SYSTEM_BLOCKER"


class BlockerSeverity(str, Enum):
    """Evidence-based severity classification levels."""

    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


class BlockerStatus(str, Enum):
    """Blocker resolution lifecycle statuses."""

    OPEN = "OPEN"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    DISMISSED = "DISMISSED"
    REOPENED = "REOPENED"
    ESCALATED = "ESCALATED"


class BlockerRiskNature(str, Enum):
    """Distinguishes confirmed shipment blockers from potential risks and advisory warnings."""

    CONFIRMED_BLOCKER = "confirmed_blocker"
    POTENTIAL_RISK = "potential_risk"
    INFORMATIONAL_WARNING = "informational_warning"


class BlockerEvidence(BaseModel):
    """Minimal evidence reference tying a detected blocker back to a persisted record."""

    model_config = ConfigDict(extra="forbid")

    source_type: str = Field(..., min_length=1, max_length=64)
    source_id: str = Field(..., min_length=1, max_length=128)
    field_or_status: str = Field(..., min_length=1, max_length=128)
    observed_value: Optional[str] = Field(default=None, max_length=300)
    note: Optional[str] = Field(default=None, max_length=400)


class BlockerStatusHistoryEntry(BaseModel):
    """Immutable audit entry recording who transitioned a blocker status and when."""

    model_config = ConfigDict(extra="forbid")

    from_status: Optional[BlockerStatus] = None
    to_status: BlockerStatus
    changed_by: str = Field(..., min_length=1, max_length=128)
    reason: Optional[str] = Field(default=None, max_length=500)
    changed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class BlockerResolutionRecommendation(BaseModel):
    """Actionable guidance generated deterministically or via evidence-validated LLM analysis."""

    model_config = ConfigDict(extra="forbid")

    summary: str = Field(..., min_length=1, max_length=600)
    why_it_matters: str = Field(..., min_length=1, max_length=800)
    recommended_steps: List[str] = Field(default_factory=list)
    suggested_stakeholder_role: Optional[str] = Field(default=None, max_length=128)
    risk_nature: BlockerRiskNature = BlockerRiskNature.CONFIRMED_BLOCKER
    generated_by: Literal["deterministic", "llm_assisted"] = "deterministic"
    suggested_task_title: Optional[str] = Field(default=None, max_length=200)
    suggested_task_description: Optional[str] = Field(default=None, max_length=600)


class BlockerCandidate(BaseModel):
    """Unpersisted blocker finding emitted by deterministic BlockerDetector rules."""

    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    category: BlockerCategory
    custom_category_label: Optional[str] = Field(default=None, max_length=128)
    severity: Optional[BlockerSeverity] = None
    risk_nature: BlockerRiskNature = BlockerRiskNature.CONFIRMED_BLOCKER
    title: str = Field(..., min_length=1, max_length=250)
    description: str = Field(..., min_length=1, max_length=1000)
    source_type: str = Field(..., min_length=1, max_length=64)
    source_id: str = Field(..., min_length=1, max_length=128)
    evidence: List[BlockerEvidence] = Field(default_factory=list)
    responsible_stakeholder_role: Optional[str] = Field(default=None, max_length=128)
    responsible_user_id: Optional[str] = Field(default=None, max_length=128)
    recommended_action: str = Field(..., min_length=1, max_length=600)
    detection_rule_id: str = Field(..., min_length=1, max_length=128)
    is_imminent_milestone: bool = False
    is_required_workflow_step: bool = True


class BlockerDetectionResult(BaseModel):
    """Output returned by BlockerDetector.detect(...) before classification/persistence."""

    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    evaluated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    candidates: List[BlockerCandidate] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class BlockerRecord(BaseModel):
    """Persisted shipment blocker with evidence, severity, lifecycle history, and task links."""

    model_config = ConfigDict(extra="forbid")

    blocker_id: str
    shipment_id: str
    fingerprint: str
    category: BlockerCategory
    custom_category_label: Optional[str] = None
    severity: BlockerSeverity
    risk_nature: BlockerRiskNature = BlockerRiskNature.CONFIRMED_BLOCKER
    title: str
    description: str
    source_type: str
    source_id: str
    evidence: List[BlockerEvidence] = Field(default_factory=list)
    responsible_stakeholder_role: Optional[str] = None
    responsible_user_id: Optional[str] = None
    recommended_action: str
    recommendation: Optional[BlockerResolutionRecommendation] = None
    status: BlockerStatus = BlockerStatus.OPEN
    resolution_notes: List[str] = Field(default_factory=list)
    dismissal_reason: Optional[str] = None
    linked_task_ids: List[str] = Field(default_factory=list)
    status_history: List[BlockerStatusHistoryEntry] = Field(default_factory=list)
    recurrence_count: int = 1
    detected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    resolved_at: Optional[datetime] = None
    detection_rule_id: str
    correlation_id: str


class BlockerListResponse(BaseModel):
    """Response returned by GET /api/v1/shipments/{shipment_id}/blockers."""

    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    count: int
    blockers: List[BlockerRecord] = Field(default_factory=list)


class BlockerStatusUpdateRequest(BaseModel):
    """Request payload for PATCH /api/v1/blockers/{blocker_id}/status."""

    model_config = ConfigDict(extra="forbid")

    status: BlockerStatus
    note: Optional[str] = Field(default=None, max_length=500)
    dismissal_reason: Optional[str] = Field(default=None, max_length=500)

    @field_validator("note", "dismissal_reason", mode="before")
    @classmethod
    def strip_status_notes(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value

    @model_validator(mode="after")
    def validate_dismissal_reason(self) -> "BlockerStatusUpdateRequest":
        if self.status == BlockerStatus.DISMISSED and not (self.dismissal_reason or self.note):
            raise ValueError("dismissal_reason is required when dismissing a blocker.")
        return self


class BlockerAssignRequest(BaseModel):
    """Request payload for PATCH /api/v1/blockers/{blocker_id}/assign."""

    model_config = ConfigDict(extra="forbid")

    responsible_stakeholder_role: Optional[str] = Field(default=None, max_length=128)
    responsible_user_id: Optional[str] = Field(default=None, max_length=128)
    note: Optional[str] = Field(default=None, max_length=500)

    @field_validator("responsible_stakeholder_role", "responsible_user_id", "note", mode="before")
    @classmethod
    def strip_assign_fields(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value

    @model_validator(mode="after")
    def require_target_assignment(self) -> "BlockerAssignRequest":
        if not self.responsible_stakeholder_role and not self.responsible_user_id:
            raise ValueError(
                "At least one of responsible_stakeholder_role or responsible_user_id must be provided."
            )
        return self


class BlockerTaskCreateRequest(BaseModel):
    """Request payload for POST /api/v1/blockers/{blocker_id}/tasks."""

    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=600)
    assigned_to: Optional[str] = Field(default=None, max_length=128)
    due_date: Optional[date] = None
    priority: Optional[TaskPriority] = None
    idempotency_key: Optional[str] = Field(default=None, min_length=1, max_length=128)

    @field_validator("title", "description", "assigned_to", "idempotency_key", mode="before")
    @classmethod
    def strip_blocker_task_fields(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value


class BlockerSummaryResponse(BaseModel):
    """Aggregate counts by severity, status, and risk nature for a shipment."""

    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    total: int
    active_count: int
    confirmed_blocker_count: int
    potential_risk_count: int
    informational_warning_count: int
    by_severity: Dict[str, int] = Field(default_factory=dict)
    by_status: Dict[str, int] = Field(default_factory=dict)


class BlockerAnalysisResponse(BaseModel):
    """Result returned by POST /api/v1/shipments/{shipment_id}/blockers/analyze."""

    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    correlation_id: str
    evaluated_at: datetime
    blockers: List[BlockerRecord] = Field(default_factory=list)
    summary: BlockerSummaryResponse
    published_event_ids: List[str] = Field(default_factory=list)
    new_blocker_ids: List[str] = Field(default_factory=list)
    reopened_blocker_ids: List[str] = Field(default_factory=list)
    updated_blocker_ids: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Stage 9.1: Update Agent & Notification Schemas
# ---------------------------------------------------------------------------


class StakeholderRole(str, Enum):
    """Supported stakeholder roles targeted by shipment updates and notifications."""

    EXPORTER = "exporter"
    FREIGHT_FORWARDER = "freight_forwarder"
    CUSTOMS_BROKER = "customs_broker"
    ORIGIN_CUSTOMS_BROKER = "origin_customs_broker"
    DESTINATION_CUSTOMS_BROKER = "destination_customs_broker"
    SHIPPING_LINE = "shipping_line"
    TRANSPORTER = "transporter"
    WAREHOUSE = "warehouse"
    AIRLINE = "airline"
    GROUND_HANDLER = "ground_handler"
    DESTINATION_AGENT = "destination_agent"
    IMPORTER = "importer"
    ADMIN = "admin"


class UpdateCategory(str, Enum):
    """Logical category of a shipment update derived from domain events."""

    PLANNING = "planning"
    DOCUMENT = "document"
    BLOCKER = "blocker"
    COLLABORATION = "collaboration"
    TASK = "task"
    SHIPMENT_STATUS = "shipment_status"
    UPDATE_REQUEST = "update_request"


class UpdateSeverity(str, Enum):
    """Notification severity / urgency derived deterministically from event semantics."""

    INFO = "info"
    WARNING = "warning"
    ACTION_REQUIRED = "action_required"
    CRITICAL = "critical"


class NotificationChannel(str, Enum):
    """Supported notification delivery channels (external channels are mock-only in Stage 9.1)."""

    IN_APP = "in_app"
    EMAIL_MOCK = "email_mock"
    SMS_MOCK = "sms_mock"
    WHATSAPP_SIMULATED = "whatsapp_simulated"


class NotificationStatus(str, Enum):
    """Accurate delivery tracking states for prepared vs mock-dispatched notifications."""

    PREPARED = "prepared"
    QUEUED = "queued"
    SENT = "sent"
    FAILED = "failed"


class ShipmentUpdate(BaseModel):
    """Structured stakeholder-facing update derived deterministically from a persisted AgentEvent."""

    model_config = ConfigDict(extra="forbid")

    update_id: str
    shipment_id: str
    event_id: str
    event_type: str
    update_category: UpdateCategory
    title: str = Field(..., min_length=1, max_length=250)
    message: str = Field(..., min_length=1, max_length=1200)
    stakeholder_messages: Dict[str, str] = Field(default_factory=dict)
    severity: UpdateSeverity
    stakeholder_roles: List[StakeholderRole] = Field(default_factory=list)
    source_agent: AgentName = AgentName.UPDATE_AGENT
    metadata: Dict[str, EventScalarOrList] = Field(default_factory=dict)
    idempotency_key: str = Field(..., min_length=1, max_length=160)
    correlation_id: Optional[str] = None
    generated_by: Literal["deterministic", "llm_assisted"] = "deterministic"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class NotificationRecord(BaseModel):
    """Persisted per-recipient, per-channel notification prepared from a ShipmentUpdate."""

    model_config = ConfigDict(extra="forbid")

    notification_id: str
    update_id: str
    shipment_id: str
    event_id: str
    recipient_user_id: Optional[str] = None
    recipient_role: StakeholderRole
    channel: NotificationChannel
    title: str = Field(..., min_length=1, max_length=250)
    message: str = Field(..., min_length=1, max_length=1200)
    severity: UpdateSeverity
    status: NotificationStatus = NotificationStatus.PREPARED
    is_read: bool = False
    read_at: Optional[datetime] = None
    error_detail: Optional[str] = None
    delivery_note: Optional[str] = None
    idempotency_key: str = Field(..., min_length=1, max_length=192)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ShipmentUpdateListResponse(BaseModel):
    """Response returned by GET /api/v1/shipments/{shipment_id}/updates."""

    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    count: int
    updates: List[ShipmentUpdate] = Field(default_factory=list)


class NotificationListResponse(BaseModel):
    """Response returned by GET /api/v1/shipments/{shipment_id}/notifications."""

    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    count: int
    notifications: List[NotificationRecord] = Field(default_factory=list)


class UpdateProcessingResult(BaseModel):
    """Outcome of transforming a single AgentEvent into a ShipmentUpdate and notifications."""

    model_config = ConfigDict(extra="forbid")

    update: ShipmentUpdate
    created_new: bool
    notifications: List[NotificationRecord] = Field(default_factory=list)


class UpdateDeliveryOutcomeItem(BaseModel):
    """Per-delivery processing outcome returned by internal Update Agent processing endpoint."""

    model_config = ConfigDict(extra="forbid")

    delivery_id: str
    event_id: str
    delivery_status: DeliveryStatus
    update_id: Optional[str] = None
    notification_count: int = 0
    skipped_irrelevant: bool = False
    error: Optional[str] = None


class UpdateDeliveriesProcessResponse(BaseModel):
    """Summary returned by POST /api/v1/agents/update_agent/deliveries/process."""

    model_config = ConfigDict(extra="forbid")

    processed_count: int
    failed_count: int
    skipped_count: int
    results: List[UpdateDeliveryOutcomeItem] = Field(default_factory=list)


class CoordinationPhase(str, Enum):
    """Internal multi-agent coordination readiness phases (never shipment execution status)."""

    INITIALIZED = "initialized"
    PLANNING_READY = "planning_ready"
    AWAITING_ACTION = "awaiting_action"
    ATTENTION_REQUIRED = "attention_required"
    COORDINATION_ACTIVE = "coordination_active"


class OutboxStatus(str, Enum):
    """Persistence states for transactional workflow event outbox records."""

    PENDING = "pending"
    PUBLISHED = "published"
    PUBLISH_FAILED = "publish_failed"


class WorkflowEventOutboxRecord(BaseModel):
    """Durable transactional outbox record for EMIT_WORKFLOW_EVENTS reliability."""

    model_config = ConfigDict(extra="forbid")

    outbox_id: str = Field(..., min_length=1, max_length=64)
    shipment_id: str = Field(..., min_length=1, max_length=64)
    event_request: AgentEventCreateRequest
    idempotency_key: str = Field(..., min_length=3, max_length=128)
    status: OutboxStatus = OutboxStatus.PENDING
    published_event_id: Optional[str] = None
    attempt_count: int = Field(default=0, ge=0)
    last_error: Optional[str] = Field(default=None, max_length=500)
    version: int = Field(default=1, ge=1)
    version_group_id: Optional[str] = Field(default=None, max_length=64)
    previous_version_id: Optional[str] = Field(default=None, max_length=64)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class CoordinatorProcessedEventRecord(BaseModel):
    """Deduplication record stored atomically alongside ShipmentCoordinationState."""

    model_config = ConfigDict(extra="forbid")

    record_id: str = Field(..., min_length=1, max_length=64)
    shipment_id: str = Field(..., min_length=1, max_length=64)
    event_id: str = Field(..., min_length=1, max_length=64)
    consumer_idempotency_key: str = Field(..., min_length=3, max_length=128)
    action_taken: Optional[str] = Field(default=None, max_length=128)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ShipmentCoordinationState(BaseModel):
    """Shipment-level multi-agent coordination snapshot decoupled from shipment execution status."""

    model_config = ConfigDict(extra="forbid")

    shipment_id: str = Field(..., min_length=1, max_length=64)
    coordination_phase: CoordinationPhase = CoordinationPhase.INITIALIZED
    advisory_scope: Literal["agent_coordination_only"] = "agent_coordination_only"
    disclaimer: str = (
        "Tracks internal multi-agent coordination readiness only; never confirms "
        "freight bookings, customs clearance, or physical delivery completion."
    )
    last_event_id: Optional[str] = None
    last_correlation_id: Optional[str] = None
    last_consumer_idempotency_key: Optional[str] = None
    processed_event_count: int = Field(default=0, ge=0)
    open_blocker_count: int = Field(default=0, ge=0)
    document_issue_count: int = Field(default=0, ge=0)
    accepted_partner_count: int = Field(default=0, ge=0)
    open_task_count: int = Field(default=0, ge=0)
    failed_outbox_count: int = Field(default=0, ge=0)
    pending_delivery_counts: Dict[str, int] = Field(default_factory=dict)
    last_error: Optional[str] = Field(default=None, max_length=500)
    version: int = Field(default=1, ge=1)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ShipmentCoordinationDecision(BaseModel):
    """Structured routing decision recorded for an event or context evaluated by Coordinator."""

    model_config = ConfigDict(extra="forbid")

    event_id: str
    shipment_id: str
    event_type: str
    responsible_agent: AgentName = AgentName.COORDINATOR_AGENT
    action_taken: str
    priority: Literal["critical", "high", "medium", "low", "info"] = "medium"
    reason: str = ""
    evidence: List[str] = Field(default_factory=list)
    recommended_phase: Optional[CoordinationPhase] = None
    decision_origin: Literal["deterministic", "llm_explained"] = "deterministic"
    triggered_steps: List[str] = Field(default_factory=list)
    skipped_reason: Optional[str] = None


class CoordinationPlanEvaluation(BaseModel):
    """Structured planner output summarizing shipment coordination phase and bounded decisions."""

    model_config = ConfigDict(extra="forbid")

    shipment_id: str = Field(..., min_length=1, max_length=64)
    recommended_phase: CoordinationPhase
    advisory_scope: Literal["agent_coordination_only"] = "agent_coordination_only"
    disclaimer: str = (
        "Tracks internal multi-agent coordination readiness only; never confirms "
        "freight bookings, customs clearance, or physical delivery completion."
    )
    decisions: List[ShipmentCoordinationDecision] = Field(default_factory=list)
    open_blocker_count: int = Field(default=0, ge=0)
    critical_blocker_count: int = Field(default=0, ge=0)
    document_issue_count: int = Field(default=0, ge=0)
    unprocessed_document_ids: List[str] = Field(default_factory=list)
    missing_document_types: List[str] = Field(default_factory=list)
    accepted_partner_count: int = Field(default=0, ge=0)
    invited_partner_count: int = Field(default=0, ge=0)
    rejected_partner_count: int = Field(default=0, ge=0)
    open_task_count: int = Field(default=0, ge=0)
    overdue_task_count: int = Field(default=0, ge=0)
    completed_task_count: int = Field(default=0, ge=0)
    failed_outbox_count: int = Field(default=0, ge=0)
    has_incomplete_planning_info: bool = False
    has_conflicting_info: bool = False
    pending_delivery_counts: Dict[str, int] = Field(default_factory=dict)
    warnings: List[str] = Field(default_factory=list)
    evaluated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class CoordinatorDeliveryOutcomeItem(BaseModel):
    """Per-delivery outcome returned by Coordinator delivery processing."""

    model_config = ConfigDict(extra="forbid")

    delivery_id: str
    event_id: str
    shipment_id: str
    delivery_status: DeliveryStatus
    duplicate_ignored: bool = False
    skipped_self_loop: bool = False
    skipped_irrelevant: bool = False
    decision: Optional[ShipmentCoordinationDecision] = None
    error: Optional[str] = None


class CoordinationRunRequest(BaseModel):
    """Configurable bounded execution options for Coordinator orchestration runs."""

    model_config = ConfigDict(extra="forbid")

    recover_leases: bool = True
    cascade: bool = True
    max_cascade_rounds: int = Field(default=3, ge=1, le=10)
    max_items_per_step: int = Field(default=50, ge=1, le=200)
    worker_id: Optional[str] = Field(default=None, min_length=1, max_length=128)

    @field_validator("worker_id", mode="before")
    @classmethod
    def strip_coord_worker_id(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            return value.strip()
        return value


class UserCoordinationRunRequest(BaseModel):
    """End-user shipment coordination options (global lease recovery excluded)."""

    model_config = ConfigDict(extra="forbid")

    recover_leases: bool = False
    cascade: bool = True
    max_cascade_rounds: int = Field(default=3, ge=1, le=10)
    max_items_per_step: int = Field(default=50, ge=1, le=200)


class CoordinatorCycleResponse(BaseModel):
    """Bounded coordination execution summary including remaining backlog and work indicator."""

    model_config = ConfigDict(extra="forbid")

    shipment_id: Optional[str] = None
    recovered_leases: Optional[LeaseRecoveryResponse] = None
    rounds_executed: int = Field(default=0, ge=0)
    max_cascade_rounds: int = Field(default=3, ge=1)
    coordinator_processed: int = Field(default=0, ge=0)
    coordinator_skipped: int = Field(default=0, ge=0)
    coordinator_failed: int = Field(default=0, ge=0)
    documents_processed: int = Field(default=0, ge=0)
    blocker_deliveries_processed: int = Field(default=0, ge=0)
    update_deliveries_processed: int = Field(default=0, ge=0)
    outbox_retried: int = Field(default=0, ge=0)
    outbox_published_on_retry: int = Field(default=0, ge=0)
    outbox_failed: int = Field(default=0, ge=0)
    remaining_pending_deliveries: Dict[str, int] = Field(default_factory=dict)
    remaining_unprocessed_documents: int = Field(default=0, ge=0)
    more_work_available: bool = False
    decisions: List[ShipmentCoordinationDecision] = Field(default_factory=list)
    outcomes: List[CoordinatorDeliveryOutcomeItem] = Field(default_factory=list)
