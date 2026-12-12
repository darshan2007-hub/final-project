"""Shipment-scoped RAG retriever integrating DocumentService, DocumentStorageBackend, and 5-Agent state."""

from __future__ import annotations

import logging
import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from app.blocker_service import BlockerService
from app.chatbot.chatbot_schemas import ChatSourceReference
from app.coordinator_service import CoordinatorService
from app.data_loader import LogisticsDataLoader, RecordNotFoundError
from app.document_agent import DocumentQuarantinedError
from app.document_extractor import DocumentExtractionError, DocumentExtractor
from app.document_service import DocumentService
from app.document_storage import StorageAccessError
from app.schemas import DocumentMetadata, DocumentStatus
from app.update_service import UpdateService

logger = logging.getLogger(__name__)

_WORD_RE = re.compile(r"[a-z0-9_]{2,}")
_PAGE_REF_RE = re.compile(r"page[=:]?\s*(\d+)", re.IGNORECASE)

_STOPWORDS: Set[str] = {
    "the",
    "is",
    "at",
    "of",
    "and",
    "or",
    "to",
    "for",
    "in",
    "on",
    "are",
    "was",
    "were",
    "what",
    "which",
    "who",
    "when",
    "where",
    "my",
    "this",
    "that",
    "with",
    "any",
    "can",
    "you",
    "tell",
    "me",
    "explain",
    "summarize",
    "status",
    "shipment",
}


@dataclass
class RetrievedChunk:
    """Single ranked document chunk or extracted field summary."""

    document_id: str
    filename: str
    text: str
    page: Optional[int] = None
    source_type: str = "document"
    score: float = 0.0
    metadata_fields: Dict[str, str] = field(default_factory=dict)


@dataclass
class RetrievedShipmentContext:
    """Authorized context bundle passed into prompt construction and grounded synthesis."""

    shipment_id: str
    shipment_summary: str
    requirements_summary: str
    blockers_summary: str
    updates_and_tasks_summary: str
    documents: List[DocumentMetadata]
    ranked_chunks: List[RetrievedChunk]
    all_extracted_fields: Dict[str, List[Tuple[str, str, str]]]  # field -> [(doc_id, filename, val)]
    validation_findings: List[Tuple[str, str, str]]  # [(doc_id, filename, issue_msg)]
    missing_doc_types: List[str]
    retrieval_warnings: List[str] = field(default_factory=list)
    sources: List[ChatSourceReference] = field(default_factory=list)


def _as_str(val: object) -> str:
    return str(getattr(val, "value", val))


def _tokenize(text: str) -> List[str]:
    return [tok for tok in _WORD_RE.findall(text.lower()) if tok not in _STOPWORDS]


def _extract_page_num(ref: Optional[str]) -> Optional[int]:
    if not ref:
        return None
    m = _PAGE_REF_RE.search(ref)
    if m:
        val = int(m.group(1))
        return val if val >= 1 else None
    return None


