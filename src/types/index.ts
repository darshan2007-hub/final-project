export type StakeholderRole =
  | 'exporter'
  | 'freight_forwarder'
  | 'transporter'
  | 'customs'
  | 'shipping_liner'
  | 'warehouse'
  | 'airline'
  | 'ground_handler'
  | 'destination_agent'
  | 'importer'
  | 'admin';

export type ShipmentTransportMode = 'SEA_FREIGHT' | 'AIR_FREIGHT';

export type TransportMode = 'Sea Freight' | 'Air Freight' | 'Multimodal' | 'Rail Freight';

export type ShipmentStatus =
  | 'Draft'
  | 'Planning'
  | 'Documentation'
  | 'Customs Review'
  | 'Booking Confirmed'
  | 'In Transit'
  | 'Cleared'
  | 'Action Required';

export type DocumentStatus =
  | 'Uploaded'
  | 'Processing'
  | 'Extracted'
  | 'Validated'
  | 'Needs Review'
  | 'Approved'
  | 'Rejected';

export type TaskPriority = 'Urgent' | 'High' | 'Medium' | 'Low';
export type TaskStatus = 'Pending' | 'In Progress' | 'Under Review' | 'Completed' | 'Blocked';

export type InvitationStatus = 'Accepted' | 'Pending' | 'Declined';
export type AlertSeverity = 'Critical' | 'High' | 'Medium' | 'Low';

export type ActivityType =
  | 'shipment_created'
  | 'planning_generated'
  | 'document_uploaded'
  | 'document_processed'
  | 'task_created'
  | 'task_updated'
  | 'stakeholder_invited'
  | 'collaboration_response'
  | 'transport_updated'
  | 'clearance_updated'
  | 'booking_updated'
  | 'container_allocated'
  | 'bl_updated';

export interface UserProfile {
  id: string;
  name: string;
  email: string;
  role: StakeholderRole;
  company: string;
  title: string;
  phone: string;
  location: string;
  avatarInitials: string;
  avatarUrl?: string;
  timezone: string;
  dateFormat: 'DD MMM YYYY' | 'YYYY-MM-DD' | 'MM/DD/YYYY';
  notifications: {
    documentAlerts: boolean;
    taskAssignments: boolean;
    stakeholderInvites: boolean;
    customsUpdates: boolean;
    dailyDigest: boolean;
  };
}

export interface ShipmentStakeholder {
  id: string;
  shipmentId: string;
  name: string;
  company: string;
  role: StakeholderRole;
  email: string;
  phone: string;
  invitationStatus: InvitationStatus;
  invitedAt: string;
  respondedAt?: string;
  responsibilities: string;
}

export interface Shipment {
  id: string;
  reference: string;
  name: string;
  cargoDescription: string;
  cargoCategory: string;
  quantity: string;
  weightKg: number;
  volumeCbm: number;
  packagingType: string;
  specialRequirements: string[];
  originCountry: string;
  originLocation: string;
  originPort: string;
  destinationCountry: string;
  destinationLocation: string;
  destinationPort: string;
  preferredPorts: string;
  transportMode: TransportMode;
  expectedDeparture: string;
  expectedArrival: string;
  specialInstructions: string;
  notes: string;
  status: ShipmentStatus;
  lastUpdated: string;
  createdAt: string;
  incoterms: string;
  hsCode: string;
  vesselName?: string;
  bookingReference?: string;
  containerAllocation?: string;
  customsDeclarationNo?: string;
  exporterCompany?: string;
  forwarderCompany?: string;
  invoiceNumber?: string;
  invoiceValue?: string;
  currency?: string;
  paymentTerms?: string;
  packagesCount?: number;
  chargeableWeightKg?: number;
  dimensionsCm?: string;
  cargoReadyDate?: string;
  serviceModeDetail?: 'FCL' | 'LCL';
  containerQuantity?: number;
  preferredVesselDate?: string;
  preferredFlightDate?: string;
  assignedVehicleNumber?: string;
  shipperDetails?: string;
  consigneeDetails?: string;
  isDangerousGoods?: boolean;
  dgUnNumber?: string;
}

export interface ExtractedField {
  key: string;
  label: string;
  value: string;
  confidence: number;
  status: 'matched' | 'warning' | 'missing';
  note?: string;
}

