import {
  EcosystemDocumentType,
  SimplifiedDocumentCategory,
  StakeholderRole,
} from '../types';

export const SIMPLIFIED_DOCUMENT_CATEGORIES: SimplifiedDocumentCategory[] = [
  'Commercial Documents',
  'Cargo Documents',
  'Customs Documents',
  'Transport Documents',
  'Pickup & Delivery Documents',
  'Certificates & Others',
];

export interface RoleUploadOption {
  value: EcosystemDocumentType;
  label: string;
  category: SimplifiedDocumentCategory;
}

export const ROLE_UPLOAD_OPTIONS: Record<StakeholderRole, RoleUploadOption[]> = {
  exporter: [
    { value: 'commercial_invoice', label: 'Commercial Invoice', category: 'Commercial Documents' },
    { value: 'packing_list', label: 'Packing List', category: 'Cargo Documents' },
    { value: 'certificate_of_origin', label: 'Certificate of Origin', category: 'Certificates & Others' },
    { value: 'product_certificate', label: 'Product Certificates', category: 'Certificates & Others' },
  ],
  freight_forwarder: [
    { value: 'freight_quotation_doc', label: 'Freight Quotation', category: 'Commercial Documents' },
    { value: 'shipping_instructions', label: 'Shipping Instructions', category: 'Cargo Documents' },
    { value: 'other_shipment_documents', label: 'Other Shipment Documents', category: 'Certificates & Others' },
  ],
  customs: [
    { value: 'shipping_bill', label: 'Shipping Bill', category: 'Customs Documents' },
    { value: 'customs_declaration', label: 'Customs Declaration', category: 'Customs Documents' },
    { value: 'clearance_documents', label: 'Clearance Documents', category: 'Customs Documents' },
  ],
  transporter: [
    { value: 'transport_assignment_doc', label: 'Pickup Receipt', category: 'Pickup & Delivery Documents' },
    { value: 'delivery_challan', label: 'Delivery Challan', category: 'Pickup & Delivery Documents' },
    { value: 'proof_of_delivery', label: 'Proof of Delivery', category: 'Pickup & Delivery Documents' },
  ],
  warehouse: [
    { value: 'goods_received_note', label: 'Goods Received Note', category: 'Pickup & Delivery Documents' },
    { value: 'warehouse_release_note', label: 'Warehouse Release Note', category: 'Pickup & Delivery Documents' },
  ],
  shipping_liner: [
    { value: 'sea_booking_confirmation', label: 'Booking Confirmation', category: 'Transport Documents' },
    { value: 'bill_of_lading', label: 'Bill of Lading', category: 'Transport Documents' },
  ],
  airline: [
    { value: 'flight_booking_confirmation', label: 'Flight Booking Confirmation', category: 'Transport Documents' },
    { value: 'mawb', label: 'Master Air Waybill (MAWB)', category: 'Transport Documents' },
    { value: 'awb', label: 'Air Waybill (AWB)', category: 'Transport Documents' },
  ],
  ground_handler: [
    { value: 'cargo_acceptance_receipt', label: 'Cargo Acceptance Receipt', category: 'Pickup & Delivery Documents' },
    { value: 'security_screening', label: 'Security Screening Certificate', category: 'Customs Documents' },
    { value: 'cargo_loading_confirmation', label: 'Cargo Loading Confirmation', category: 'Cargo Documents' },
  ],
  destination_agent: [
    { value: 'arrival_notice', label: 'Arrival Notice', category: 'Transport Documents' },
    { value: 'delivery_order', label: 'Delivery Order', category: 'Pickup & Delivery Documents' },
    { value: 'proof_of_delivery', label: 'Proof of Delivery', category: 'Pickup & Delivery Documents' },
  ],
  importer: [
    { value: 'purchase_order', label: 'Purchase Order', category: 'Commercial Documents' },
    { value: 'other_shipment_documents', label: 'Other Shipment Documents', category: 'Certificates & Others' },
  ],
  admin: [
    { value: 'other_shipment_documents', label: 'Other Shipment Documents', category: 'Certificates & Others' },
  ],
};

