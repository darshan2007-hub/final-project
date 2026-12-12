# LogiConnect Partner API & Integration Roadmap

## Partner API Authentication
Partner API keys are derived HMAC-SHA256 tokens (`lc_pk_v{version}.{payload}.{sig}`) computed from the organization ID, `PARTNER_API_SECRET`, and `PARTNER_API_KEY_VERSION`. Keys are shown once on issuance and verified by recomputation. To revoke issued keys, increment `PARTNER_API_KEY_VERSION` in backend configuration.

### 1. Issue Partner API Key
```http
POST /api/v1/partner-api/keys
Authorization: Bearer <stakeholder-jwt>
```

### 2. List Assigned Tasks
```http
GET /api/v1/partner-api/tasks
X-API-Key: <partner-api-key>
```

### 3. Push Milestone Update
```http
POST /api/v1/partner-api/shipments/SHP-2026-0001/milestones
X-API-Key: <partner-api-key>
Content-Type: application/json

{
  "stage": "VESSEL_LOADED",
  "notes": "Loaded aboard MV Nordic Horizon"
}
```

### 4. Post Document Reference
```http
POST /api/v1/partner-api/shipments/SHP-2026-0001/document-refs
X-API-Key: <partner-api-key>
Content-Type: application/json

{
  "document_type": "bill_of_lading",
  "file_name": "bl_msku_12345.pdf",
  "mime_type": "application/pdf",
  "file_size_bytes": 102400,
  "summary": "Master B/L issued"
}
```

---

## External Connectivity Roadmap
> **Honest Status Notice**: LogiConnect does **not** claim live government portal connectivity. Carrier tracking uses `MockCarrierAdapter` (`simulated: true`).

| Integration | Category | Current Tier | Notes |
|---|---|---|---|
| **ULIP** | India Logistics Data Interface | Planned / Sandbox-ready | Requires NIC/ULIP API onboarding & entity registration |
| **ICEGATE** | Indian Customs EDI | Planned (Document Prep Only) | LogiConnect prepares/validates drafts; never files directly |
| **E-Way Bill** | GST E-Way Bill Portal | Planned | Requires GSP/NIC credentials |
| **DCSA Carrier APIs** | Ocean Track & Trace | Simulated (`MockCarrierAdapter`) | Deterministic DCSA-style events marked `simulated: true` |
| **Tally** | MSME Accounting | Planned / CSV Export | Commercial Invoice data exportable; no live connector |
| **Zoho Books** | MSME Accounting | Planned / Webhook-ready | Connectable via n8n webhook automation |