export interface DocumentItem {
  id: string;
  shipmentId: string;
  shipmentRef: string;
  name: string;
  type:
    | 'Commercial Invoice'
    | 'Packing List'
    | 'Bill of Lading'
    | 'Certificate of Origin'
    | 'Customs Declaration'
    | 'Phytosanitary Certificate'
    | 'Insurance Policy'
    | 'VGM Declaration'
    | 'Transport Receipt'
    | 'Proof of Delivery'
    | 'Shipping Instructions'
    | 'Cargo Manifest'
    | 'Air Waybill (AWB)'
    | 'Master Air Waybill (MAWB)'
    | 'House Air Waybill (HAWB)'
    | 'Dangerous Goods Declaration'
    | 'Security Screening Certificate'
    | 'Air Cargo Acceptance Receipt'
    | 'Flight Booking Confirmation'
    | 'Cargo Loading Confirmation';
  fileName: string;
  fileSize: string;
  uploadDate: string;
  uploadedBy: string;
  uploadedByRole: StakeholderRole;
  processingStatus: 'Queued' | 'Completed' | 'Flagged';
  validationStatus: 'Passed' | 'Issues Found' | 'Pending';
  reviewStatus: DocumentStatus;
  missingFields: string[];
  errors: string[];
  extractedFields: ExtractedField[];
  reviewerNotes?: string;
}

export interface ChecklistItem {
  id: string;
  shipmentId: string;
  documentType: DocumentItem['type'];
  requiredBy: StakeholderRole;
  mandatory: boolean;
  status: 'Missing' | 'Uploaded' | 'Verified';
  documentId?: string;
}

export interface LogisticsTask {
  id: string;
  shipmentId: string;
  shipmentRef: string;
  title: string;
  description: string;
  assignedStakeholder: string;
  assignedRole: StakeholderRole;
  dueDate: string;
  priority: TaskPriority;
  status: TaskStatus;
  createdAt: string;
}

export interface ActivityEvent {
  id: string;
  shipmentId: string;
  shipmentRef: string;
  type: ActivityType;
  title: string;
  description: string;
  date: string;
  time: string;
  actorName: string;
  actorRole: StakeholderRole | 'ai_planner';
  actorCompany: string;
}

export interface PortOption {
  id: string;
  name: string;
  code: string;
  country: string;
  role: 'Origin' | 'Transshipment' | 'Destination';
  congestionLevel: 'Low' | 'Moderate' | 'Elevated';
  avgDwellHours: number;
  customsDigitization: string;
  recommended: boolean;
  rationale: string;
}

export interface RouteOption {
  id: string;
  name: string;
  mode: TransportMode;
  corridor: string;
  transitDays: number;
  reliabilityScore: number;
  estimatedCostIndex: string;
  transshipmentStops: number;
  co2EstimateTons: number;
  recommended: boolean;
  highlights: string;
  waypoints: string[];
}

export interface PartnerOption {
  id: string;
  company: string;
  role: StakeholderRole;
  headquarters: string;
  corridorExperience: string;
  onTimeRate: string;
  activeCapacity: string;
  recommended: boolean;
  rationale: string;
}

export interface AIPlan {
  shipmentId: string;
  generatedAt: string;
  cargoAnalysis: {
    summary: string;
    handlingClassification: string;
    containerRecommendation: string;
    planningConsiderations: string[];
  };
  ports: PortOption[];
  routes: RouteOption[];
  partners: PartnerOption[];
  planningSummary: {
    headline: string;
    recommendedStrategy: string;
    warnings: string[];
    considerations: string[];
  };
}

export interface BlockerAlert {
  id: string;
  shipmentId: string;
  shipmentRef: string;
  title: string;
  category:
    | 'Missing Document'
    | 'Delayed Task'
    | 'Validation Issue'
    | 'Pending Stakeholder'
    | 'Shipment Blocker';
  severity: AlertSeverity;
  description: string;
  ownerRole: StakeholderRole;
  detectedAt: string;
  sourceMode: 'Live Workspace' | 'Simulated Scenario';
  resolved: boolean;
  recommendedAction: string;
  targetPath: string;
}

export interface ToastMessage {
  id: string;
  title: string;
  description?: string;
  variant: 'success' | 'info' | 'warning' | 'error';
}

/* ============================================================================
   FIVE-ROLE DOMAIN MODELS (TRANSPORTER, FORWARDER QUOTES, CUSTOMS, LINER)
============================================================================ */

export type TransportStage =
  | 'Assignment Received'
  | 'Assignment Accepted'
  | 'Vehicle Dispatched'
  | 'Cargo Picked Up'
  | 'In Transit'
  | 'Reached Port'
  | 'Cargo Delivered';

export interface TransportUpdateLog {
  id: string;
  stage: TransportStage;
  timestamp: string;
  location: string;
  remarks: string;
  documentAttached?: string;
}