export const DOCUMENT_TYPE_LABELS: Record<EcosystemDocumentType, string> = {
  proforma_invoice: 'Proforma Invoice',
  commercial_invoice: 'Commercial Invoice',
  packing_list: 'Packing List',
  purchase_order: 'Purchase Order',
  certificate_of_origin: 'Certificate of Origin',
  shipping_bill: 'Shipping Bill',
  let_export_order: 'Let Export Order (LEO)',
  vgm_declaration: 'VGM Declaration',
  shipping_instructions: 'Shipping Instructions',
  gate_in_receipt: 'Gate-in Receipt',
  bill_of_lading: 'Bill of Lading',
  master_bill_of_lading: 'Master Bill of Lading',
  house_bill_of_lading: 'House Bill of Lading',
  sea_booking_confirmation: 'Booking Confirmation',
  freight_quotation_doc: 'Freight Quotation',
  transport_assignment_doc: 'Pickup Receipt',
  arrival_notice: 'Arrival Notice',
  delivery_order: 'Delivery Order',
  proof_of_delivery: 'Proof of Delivery',
  awb: 'Air Waybill (AWB)',
  mawb: 'Master Air Waybill (MAWB)',
  hawb: 'House Air Waybill (HAWB)',
  dangerous_goods_declaration: 'Dangerous Goods Declaration',
  security_screening: 'Security Screening Certificate',
  cargo_acceptance_receipt: 'Cargo Acceptance Receipt',
  flight_booking_confirmation: 'Flight Booking Confirmation',
  cargo_loading_confirmation: 'Cargo Loading Confirmation',
  product_certificate: 'Product Certificates',
  other_shipment_documents: 'Other Shipment Documents',
  customs_declaration: 'Customs Declaration',
  clearance_documents: 'Clearance Documents',
  delivery_challan: 'Delivery Challan',
  goods_received_note: 'Goods Received Note',
  warehouse_release_note: 'Warehouse Release Note',
};

const TYPE_TO_CATEGORY: Record<EcosystemDocumentType, SimplifiedDocumentCategory> = {
  proforma_invoice: 'Commercial Documents',
  commercial_invoice: 'Commercial Documents',
  purchase_order: 'Commercial Documents',
  freight_quotation_doc: 'Commercial Documents',
  packing_list: 'Cargo Documents',
  shipping_instructions: 'Cargo Documents',
  vgm_declaration: 'Cargo Documents',
  dangerous_goods_declaration: 'Cargo Documents',
  cargo_loading_confirmation: 'Cargo Documents',
  shipping_bill: 'Customs Documents',
  let_export_order: 'Customs Documents',
  customs_declaration: 'Customs Documents',
  clearance_documents: 'Customs Documents',
  security_screening: 'Customs Documents',
  bill_of_lading: 'Transport Documents',
  master_bill_of_lading: 'Transport Documents',
  house_bill_of_lading: 'Transport Documents',
  sea_booking_confirmation: 'Transport Documents',
  awb: 'Transport Documents',
  mawb: 'Transport Documents',
  hawb: 'Transport Documents',
  flight_booking_confirmation: 'Transport Documents',
  arrival_notice: 'Transport Documents',
  transport_assignment_doc: 'Pickup & Delivery Documents',
  gate_in_receipt: 'Pickup & Delivery Documents',
  delivery_order: 'Pickup & Delivery Documents',
  delivery_challan: 'Pickup & Delivery Documents',
  proof_of_delivery: 'Pickup & Delivery Documents',
  cargo_acceptance_receipt: 'Pickup & Delivery Documents',
  goods_received_note: 'Pickup & Delivery Documents',
  warehouse_release_note: 'Pickup & Delivery Documents',
  certificate_of_origin: 'Certificates & Others',
  product_certificate: 'Certificates & Others',
  other_shipment_documents: 'Certificates & Others',
};

export function getSimplifiedCategory(docType: EcosystemDocumentType): SimplifiedDocumentCategory {
  return TYPE_TO_CATEGORY[docType] ?? 'Certificates & Others';
}