class DocumentRetriever:
    """Retrieves and ranks authorized shipment documents and 5-agent workflow state."""

    def __init__(
        self,
        *,
        data_loader: LogisticsDataLoader,
        document_service: DocumentService,
        blocker_service: BlockerService,
        update_service: UpdateService,
        coordinator_service: CoordinatorService,
        extractor: Optional[DocumentExtractor] = None,
    ) -> None:
        self.data_loader = data_loader
        self.document_service = document_service
        self.blocker_service = blocker_service
        self.update_service = update_service
        self.coordinator_service = coordinator_service
        self.extractor = extractor or document_service.document_agent.extractor
        # Safe in-memory raw-text chunk cache keyed by (document_id, checksum_sha256)
        self._raw_chunk_cache: Dict[Tuple[str, str], List[Tuple[Optional[int], str]]] = {}

    def _chunk_raw_segments(
        self, doc: DocumentMetadata
    ) -> Tuple[List[Tuple[Optional[int], str]], Optional[str]]:
        """Read bytes via DocumentService/Storage abstraction & extract text chunks cleanly."""
        cache_key = (doc.document_id, doc.checksum_sha256)
        if cache_key in self._raw_chunk_cache:
            return self._raw_chunk_cache[cache_key], None

        if doc.processing_status == DocumentStatus.QUARANTINED:
            return [], f"Document '{doc.original_filename}' ({doc.document_id}) is quarantined and excluded."

        try:
            _, raw_bytes = self.document_service.download_document(doc.document_id)
        except DocumentQuarantinedError:
            return [], f"Document '{doc.original_filename}' ({doc.document_id}) is quarantined."
        except StorageAccessError as exc:
            logger.warning("Storage unavailable while reading document %s: %s", doc.document_id, type(exc).__name__)
            return [], f"Binary storage unavailable for '{doc.original_filename}' ({doc.document_id}); using metadata/extracted fields only."
        except Exception as exc:
            logger.warning("Unexpected document retrieval error for %s: %s", doc.document_id, type(exc).__name__)
            return [], f"Unable to read raw file for '{doc.original_filename}' ({doc.document_id})."

        try:
            raw_content = self.extractor.read_raw_content(raw_bytes, file_format=doc.file_format)
        except DocumentExtractionError as exc:
            logger.info("Text extraction skipped for %s: %s", doc.document_id, type(exc).__name__)
            return [], f"Text parsing unavailable for '{doc.original_filename}' ({doc.document_id})."
        except Exception:
            return [], f"Text parsing failed for '{doc.original_filename}' ({doc.document_id})."

        # Group segments into ~700-char chunks preserving page boundaries
        grouped: List[Tuple[Optional[int], str]] = []
        current_page: Optional[int] = None
        buf: List[str] = []
        buf_len = 0

        for seg in raw_content.segments:
            txt = seg.text.strip()
            if not txt:
                continue
            pg = _extract_page_num(seg.source_reference)
            if (pg is not None and current_page is not None and pg != current_page) or (
                buf_len + len(txt) > 750 and buf
            ):
                grouped.append((current_page, "\n".join(buf)))
                buf = []
                buf_len = 0
            if pg is not None:
                current_page = pg
            buf.append(txt)
            buf_len += len(txt) + 1

        if buf:
            grouped.append((current_page, "\n".join(buf)))

        self._raw_chunk_cache[cache_key] = grouped
        return grouped, None

    def retrieve(
        self,
        *,
        shipment_id: str,
        question: str,
        top_k: int = 8,
    ) -> RetrievedShipmentContext:
        """Gather authorized shipment plan, blockers, updates, tasks, and ranked document chunks."""
        plan = self.data_loader.get_plan(shipment_id)
        if plan is None:
            from app.ecosystem.ecosystem_service import EcosystemNotFoundError, EcosystemService

            eco = EcosystemService(data_loader=self.data_loader)
            try:
                eco_state = eco._load_state()
                eco_shp = eco._find_shipment(eco_state, shipment_id)
            except EcosystemNotFoundError as exc:
                raise RecordNotFoundError(
                    f"Shipment '{shipment_id}' not found. Generate a logistics plan first."
                ) from exc

            eco_docs = eco.list_shipment_documents(
                shipment_id, actor_user_id=eco_shp.exporter_id, actor_role="exporter"
            )
            summary_lines = [
                f"Shipment ID: {eco_shp.shipment_id} | Name: {eco_shp.shipment_name}",
                f"Transport Mode: {_as_str(eco_shp.transport_mode)} | Milestone: {_as_str(eco_shp.current_milestone)}",
                f"Cargo: {eco_shp.cargo_name} ({eco_shp.cargo_type}) | Weight: {eco_shp.gross_weight_kg or 0} kg",
                f"Origin: {eco_shp.origin_port or eco_shp.origin}",
                f"Destination: {eco_shp.destination_port or eco_shp.destination}",
            ]
            if eco_shp.assigned_providers:
                partners = ", ".join(
                    f"{slot.company_name} [{slot.category.value}]"
                    for slot in eco_shp.assigned_providers.values()
                )
                summary_lines.append(f"Assigned Partners: {partners}")

            req_lines = [
                f"Uploaded Ecosystem Documents ({len(eco_docs)}): "
                + (
                    "; ".join(
                        f"{d.file_name} [{d.document_type.value}, status={d.status.value}]"
                        for d in eco_docs
                    )
                    if eco_docs
                    else "None uploaded yet."
                )
            ]
            eco_chunks: List[RetrievedChunk] = []
            eco_fields: Dict[str, List[Tuple[str, str, str]]] = defaultdict(list)
            eco_sources: List[ChatSourceReference] = []
            for d in eco_docs:
                lines = [
                    f"Document: {d.file_name} (ID: {d.document_id})",
                    f"Category: {d.category} | Type: {d.document_type.value} | Status: {d.status.value}",
                ]
                if d.summary:
                    lines.append(f"Summary: {d.summary}")
                for fk, fv in (d.extracted_fields or {}).items():
                    if fv is not None and str(fv).strip():
                        lines.append(f"{fk}: {fv}")
                        eco_fields[fk].append((d.document_id, d.file_name, str(fv)))
                eco_chunks.append(
                    RetrievedChunk(
                        document_id=d.document_id,
                        filename=d.file_name,
                        text="\n".join(lines),
                        source_type="ecosystem_document",
                        score=1.0,
                    )
                )
                eco_sources.append(
                    ChatSourceReference(
                        document_id=d.document_id,
                        filename=d.file_name,
                        document_type=d.document_type.value,
                        snippet=lines[1],
                    )
                )

            return RetrievedShipmentContext(
                shipment_id=shipment_id,
                shipment_summary="\n".join(summary_lines),
                requirements_summary="\n".join(req_lines),
                blockers_summary="No critical ecosystem blockers flagged.",
                updates_and_tasks_summary="",
                documents=[],
                ranked_chunks=eco_chunks,
                all_extracted_fields=dict(eco_fields),
                validation_findings=[],
                missing_doc_types=[],
                retrieval_warnings=[],
                sources=eco_sources,
            )

        # 1. Shipment & Planning Agent Summary
        top_route = plan.route_recommendations[0] if plan.route_recommendations else None
        origin_p = plan.origin_port_recommendations[0] if plan.origin_port_recommendations else None
        dest_p = (
            plan.destination_port_recommendations[0]
            if plan.destination_port_recommendations
            else None
        )
        summary_lines = [
            f"Shipment ID: {plan.shipment_id} | Planning Status: {_as_str(plan.planning_status)}",
            f"Cargo Category: {plan.shipment_analysis.cargo_category} | Cargo Type: {plan.shipment_analysis.cargo_type}",
            f"Recommended Mode: {_as_str(plan.shipment_analysis.recommended_mode)}",
            f"Origin Port: {origin_p.port_name} ({origin_p.port_code})" if origin_p else "Origin Port: Not assigned",
            f"Destination Port: {dest_p.port_name} ({dest_p.port_code})" if dest_p else "Destination Port: Not assigned",
        ]
        if top_route:
            transit_str = (
                f"{top_route.estimated_transit_days_min}-{top_route.estimated_transit_days_max} days"
                if top_route.estimated_transit_days_min is not None
                else "Not verified in demo catalog"
            )
            summary_lines.append(
                f"Primary Route: {top_route.origin_port_code} -> {top_route.destination_port_code} "
                f"({_as_str(top_route.route_type)}, Transit: {transit_str})"
            )
        if plan.summary:
            summary_lines.append(f"Planning Summary: {plan.summary}")
        if plan.warnings:
            summary_lines.append("Planning Warnings: " + "; ".join(plan.warnings))

        # Collaborators
        collabs = self.data_loader.list_collaborations(shipment_id=shipment_id)
        if collabs:
            collab_str = ", ".join(
                f"{c.partner_name} [{c.partner_service_type.value}: {c.status.value}]"
                for c in collabs
            )
            summary_lines.append(f"Assigned Partners: {collab_str}")

        # 2. Document List, Requirements, Extractions, Validations, & Raw Text Chunks
        doc_list = self.document_service.list_shipment_documents(shipment_id).documents
        missing_doc_types: List[str] = []
        req_lines: List[str] = []
        try:
            reqs = self.document_service.get_requirements(shipment_id)
            missing_doc_types = [dt.value for dt in reqs.missing_document_types]
            req_lines.append(
                "Required Document Types: "
                + (", ".join(dt.value for dt in reqs.required_document_types) or "None configured")
            )
            req_lines.append(
                "Missing Required Documents: "
                + (", ".join(missing_doc_types) if missing_doc_types else "None")
            )
        except RecordNotFoundError:
            req_lines.append("Required Document Checklist: Not explicitly configured yet.")

        if doc_list:
            req_lines.append(
                "Uploaded Documents ("
                + str(len(doc_list))
                + "): "
                + "; ".join(
                    f"{d.original_filename} [{d.document_type.value}, status={d.processing_status.value}, validation={d.validation_status.value}]"
                    for d in doc_list
                )
            )
        else:
            req_lines.append("Uploaded Documents: None uploaded yet for this shipment.")

        candidate_chunks: List[RetrievedChunk] = []
        all_extracted_fields: Dict[str, List[Tuple[str, str, str]]] = defaultdict(list)
        validation_findings: List[Tuple[str, str, str]] = []
        retrieval_warnings: List[str] = []

        for doc in doc_list:
            doc_fields: Dict[str, str] = {}
            field_lines: List[str] = [
                f"Document: {doc.original_filename} (ID: {doc.document_id})",
                f"Document Type: {doc.document_type.value} | Status: {doc.processing_status.value} | Validation: {doc.validation_status.value}",
            ]

            try:
                extraction = self.document_service.get_extraction(doc.document_id)
                for fname, fobj in extraction.fields.items():
                    if fobj.value is not None and str(fobj.value).strip():
                        val_str = str(fobj.value).strip()
                        doc_fields[fname] = val_str
                        all_extracted_fields[fname].append((doc.document_id, doc.original_filename, val_str))
                        pg_num = _extract_page_num(fobj.source_reference)
                        pg_note = f" (p.{pg_num})" if pg_num else ""
                        field_lines.append(f"{fname}: {val_str}{pg_note}")
            except RecordNotFoundError:
                field_lines.append("Extracted Fields: Document has not been processed yet.")

            try:
                validation = self.document_service.get_validation(doc.document_id)
                for err in validation.errors:
                    msg = f"[ERROR] {err.message}"
                    field_lines.append(msg)
                    validation_findings.append((doc.document_id, doc.original_filename, msg))
                for warn in validation.warnings:
                    msg = f"[WARNING] {warn.message}"
                    field_lines.append(msg)
                    validation_findings.append((doc.document_id, doc.original_filename, msg))
            except RecordNotFoundError:
                pass

            candidate_chunks.append(
                RetrievedChunk(
                    document_id=doc.document_id,
                    filename=doc.original_filename,
                    text="\n".join(field_lines),
                    page=1,
                    source_type="document",
                    metadata_fields=doc_fields,
                )
            )

            raw_chunks, warn_msg = self._chunk_raw_segments(doc)
            if warn_msg:
                retrieval_warnings.append(warn_msg)
            for pg, txt in raw_chunks:
                candidate_chunks.append(
                    RetrievedChunk(
                        document_id=doc.document_id,
                        filename=doc.original_filename,
                        text=txt,
                        page=pg,
                        source_type="document",
                    )
                )

        # 3. Blockers, Updates, Coordination, Tasks (reusing existing services cleanly)
        blocker_lines: List[str] = []
        try:
            blockers = self.blocker_service.list_shipment_blockers(shipment_id).blockers
            for b in blockers[:12]:
                blocker_lines.append(
                    f"- [{b.severity.value.upper()} / {b.status.value}] {b.title}: {b.description}"
                    + (f" (Action: {b.recommended_action})" if b.recommended_action else "")
                )
        except Exception:
            pass

        update_lines: List[str] = []
        try:
            coord_state = self.coordinator_service.get_live_coordination_state(shipment_id)
            update_lines.append(
                f"Coordination Phase: {_as_str(coord_state.coordination_phase)} | "
                f"Open Blockers: {coord_state.open_blocker_count}"
            )
        except Exception:
            pass

        try:
            updates = self.update_service.list_shipment_updates(shipment_id).updates
            for u in updates[-6:]:
                update_lines.append(f"- [{_as_str(u.update_category)}] {u.title}: {u.message}")
        except Exception:
            pass

        tasks = self.data_loader.list_tasks(shipment_id)
        if tasks:
            update_lines.append(
                "Tasks: "
                + "; ".join(f"{t.title} [{t.status.value}, priority={t.priority.value}]" for t in tasks[:8])
            )

        # 4. Rank chunks against question tokens
        q_tokens = _tokenize(question)
        q_set = set(q_tokens)
        for ch in candidate_chunks:
            ch_tokens = _tokenize(ch.text)
            ch_set = set(ch_tokens)
            overlap = len(q_set & ch_set)
            # Boost structured extracted field summaries & exact filename matches
            boost = 1.5 if ch.metadata_fields else 0.0
            if any(tok in ch.filename.lower() for tok in q_set):
                boost += 2.0
            if q_set & {"problem", "problems", "issue", "issues", "error", "errors", "missing", "wrong"}:
                if "[ERROR]" in ch.text or "[WARNING]" in ch.text:
                    boost += 3.0
            ch.score = overlap + boost + (0.1 if ch.text else 0.0)

        candidate_chunks.sort(key=lambda c: c.score, reverse=True)
        ranked_chunks = candidate_chunks[:top_k]

        # Build deduplicated citations for the retrieved chunks
        seen_cite: Set[Tuple[str, Optional[int]]] = set()
        sources: List[ChatSourceReference] = []
        for ch in ranked_chunks:
            key = (ch.document_id, ch.page)
            if key in seen_cite:
                continue
            seen_cite.add(key)
            sources.append(
                ChatSourceReference(
                    document_id=ch.document_id,
                    filename=ch.filename,
                    page=ch.page,
                    source_type="document",
                    snippet=ch.text[:180].replace("\n", " "),
                )
            )

        return RetrievedShipmentContext(
            shipment_id=shipment_id,
            shipment_summary="\n".join(summary_lines),
            requirements_summary="\n".join(req_lines),
            blockers_summary="\n".join(blocker_lines) if blocker_lines else "No detected blockers.",
            updates_and_tasks_summary="\n".join(update_lines) if update_lines else "No recent updates or tasks.",
            documents=doc_list,
            ranked_chunks=ranked_chunks,
            all_extracted_fields=dict(all_extracted_fields),
            validation_findings=validation_findings,
            missing_doc_types=missing_doc_types,
            retrieval_warnings=retrieval_warnings,
            sources=sources,
        )