export interface TransportAssignment {
  id: string;
  assignmentCode: string;
  shipmentId: string;
  shipmentRef: string;
  exporter: string;
  cargoDescription: string;
  weightKg: number;
  packages: string;
  pickupLocation: string;
  deliveryLocation: string;
  pickupDate: string;
  deliveryDeadline: string;
  priority: TaskPriority;
  decision: 'Pending' | 'Accepted' | 'Rejected';
  rejectionReason?: string;
  stage: TransportStage;
  vehicleNumber: string;
  vehicleType: string;
  containerCapacity: string;
  driverName: string;
  driverPhone: string;
  specialInstructions: string;
  scheduleTime: string;
  updates: TransportUpdateLog[];
}

export interface FreightQuotation {
  id: string;
  shipmentId: string;
  shipmentRef: string;
  exporterName: string;
  cargoType: string;
  origin: string;
  destination: string;
  weightKg: number;
  requiredDelivery: string;
  estimatedCost: string;
  transitDays: number;
  status: 'Pending' | 'Prepared' | 'Sent';
  notes: string;
}

export type ClearanceStatus =
  | 'Documents Pending'
  | 'Under Verification'
  | 'Declaration Prepared'
  | 'Submitted'
  | 'Examination Required'
  | 'Clearance Approved'
  | 'Clearance Rejected';

export interface ClearanceRecord {
  id: string;
  shipmentId: string;
  shipmentRef: string;
  exporter: string;
  cargo: string;
  hsCode: string;
  commercialValue: string;
  destination: string;
  declarationRef: string;
  submissionDate: string;
  status: ClearanceStatus;
  pendingRequirement: string;
  clearanceDate: string;
  notes: string;
}

export type ContainerSizeType =
  | '20FT Standard'
  | '40FT Standard'
  | '40FT High Cube'
  | 'Refrigerated Container';

export interface BookingRequest {
  id: string;
  bookingRef: string;
  shipmentId: string;
  shipmentRef: string;
  exporter: string;
  forwarder: string;
  cargoDescription: string;
  weightKg: number;
  packages: string;
  originPort: string;
  destinationPort: string;
  preferredSailingDate: string;
  containerType: ContainerSizeType;
  specialInstructions: string;
  status: 'Pending' | 'Confirmed' | 'Rejected' | 'Info Requested';
  remarks?: string;
}

export interface ContainerAllocation {
  id: string;
  shipmentId: string;
  shipmentRef: string;
  bookingRef: string;
  containerNumber: string;
  containerType: ContainerSizeType;
  capacity: string;
  allocationStatus: 'Pending' | 'Allocated';
  gateInStatus: 'Not Arrived' | 'Gate-In Scheduled' | 'Gate-In Confirmed';
  allocationDate: string;
  gateInDeadline: string;
  remarks: string;
}

export type SailingStatus =
  | 'Scheduled'
  | 'Booking Open'
  | 'Booking Confirmed'
  | 'Departed'
  | 'In Transit'
  | 'Arrived'
  | 'Delayed';

export interface VesselSailing {
  id: string;
  vesselName: string;
  voyageNumber: string;
  originPort: string;
  destinationPort: string;
  etd: string;
  eta: string;
  atd: string;
  ata: string;
  status: SailingStatus;
  shipmentRefs: string[];
}

export type BillOfLadingStatus = 'Draft B/L' | 'B/L Under Review' | 'Final B/L Issued';

export interface BillOfLadingRecord {
  id: string;
  blNumber: string;
  shipmentId: string;
  shipmentRef: string;
  status: BillOfLadingStatus;
  shipper: string;
  consignee: string;
  notifyParty: string;
  vesselName: string;
  voyageNumber: string;
  portOfLoading: string;
  portOfDischarge: string;
  cargoDescription: string;
  packages: string;
  grossWeight: string;
  containerNumber: string;
  freightTerms: string;
  issueDate: string;
}

// =========================================================================
// Multi-Provider Logistics Ecosystem Types
// =========================================================================

export type ProviderCategory =
  | 'freight_forwarder'
  | 'customs_broker'
  | 'transporter'
  | 'shipping_line'
  | 'warehouse'
  | 'airline'
  | 'ground_handler'
  | 'destination_agent'
  | 'importer';

export type ServiceCategory =
  | 'freight_quotation'
  | 'customs_clearance'
  | 'cargo_transportation'
  | 'warehousing'
  | 'shipping_line_booking'
  | 'airline_booking'
  | 'airport_ground_handling'
  | 'destination_handling';

export type VerificationStatusType = 'verified' | 'pending_verification' | 'rejected' | 'unverified';

