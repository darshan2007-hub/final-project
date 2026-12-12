# LogiConnect New API Routes Overview (Phases 0–5)

| Method & Path | Auth Rule | Real vs Simulated | Purpose |
|---|---|---|---|
| `POST /api/analytics/workflow/evaluate` | `require_authenticated_actor_context` + shipment access (`403` parity for unknown/unauthorized) | Real | 6-stage DAG evaluation & Reverse-BFS blockers |
| `POST /api/analytics/history` | `require_authenticated_actor_context` | Real (historical seed/computed) | Time-series analytics drill-down |
| `POST /api/v1/ecosystem/demo-providers/seed` | `require_authenticated_actor_context` + `ADMIN` (blocked in `production`) | Demo data | Idempotently seed 27 fictional demo providers |
| `DELETE /api/v1/ecosystem/demo-providers` | `require_authenticated_actor_context` + `ADMIN` (blocked in `production`) | Demo data | Remove demo providers while preserving real accounts |
| `GET /api/v1/ecosystem/shipments/{shipment_id}/blocking-reason` | `require_authenticated_actor_context` + role-scoped participant check | Real | Who is blocking, why, and what unlocks next |
| `GET /api/v1/ecosystem/shipments/{shipment_id}/documents/checklist` | `require_authenticated_actor_context` + participant + `_can_view_document` | Real | Derived document checklist (`missing`/`uploaded`/`rejected`/`approved`) |
| `GET /api/v1/ecosystem/shipments/{shipment_id}/documents/cross-check` | `require_authenticated_actor_context` + participant + `_can_view_document` | Real | Read-only Commercial Invoice vs Packing List check |
| `GET /api/v1/ecosystem/providers` | Public directory (`port`, `trade_lane`, `cargo_type`, `require_verified`) | Real + Demo-flagged | Provider discovery, GSTIN/IEC format flags, per-factor `score_breakdown` |
| `GET /api/v1/ecosystem/shipments/{shipment_id}/communications` | `require_authenticated_actor_context` + role-scoped participant check | Real | Task-scoped threads & `OPEN`/`RESOLVED` queries |
| `POST /api/v1/ecosystem/tasks/{task_id}/link` | `require_authenticated_actor_context` + participant check | Real | Issue stateless HMAC-signed no-login task link (72h TTL) |
| `GET /api/v1/public/task-link/{token}` | Stateless HMAC token + IP rate limit | Real | View minimal task info without login |
| `POST /api/v1/public/task-link/{token}/acknowledge` | Stateless HMAC token + IP rate limit | Real | Acknowledge task (`actor=link:<recipient>`) |
| `POST /api/v1/public/task-link/{token}/complete` | Stateless HMAC token + IP rate limit | Real | Complete task respecting prerequisite locking |
| `POST /api/v1/public/task-link/{token}/note` | Stateless HMAC token + IP rate limit | Real | Post task note (`actor=link:<recipient>`) |
| `POST /api/v1/public/task-link/{token}/proof` | Stateless HMAC token + IP rate limit | Real | Upload proof file via `validate_uploaded_file` |
| `POST /api/v1/ecosystem/reminders/run` | `require_authenticated_actor_context` (`ADMIN` or internal agent) | Real | On-demand daily-deduped due-soon/overdue reminders |
| `POST /api/v1/ecosystem/shipments/{shipment_id}/invite-contact` | `require_authenticated_actor_context` (Exporter/Forwarder/Admin) | Real | Stateless signed invite token by email/phone |
| `GET /api/v1/ecosystem/shipments/import/template` | `require_authenticated_actor_context` | Real | Download CSV shipment import template |
| `POST /api/v1/ecosystem/shipments/import/preview` | `require_authenticated_actor_context` (Exporter/Admin) | Real | Dry-run CSV/XLSX import (max 500 rows, writes nothing) |
| `POST /api/v1/ecosystem/shipments/import/commit` | `require_authenticated_actor_context` (Exporter/Admin) | Real | Commit valid CSV/XLSX rows via `create_shipment` |
| `POST /api/v1/ecosystem/intake/extract` | `require_authenticated_actor_context` | Real | In-memory assisted intake extraction for human review |
| `POST /api/v1/partner-api/keys` | `require_authenticated_actor_context` | Real | Issue derived HMAC Partner API key (`X-API-Key`) |
| `GET /api/v1/partner-api/tasks` | `require_partner_api_key` (`X-API-Key`) | Real | List tasks assigned to partner organization |
| `POST /api/v1/partner-api/shipments/{shipment_id}/milestones` | `require_partner_api_key` (`X-API-Key`) + participant check | Real | Push milestone update via Partner API |
| `POST /api/v1/partner-api/shipments/{shipment_id}/document-refs` | `require_partner_api_key` (`X-API-Key`) + participant check | Real | Post document reference via Partner API |
| `POST /api/v1/ecosystem/shipments/{shipment_id}/carrier-sync` | `require_authenticated_actor_context` + participant check | **Simulated** (`simulated: true`) | Sync deterministic `MockCarrierAdapter` DCSA-style events |