export interface VerificationHistoryEntry {
  decision: VerificationStatusType;
  reviewer_user_id: string;
  reviewer_name: string;
  notes: string;
  decided_at: string;
}

export interface ProviderReview {
  review_id: string;
  author_user_id?: string | null;
  author_name: string;
  author_role?: string;
  shipment_id?: string | null;
  rating: number;
  comment: string;
  source?: 'platform' | 'external';
  created_at: string;
}

export interface ProviderAccount {
  provider_id: string;
  user_id: string;
  role: string;
  company_name: string;
  logo_initials: string;
  category: ProviderCategory;
  location: string;
  country: string;
  latitude: number;
  longitude: number;
  services_offered: string[];
  supported_modes: ShipmentTransportMode[];
  operating_regions: string[];
  trade_lanes: string[];
  supported_cargo_types: string[];
  available_vehicle_types: string[];
  max_vehicle_capacity_kg?: number | null;
  is_available: boolean;
  availability_note: string;
  contact_name: string;
  contact_email: string;
  contact_phone: string;
  verification_status: VerificationStatusType;
  registration_number?: string;
  tax_id?: string;
  verification_notes?: string;
  verification_documents?: string[];
  verification_submitted_at?: string | null;
  verification_history?: VerificationHistoryEntry[];
  rating: number | null;
  rating_source: 'platform' | 'external' | 'none';
  rating_is_demo?: boolean;
  review_count: number;
  reviews: ProviderReview[];
  completed_jobs_count: number;
  estimated_base_rate_inr?: number | null;
  avg_transit_days?: number | null;
  is_demo?: boolean;
  description?: string;
  service_locations?: string[];
  special_handling_capabilities?: string[];
  indicative_pricing_note?: string;
  verification_label?: string | null;
  profile_complete?: boolean;
  missing_profile_fields?: string[];
  response_time_hours?: number | null;
  created_at: string;
}

export interface ProviderExclusionDiagnostic {
  provider_id: string;
  company_name: string;
  category: ProviderCategory;
  profile_complete: boolean;
  missing_profile_fields: string[];
  exclusion_reasons: string[];
}

export interface ProviderMatchResult {
  provider: ProviderAccount;
  is_recommended: boolean;
  match_score: number;
  score_breakdown?: Record<string, number>;
  match_reasons: string[];
}

export const SHIPMENT_MILESTONE_STAGES = [
  'SHIPMENT_CREATED',
  'REQUEST_SUBMITTED',
  'UNDER_REVIEW',
  'QUOTATION_SUBMITTED',
  'QUOTATION_ACCEPTED',
  'BOOKING_CONFIRMED',
  'CARGO_READY',
  'PICKUP_SCHEDULED',
  'CARGO_PICKED_UP',
  'PORT_RECEIVED',
  'CUSTOMS_CLEARED',
  'VESSEL_LOADED',
  'BILL_OF_LADING_ISSUED',
  'VESSEL_DEPARTED',
  'DESTINATION_ARRIVED',
  'IMPORT_CLEARED',
  'OUT_FOR_DELIVERY',
  'DELIVERED',
  'SHIPMENT_CLOSED',
] as const;

export const AIR_MILESTONE_STAGES = [
  'AIR_SHIPMENT_CREATED',
  'AIR_QUOTATION_REQUESTED',
  'AIR_QUOTATION_RECEIVED',
  'AIR_QUOTATION_ACCEPTED',
  'AIR_BOOKING_REQUESTED',
  'AIR_BOOKING_CONFIRMED',
  'CARGO_READY',
  'PICKUP_SCHEDULED',
  'CARGO_PICKED_UP',
  'AIRPORT_CARGO_RECEIVED',
  'SECURITY_SCREENING_COMPLETED',
  'EXPORT_CUSTOMS_CLEARED',
  'CARGO_ACCEPTED_FOR_CARRIAGE',
  'AWB_ISSUED',
  'CARGO_LOADED',
  'FLIGHT_DEPARTED',
  'IN_TRANSIT',
  'FLIGHT_ARRIVED',
  'DESTINATION_CARGO_RECEIVED',
  'IMPORT_CUSTOMS_CLEARED',
  'CARGO_RELEASED',
  'OUT_FOR_DELIVERY',
  'DELIVERED',
  'AIR_SHIPMENT_CLOSED',
] as const;

export type ShipmentMilestoneStage =
  | (typeof SHIPMENT_MILESTONE_STAGES)[number]
  | (typeof AIR_MILESTONE_STAGES)[number];

export interface AssignedProviderSlot {
  category: ProviderCategory;
  provider_id: string;
  provider_user_id: string;
  company_name: string;
  assigned_by: string;
  assigned_at: string;
  quotation_id?: string | null;
  status: 'assigned' | 'completed';
}

export interface MilestoneHistoryEntry {
  stage: ShipmentMilestoneStage;
  responsible_provider_id?: string | null;
  responsible_provider_name: string;
  responsible_role: string;
  updated_by_user_id: string;
  notes: string;
  updated_at: string;
}

export interface EcosystemShipmentRecord {
  shipment_id: string;
  transport_mode: ShipmentTransportMode;
  shipment_name: string;
  exporter_id: string;
  exporter_name: string;
  origin: string;
  origin_port: string;
  destination: string;
  destination_port: string;
  cargo_name: string;
  cargo_type: string;
  hs_code: string;
  packages_count?: number | null;
  gross_weight_kg: number;
  chargeable_weight_kg?: number | null;
  dimensions_cm?: string | null;
  container_type: string;
  service_mode_detail?: 'FCL' | 'LCL' | null;
  container_quantity?: number | null;
  cargo_ready_date?: string | null;
  required_service_date: string;
  preferred_vessel_date?: string | null;
  preferred_flight_date?: string | null;
  shipper_details?: string | null;
  consignee_details?: string | null;
  is_dangerous_goods?: boolean;
  dg_un_number?: string | null;
  special_handling?: string | null;
  additional_instructions?: string;
  quotation_status?: string;
  carrier_booking_status?: string;
  transport_assignment_status?: string;
  assigned_vehicle_id?: string | null;
  assigned_vehicle_number?: string | null;
  current_milestone: ShipmentMilestoneStage;
  milestone_history: MilestoneHistoryEntry[];
  assigned_providers: Partial<Record<ProviderCategory, AssignedProviderSlot>>;
  created_at: string;
  updated_at: string;
}

export type ServiceRequestStatus =
  | 'pending'
  | 'accepted'
  | 'rejected'
  | 'info_requested'
  | 'quotation_submitted'
  | 'selected'
  | 'closed';

export interface ServiceRequestRecord {
  request_id: string;
  shipment_id: string;
  shipment_name: string;
  exporter_id: string;
  exporter_name: string;
  service_category: ServiceCategory;
  provider_id: string;
  provider_user_id: string;
  provider_name: string;
  origin: string;
  destination: string;
  cargo_summary: string;
  required_service_date: string;
  additional_instructions: string;
  status: ServiceRequestStatus;
  provider_response_note: string;
  created_at: string;
  updated_at: string;
}

export type QuotationStatus =
  | 'submitted'
  | 'revised'
  | 'accepted'
  | 'unselected'
  | 'rejected'
  | 'withdrawn';

export interface QuotationRecord {
  quotation_id: string;
  service_request_id: string;
  shipment_id: string;
  provider_id: string;
  provider_user_id: string;
  provider_name: string;
  quotation_type: 'freight_forwarder' | 'transporter';
  currency: string;
  freight_charges?: number | null;
  transport_charges?: number | null;
  handling_charges?: number | null;
  customs_charges?: number | null;
  other_charges?: number | null;
  total_cost: number;
  transit_time_days: number;
  origin: string;
  destination: string;
  service_details: string;
  included_charges: string[];
  excluded_charges: string[];
  validity_until: string;
  terms: string;
  carrier_or_shipping_line?: string | null;
  vessel_or_flight_info?: string | null;
  airline_name?: string | null;
  flight_routing?: string | null;
  chargeable_weight_kg?: number | null;
  rate_per_kg?: number | null;
  fuel_surcharge?: number | null;
  security_surcharge?: number | null;
  revision_number: number;
  revision_note: string;
  is_estimate: boolean;
  status: QuotationStatus;
  created_at: string;
  updated_at?: string | null;
  decided_at?: string | null;
}

export type EcosystemDocumentType =
  | 'proforma_invoice'
  | 'commercial_invoice'
  | 'packing_list'
  | 'purchase_order'
  | 'certificate_of_origin'
  | 'shipping_bill'
  | 'let_export_order'
  | 'vgm_declaration'
  | 'shipping_instructions'
  | 'gate_in_receipt'
  | 'bill_of_lading'
  | 'master_bill_of_lading'
  | 'house_bill_of_lading'
  | 'sea_booking_confirmation'
  | 'freight_quotation_doc'
  | 'transport_assignment_doc'
  | 'arrival_notice'
  | 'delivery_order'
  | 'proof_of_delivery'
  | 'awb'
  | 'mawb'
  | 'hawb'
  | 'dangerous_goods_declaration'
  | 'security_screening'
  | 'cargo_acceptance_receipt'
  | 'flight_booking_confirmation'
  | 'cargo_loading_confirmation'
  | 'product_certificate'
  | 'other_shipment_documents'
  | 'customs_declaration'
  | 'clearance_documents'
  | 'delivery_challan'
  | 'goods_received_note'
  | 'warehouse_release_note';

export type SimplifiedDocumentCategory =
  | 'Commercial Documents'
  | 'Cargo Documents'
  | 'Customs Documents'
  | 'Transport Documents'
  | 'Pickup & Delivery Documents'
  | 'Certificates & Others';

export interface DocumentFieldComparisonItem {
  field: string;
  extracted_value?: string | null;
  shipment_value?: string | null;
  status: 'match' | 'mismatch' | 'missing';
}

export type EcosystemDocumentStatus =
  | 'PENDING'
  | 'UPLOADED'
  | 'UNDER_REVIEW'
  | 'APPROVED'
  | 'REJECTED'
  | 'SUPERSEDED';

export interface DocumentReviewHistoryEntry {
  status: string;
  reviewer_user_id: string;
  reviewer_name: string;
  reviewer_role: string;
  note: string;
  reviewed_at: string;
}

export interface EcosystemDocumentRecord {
  document_id: string;
  shipment_id: string;
  document_type: EcosystemDocumentType;
  file_name: string;
  mime_type: string;
  file_size_bytes: number;
  file_format?: string | null;
  storage_key?: string | null;
  checksum_sha256?: string | null;
  version: number;
  previous_document_id?: string | null;
  status: EcosystemDocumentStatus;
  uploaded_by_user_id: string;
  uploaded_by_name: string;
  uploaded_by_role: string;
  uploaded_at: string;
  summary: string;
  review_note: string;
  rejection_reason?: string;
  reviewed_by_user_id?: string | null;
  reviewed_by_name?: string | null;
  reviewed_at?: string | null;
  review_history?: DocumentReviewHistoryEntry[];
  allowed_categories: ProviderCategory[];
  requires_authorized_external_issuance: boolean;
  issuance_notice?: string | null;
  category?: SimplifiedDocumentCategory | string;
  ai_detected_type?: string | null;
  ai_confidence?: number | null;
  ai_processing_status?: string;
  extracted_fields?: Record<string, unknown>;
  detected_shipment_ref?: string | null;
  field_comparison?: DocumentFieldComparisonItem[];
  ai_disclaimer?: string;
}

export interface MilestoneDocumentEligibility {
  document_type: EcosystemDocumentType;
  label: string;
  eligible: boolean;
  required_stage: ShipmentMilestoneStage;
  reason: string;
  external_issuer_note?: string | null;
}

export interface WarehouseOperationRecord {
  operation_id: string;
  shipment_id: string;
  provider_id: string;
  provider_name: string;
  operation_type: 'cargo_receiving' | 'storage_update' | 'cargo_release';
  bay_location: string;
  packages_received: number;
  temperature_c?: number | null;
  humidity_pct?: number | null;
  storage_status: 'awaiting_cargo' | 'received' | 'in_storage' | 'released';
  remarks: string;
  recorded_by_user_id: string;
  recorded_at: string;
}

export interface AirBookingRecord {
  air_booking_id: string;
  shipment_id: string;
  airline_provider_id: string;
  airline_user_id: string;
  airline_name: string;
  flight_number: string;
  booking_reference: string;
  departure_airport: string;
  arrival_airport: string;
  scheduled_departure: string;
  scheduled_arrival: string;
  actual_departure?: string | null;
  actual_arrival?: string | null;
  space_status: 'requested' | 'confirmed' | 'waitlisted' | 'cancelled';
  booking_status:
    | 'requested'
    | 'confirmed'
    | 'departed'
    | 'in_transit'
    | 'arrived'
    | 'delayed'
    | 'cancelled';
  awb_number?: string | null;
  mawb_number?: string | null;
  hawb_number?: string | null;
  tracking_provenance: 'manual_milestone' | 'carrier_api_unintegrated';
  delay_reason?: string | null;
  remarks: string;
  updated_by_user_id: string;
  created_at: string;
  updated_at: string;
}

export interface GroundHandlingOperationRecord {
  handling_id: string;
  shipment_id: string;
  provider_id: string;
  provider_name: string;
  operation_type:
    | 'cargo_acceptance'
    | 'security_screening'
    | 'carriage_acceptance'
    | 'cargo_loading'
    | 'destination_receiving'
    | 'cargo_release';
  terminal_location: string;
  packages_accepted: number;
  security_screening_status: 'pending' | 'cleared' | 'hold';
  screening_method: string;
  uld_number?: string | null;
  remarks: string;
  recorded_by_user_id: string;
  recorded_at: string;
}

export interface ShipmentCommunicationMessage {
  message_id: string;
  shipment_id: string;
  sender_user_id: string;
  sender_name: string;
  sender_role: string;
  message_type: 'chat' | 'document_query' | 'task_assignment' | 'task_acknowledgement';
  body: string;
  document_id?: string | null;
  target_provider_category?: ProviderCategory | null;
  task_title?: string | null;
  acknowledged: boolean;
  acknowledged_by?: string | null;
  acknowledged_at?: string | null;
  created_at: string;
}

export interface EcosystemNotificationRecord {
  notification_id: string;
  recipient_user_id: string;
  recipient_role: string;
  shipment_id: string;
  category: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

export interface ShipmentActivityEntry {
  activity_id: string;
  shipment_id: string;
  actor_user_id: string;
  actor_name: string;
  actor_role: string;
  action: string;
  description: string;
  created_at: string;
}

export interface CarrierAvailabilityCheckRecord {
  check_id: string;
  shipment_id: string;
  mode: ShipmentTransportMode;
  carrier_name: string;
  carrier_code: string;
  vessel_or_flight_name: string;
  voyage_or_flight_number: string;
  origin_port: string;
  destination_port: string;
  estimated_departure: string;
  estimated_arrival: string;
  space_or_container_availability: string;
  booking_availability: string;
  estimated_freight_charges?: number | null;
  currency: string;
  source: 'external_api' | 'manual_entry';
  source_label: string;
  checked_at: string;
  checked_by_user_id: string;
  checked_by_name: string;
  notes: string;
}

export interface CarrierScheduleQueryResponse {
  shipment_id: string;
  mode: ShipmentTransportMode;
  origin_port: string;
  destination_port: string;
  live_integration_available: boolean;
  integration_message: string;
  fetched_at: string;
  recorded_checks: CarrierAvailabilityCheckRecord[];
}

export interface CarrierBookingRecord {
  booking_id: string;
  shipment_id: string;
  mode: ShipmentTransportMode;
  carrier_name: string;
  carrier_code: string;
  booking_reference: string;
  vessel_or_flight_name: string;
  voyage_or_flight_number: string;
  origin_port: string;
  destination_port: string;
  scheduled_departure: string;
  scheduled_arrival: string;
  container_or_space_details: string;
  booking_status: 'requested' | 'confirmed' | 'cancelled';
  source: 'external_api' | 'manual_entry';
  source_label: string;
  confirmed_by_user_id: string;
  confirmed_by_name: string;
  confirmed_by_role: string;
  confirmed_at: string;
  updated_at: string;
  notes: string;
}

export type VehicleTrackingStatus =
  | 'assigned'
  | 'en_route_to_pickup'
  | 'cargo_picked_up'
  | 'in_transit'
  | 'reached_port_or_airport'
  | 'delivered'
  | 'delay_reported';

export interface VehicleDetailsRecord {
  vehicle_id: string;
  shipment_id: string;
  transporter_provider_id: string;
  transporter_user_id: string;
  transport_company_name: string;
  vehicle_number: string;
  vehicle_type: string;
  vehicle_capacity: string;
  driver_name: string;
  driver_contact: string;
  pickup_location: string;
  delivery_destination: string;
  expected_departure_time: string;
  expected_arrival_time: string;
  tracking_reference_id?: string | null;
  gps_available: boolean;
  gps_provider?: string | null;
  confirmation_status: 'pending_confirmation' | 'confirmed' | 'rejected';
  shared_with_exporter: boolean;
  confirmed_by_user_id?: string | null;
  confirmed_by_name?: string | null;
  confirmed_at?: string | null;
  current_status: VehicleTrackingStatus;
  last_known_location: string;
  last_updated_at: string;
  created_at: string;
  notes: string;
}

export interface VehicleTrackingEventRecord {
  event_id: string;
  shipment_id: string;
  vehicle_id: string;
  vehicle_number: string;
  status: VehicleTrackingStatus;
  location: string;
  note: string;
  estimated_arrival?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  source: 'gps_api' | 'manual_update';
  source_label: string;
  recorded_by_user_id: string;
  recorded_by_name: string;
  recorded_by_role: string;
  recorded_at: string;
}

export interface VehicleTrackingViewResponse {
  vehicle: VehicleDetailsRecord;
  shipment: EcosystemShipmentRecord;
  live_gps_available: boolean;
  tracking_status_banner: string;
  events: VehicleTrackingEventRecord[];
}

export interface EcosystemCustomsClearanceRecord {
  clearance_id: string;
  shipment_id: string;
  exporter_name: string;
  cargo: string;
  hs_code: string;
  commercial_value: string;
  destination: string;
  declaration_ref: string;
  submission_date: string;
  status:
    | 'Documents Pending'
    | 'Under Verification'
    | 'Declaration Prepared'
    | 'Submitted'
    | 'Examination Required'
    | 'Clearance Approved'
    | 'Clearance Rejected';
  pending_requirement: string;
  clearance_date: string;
  notes: string;
  updated_by_user_id: string;
  updated_by_name: string;
  updated_at: string;
}

export interface EcosystemContainerAllocationRecord {
  container_id: string;
  shipment_id: string;
  booking_ref: string;
  container_number: string;
  container_type: string;
  capacity: string;
  allocation_status: 'Pending' | 'Allocated';
  gate_in_status: 'Not Arrived' | 'Gate-In Scheduled' | 'Gate-In Confirmed';
  allocation_date: string;
  gate_in_deadline: string;
  remarks: string;
  updated_by_user_id: string;
  updated_at: string;
}

export interface EcosystemShipmentTaskRecord {
  task_id: string;
  shipment_id: string;
  title: string;
  description: string;
  assigned_role: string;
  assigned_to_name: string;
  priority: 'Low' | 'Medium' | 'High' | 'Urgent';
  due_date: string;
  status: 'Pending' | 'In Progress' | 'Blocked' | 'Completed';
  created_by_user_id: string;
  created_by_name: string;
  created_at: string;
  updated_at: string;
}

export interface IntegrationHealthItem {
  name: string;
  category: string;
  status: 'connected' | 'configured_unverified' | 'manual_fallback' | 'mock_only' | 'not_configured';
  mode: string;
  details: string;
}

export interface IntegrationStatusResponse {
  overall_status: string;
  checked_at: string;
  integrations: IntegrationHealthItem[];
}

export interface EcosystemOverviewResponse {
  shipments: EcosystemShipmentRecord[];
  service_requests: ServiceRequestRecord[];
  quotations: QuotationRecord[];
  documents: EcosystemDocumentRecord[];
  warehouse_operations: WarehouseOperationRecord[];
  air_bookings: AirBookingRecord[];
  ground_handling_operations: GroundHandlingOperationRecord[];
  availability_checks: CarrierAvailabilityCheckRecord[];
  carrier_bookings: CarrierBookingRecord[];
  vehicles: VehicleDetailsRecord[];
  vehicle_tracking_events: VehicleTrackingEventRecord[];
  customs_clearances: EcosystemCustomsClearanceRecord[];
  container_allocations: EcosystemContainerAllocationRecord[];
  shipment_tasks: EcosystemShipmentTaskRecord[];
  messages: ShipmentCommunicationMessage[];
  notifications: EcosystemNotificationRecord[];
  activity: ShipmentActivityEntry[];
}

export type DocumentTemplateId =
  | 'bill_of_lading'
  | 'international_freight_quotation'
  | 'domestic_freight_quotation'
  | 'commercial_invoice';

export interface DocumentTemplateSummary {
  template_id: DocumentTemplateId;
  title: string;
  subtitle: string;
  document_type: EcosystemDocumentType;
  allowed_roles: string[];
  supported_modes: ShipmentTransportMode[];
  currency?: string | null;
  draft_disclaimer: string;
}

export interface TemplateLineItem {
  container_marks?: string;
  packages?: string;
  description?: string;
  hs_code?: string;
  gross_weight?: string;
  cbm?: string;
  dims_cm?: string;
  weight?: string;
  rate_per_kg?: string;
  amount?: string;
  qty?: string;
  unit?: string;
  net_weight?: string;
  unit_price?: string;
  total_value?: string;
}

export interface TemplateFieldSpec {
  key: string;
  label: string;
  section: string;
  required: boolean;
  value: string;
  missing: boolean;
  source_hint: string;
}

export interface DocumentTemplatePrefillResponse {
  template_id: DocumentTemplateId;
  title: string;
  shipment_id: string;
  document_type: EcosystemDocumentType;
  draft_disclaimer: string;
  fields: TemplateFieldSpec[];
  line_items: TemplateLineItem[];
  missing_mandatory_fields: string[];
  default_shared_categories: ProviderCategory[];
}
