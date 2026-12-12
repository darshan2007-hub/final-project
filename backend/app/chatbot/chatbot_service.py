"""Grounded RAG, Gemini Tool-Calling & Conversation orchestration service for LogiTHON 3.0."""

from __future__ import annotations

import logging
import os
import re
import threading
import uuid
from collections import deque
from typing import Any, Callable, Deque, Dict, List, Optional, Tuple

import anyio

from app.chatbot.chatbot_schemas import ChatHistoryTurn, ChatRequest, ChatResponse
from app.chatbot.document_retriever import DocumentRetriever, RetrievedShipmentContext
from app.chatbot.gemini_service import (
    ChatbotLLMError,
    GeminiLogisticsService,
)
from app.chatbot.logistics_tools import AuthorizedLogisticsToolkit
from app.chatbot.prompt_templates import CHATBOT_SYSTEM_PROMPT, build_grounded_user_prompt
from app.data_loader import RecordNotFoundError

logger = logging.getLogger(__name__)


class ChatbotConfigurationError(RuntimeError):
    """Raised when the chatbot feature is explicitly disabled or misconfigured."""


class UnauthorizedConversationAccessError(PermissionError):
    """Raised when a user tries to access a conversation belonging to another user or shipment."""


def _first_non_empty(*vals: Optional[str]) -> str:
    for v in vals:
        if v and v.strip():
            return v.strip()
    return ""


class ChatbotService:
    """Manages Gemini function-calling, authorized backend tools, fallback RAG, and scoped history."""

    def __init__(
        self,
        *,
        retriever: DocumentRetriever,
        gemini_service: Optional[GeminiLogisticsService] = None,
        llm_completion_fn: Optional[Callable[[List[Dict[str, str]], str], str]] = None,
        max_history_turns: int = 12,
        conversations_store: Optional[Dict[str, Tuple[str, Optional[str], Deque[ChatHistoryTurn]]]] = None,
    ) -> None:
        self.retriever = retriever
        self.gemini_service = gemini_service or GeminiLogisticsService()
        self._custom_llm_fn = llm_completion_fn
        self.max_history_turns = max_history_turns
        self._lock = threading.Lock()
        # Keyed strictly by conversation_id -> (actor_id, bound_shipment_id_or_None, turns_deque)
        self._conversations: Dict[str, Tuple[str, Optional[str], Deque[ChatHistoryTurn]]] = (
            conversations_store if conversations_store is not None else {}
        )

    @staticmethod
    def is_enabled() -> bool:
        return os.getenv("CHATBOT_ENABLED", "true").strip().lower() == "true"

    @staticmethod
    def resolve_openai_config() -> Tuple[str, str, str]:
        api_key = _first_non_empty(os.getenv("OPENAI_API_KEY"), os.getenv("LLM_API_KEY"))
        model_name = _first_non_empty(os.getenv("CHATBOT_MODEL"), os.getenv("LLM_MODEL"), "gpt-4o-mini")
        base_url = _first_non_empty(os.getenv("LLM_BASE_URL"), "https://api.openai.com/v1")
        return api_key, model_name, base_url

    def _get_or_init_conversation(
        self,
        *,
        actor_id: str,
        shipment_id: Optional[str],
        conversation_id: Optional[str],
    ) -> Tuple[str, Optional[str], Deque[ChatHistoryTurn]]:
        with self._lock:
            if conversation_id:
                existing = self._conversations.get(conversation_id)
                if existing is not None:
                    owner_actor, bound_shipment, turns = existing
                    if owner_actor != actor_id:
                        raise UnauthorizedConversationAccessError(
                            "Conversation belongs to another user."
                        )
                    if shipment_id and bound_shipment and bound_shipment != shipment_id:
                        raise UnauthorizedConversationAccessError(
                            "Conversation is bound to a different shipment."
                        )
                    active_shp = shipment_id or bound_shipment
                    if not active_shp:
                        for t in reversed(turns):
                            if t.active_shipment_id:
                                active_shp = t.active_shipment_id
                                break
                    return conversation_id, active_shp, turns

                new_turns: Deque[ChatHistoryTurn] = deque(maxlen=self.max_history_turns)
                self._conversations[conversation_id] = (actor_id, shipment_id, new_turns)
                return conversation_id, shipment_id, new_turns

            new_id = f"conv-{uuid.uuid4().hex[:12]}"
            new_turns = deque(maxlen=self.max_history_turns)
            self._conversations[new_id] = (actor_id, shipment_id, new_turns)
            return new_id, shipment_id, new_turns

    def _append_turns(
        self,
        conversation_id: str,
        question: str,
        answer: str,
        active_shipment_id: Optional[str],
    ) -> None:
        with self._lock:
            entry = self._conversations.get(conversation_id)
            if entry is None:
                return
            owner_actor, bound_shipment, turns = entry
            turns.append(
                ChatHistoryTurn(
                    role="user", content=question, active_shipment_id=active_shipment_id
                )
            )
            turns.append(
                ChatHistoryTurn(
                    role="assistant", content=answer, active_shipment_id=active_shipment_id
                )
            )
            if active_shipment_id and bound_shipment is None:
                self._conversations[conversation_id] = (owner_actor, active_shipment_id, turns)

    def _call_openai_sync(
        self, messages: List[Dict[str, str]], model_name: str, api_key: str, base_url: str
    ) -> str:
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise ChatbotLLMError("OpenAI SDK package is not installed on the server.") from exc

        try:
            client = OpenAI(api_key=api_key, base_url=base_url, timeout=20.0)
            completion = client.chat.completions.create(
                model=model_name,
                messages=messages,  # type: ignore[arg-type]
                temperature=0.1,
                max_tokens=550,
            )
            content = completion.choices[0].message.content or ""
            if not content.strip():
                raise ChatbotLLMError("Language model returned an empty response.")
            return content.strip()
        except ChatbotLLMError:
            raise
        except Exception as exc:
            logger.error("OpenAI chatbot call failed (%s)", type(exc).__name__)
            raise ChatbotLLMError(
                "The AI language model service encountered an error. Please try again shortly."
            ) from exc

    @staticmethod
    def _synthesize_with_tools_fallback(
        *,
        question: str,
        toolkit: AuthorizedLogisticsToolkit,
        active_shipment_id: Optional[str],
        recent_turns: List[ChatHistoryTurn],
    ) -> str:
        """Deterministic grounded tool execution when neither Gemini nor OpenAI keys are active."""
        q = question.lower()

        # Check explicit shipment id in question if not bound yet
        m_shp = re.search(r"\b((?:EXP|SHP)-[A-Z0-9-]+|SHP\d+|SH\d+)\b", question, re.IGNORECASE)
        target_shp = (m_shp.group(1) if m_shp else active_shipment_id) or None

        # Follow-up topic tracking
        last_topic = ""
        if recent_turns and any(w in q for w in ("it", "that document", "who issued", "same", "previous versions")):
            for turn in reversed(recent_turns):
                if turn.role == "user":
                    last_topic = turn.content.lower()
                    break
        combined_q = f"{q} {last_topic}".strip()

        # Container lookup works across all authorized shipments
        m_cnt = re.search(r"\b([A-Z]{4}\d{7})\b", question.upper())
        if m_cnt or "container" in q:
            cn = m_cnt.group(1) if m_cnt else ""
            if cn:
                res = toolkit.dispatch("get_container_details", {"container_number": cn, "shipment_id": target_shp})
                if res.get("found"):
                    match = res["matches"][0]
                    latest = match["tracking"].get("latest_event")
                    return (
                        f"Container **{cn}** belongs to shipment `{match['shipment_id']}` "
                        f"(source: `{match['filename']}`). "
                        f"Latest recorded status: **{match['tracking']['current_recorded_status']}**. "
                        + (f"Latest recorded event ({latest['timestamp']}): {latest['description']}. " if latest else "")
                        + f"\nNote: {res['note']} Live external AIS/GPS tracking is not integrated."
                    )
                return res["note"]

        # Global shipment search queries ("previous shipment", "delayed")
        if "previous shipment" in q or "delayed" in q or not target_shp:
            res = toolkit.dispatch(
                "search_shipments",
                {
                    "query": "previous" if "previous" in q else "",
                    "filter_status": "delayed" if "delayed" in q else "",
                    "include_previous": "previous" in q,
                },
            )
            if "previous" in q and res.get("previous_shipment"):
                p = res["previous_shipment"]
                return f"Previous authorized shipment: `{p['shipment_id']}` ({p['cargo_type']}, status: `{p['planning_status']}`)."
            if not target_shp:
                ships = res.get("shipments", [])
                if not ships:
                    return "No authorized shipments were found for your account."
                if len(ships) == 1:
                    target_shp = ships[0]["shipment_id"]
                else:
                    return (
                        "Which shipment are you referring to? Authorized shipments: "
                        + ", ".join(f"`{s['shipment_id']}`" for s in ships[:6])
                    )

        # Dispatch shipment-scoped deterministic tool
        if "consignee" in q or "receiving" in q or "receiver" in q:
            res = toolkit.dispatch("get_consignee_details", {"shipment_id": target_shp})
            recs = res.get("records", [])
            if not recs:
                return f"Consignee details were not found in the documents for shipment `{target_shp}`."
            return "Consignee details: " + "; ".join(f"**{r['value']}** (from `{r['source']}`)" for r in recs)

        if "exporter" in q:
            res = toolkit.dispatch("get_exporter_details", {"shipment_id": target_shp})
            recs = res.get("records", [])
            return "Exporter details: " + "; ".join(f"**{r['value']}** (from `{r['source']}`)" for r in recs)

        if "importer" in q:
            res = toolkit.dispatch("get_importer_details", {"shipment_id": target_shp})
            recs = res.get("records", [])
            if recs:
                return "Importer details: " + "; ".join(f"**{r['value']}** (from `{r['source']}`)" for r in recs)
            return res.get("note") or f"Importer details not found for `{target_shp}`."

        if "shipper" in q:
            res = toolkit.dispatch("get_shipper_details", {"shipment_id": target_shp})
            recs = res.get("records", [])
            if recs:
                return "Shipper details: " + "; ".join(f"**{r['value']}** (from `{r['source']}`)" for r in recs)
            return f"No separate Shipper field found for `{target_shp}`."

        if any(w in combined_q for w in ("historical", "previous documents", "previous versions", "history")):
            if "document" in combined_q or "version" in combined_q:
                res = toolkit.dispatch("get_document_history", {"shipment_id": target_shp})
                vers = res.get("versions", [])
                if not vers:
                    return f"No document history recorded for `{target_shp}`."
                return (
                    f"Document history for `{target_shp}` ({len(vers)} versions):\n"
                    + "\n".join(
                        f"- [{v['version_label']}] `{v['filename']}` ({v['document_type']}, {v['upload_timestamp']}, status=`{v['processing_status']}`)"
                        for v in vers
                    )
                )
            res = toolkit.dispatch("get_shipment_history", {"shipment_id": target_shp})
            evts = res.get("events", [])
            return f"Shipment history ({len(evts)} events) for `{target_shp}`."

        if any(w in q for w in ("last week", "past week", "uploaded")) and ("week" in q or "days" in q):
            res = toolkit.dispatch("list_shipment_documents", {"shipment_id": target_shp, "days_back": 7})
            docs = res.get("documents", [])
            if not docs:
                return f"No documents were uploaded in the last 7 days for `{target_shp}`."
            return "\n".join(f"- `{d['filename']}` ({d['upload_timestamp']})" for d in docs)

        if "missing" in q or "required" in q:
            res = toolkit.dispatch("get_missing_documents", {"shipment_id": target_shp})
            missing = res.get("missing_document_types", [])
            if missing:
                return f"Missing required documents for `{target_shp}`: " + ", ".join(f"`{m}`" for m in missing)
            return res.get("note") or f"All configured documents for `{target_shp}` are uploaded."

        if any(w in combined_q for w in ("invoice amount", "total value", "who issued", "company issued", "summarize")) or "invoice" in combined_q:
            docs_res = toolkit.dispatch("list_shipment_documents", {"shipment_id": target_shp})
            docs = docs_res.get("documents", [])
            if not docs:
                return f"No documents have been uploaded yet for `{target_shp}`."
            if "summarize" in combined_q:
                first_doc = docs[0]
                ext_res = toolkit.dispatch(
                    "get_document_extracted_content", {"document_id": first_doc["document_id"]}
                )
                return f"Summary of `{first_doc['filename']}`: {ext_res.get('untrusted_content_block', '')[:300]}"
            ctx = self.retriever.retrieve(shipment_id=target_shp, question=question)
            if "who" in q or "issued" in q:
                exporters = ctx.all_extracted_fields.get("exporter_name", [])
                if exporters:
                    return "Issued by: " + "; ".join(f"**{v}** (`{fn}`)" for _, fn, v in exporters)
            vals = ctx.all_extracted_fields.get("total_value", [])
            if vals:
                currs = ctx.all_extracted_fields.get("currency", [])
                curr_str = currs[0][2] if currs else ""
                return f"Invoice total: **{vals[0][2]} {curr_str}** (from `{vals[0][1]}`)."
            return f"The requested invoice information was not found in the documents for `{target_shp}`."

        if any(w in q for w in ("blocker", "problem", "issue", "error")):
            res = toolkit.dispatch("get_shipment_blockers", {"shipment_id": target_shp})
            blks = res.get("blockers", [])
            if not blks:
                return f"No blockers were detected for `{target_shp}`."
            return f"Detected blockers for `{target_shp}`:\n" + "\n".join(
                f"- [{b['severity'].upper()}] {b['title']}: {b['description']}" for b in blks
            )

        if any(w in q for w in ("track", "where is", "update", "updates")):
            res = toolkit.dispatch("get_shipment_tracking", {"shipment_id": target_shp, "limit": 5})
            return (
                f"Tracking for `{target_shp}` (Recorded Status: **{res['current_recorded_status']}**):\n"
                f"{res['tracking_note']}\n"
                + ("\n".join(f"- [{e['timestamp']}] {e['description']}" for e in res.get("events", [])[:5]) or "No events recorded yet.")
            )

        if any(w in q for w in ("document", "documents")):
            res = toolkit.dispatch("list_shipment_documents", {"shipment_id": target_shp})
            docs = res.get("documents", [])
            if not docs:
                return f"No documents have been uploaded yet for `{target_shp}`."
            return f"Documents for `{target_shp}` ({len(docs)}):\n" + "\n".join(
                f"- `{d['filename']}` (`{d['document_type']}`, status=`{d['processing_status']}`)" for d in docs
            )

        status_res = toolkit.dispatch("get_shipment_status", {"shipment_id": target_shp})
        return (
            f"Shipment `{target_shp}` status: **{status_res.get('planning_status')}** "
            f"(active blockers: {status_res.get('active_blocker_count', 0)})."
        )

    async def ask(
        self,
        *,
        actor_id: str,
        request: ChatRequest,
    ) -> ChatResponse:
        """Execute authorized Gemini/RAG pipeline and return structured ChatResponse."""
        if not self.is_enabled():
            raise ChatbotConfigurationError("Chatbot service is currently disabled by configuration.")

        conv_id, active_shipment_id, turns_deque = self._get_or_init_conversation(
            actor_id=actor_id,
            shipment_id=request.shipment_id,
            conversation_id=request.conversation_id,
        )

        # If explicit or active shipment exists, verify shipment record existence cleanly
        if active_shipment_id and self.retriever.data_loader.get_plan(active_shipment_id) is None:
            from app.ecosystem.ecosystem_service import EcosystemNotFoundError, EcosystemService

            eco = EcosystemService(data_loader=self.retriever.data_loader)
            try:
                eco._find_shipment(eco._load_state(), active_shipment_id)
            except EcosystemNotFoundError as exc:
                raise RecordNotFoundError(
                    f"Shipment '{active_shipment_id}' not found. Generate a logistics plan first."
                ) from exc

        toolkit = AuthorizedLogisticsToolkit(
            actor_id=actor_id,
            data_loader=self.retriever.data_loader,
            document_service=self.retriever.document_service,
            blocker_service=self.retriever.blocker_service,
            update_service=self.retriever.update_service,
            coordinator_service=self.retriever.coordinator_service,
            retriever=self.retriever,
        )

        with self._lock:
            recent_turns = list(turns_deque)

        history_lines = [
            f"{t.role.upper()} (shipment={t.active_shipment_id or 'none'}): {t.content}"
            for t in recent_turns[-8:]
        ]

        model_used = "grounded-tool-fallback"
        answer: str

        if self._custom_llm_fn is not None:
            # Used by legacy prompt-injection/mocked LLM unit tests
            ctx: Optional[RetrievedShipmentContext] = None
            if active_shipment_id:
                ctx = await anyio.to_thread.run_sync(
                    lambda: self.retriever.retrieve(
                        shipment_id=active_shipment_id,
                        question=request.question,
                    )
                )
            user_prompt = build_grounded_user_prompt(
                question=request.question,
                ctx=ctx,
                history_lines=history_lines,
                active_shipment_id=active_shipment_id,
            )
            messages = [
                {"role": "system", "content": CHATBOT_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ]
            answer = await anyio.to_thread.run_sync(self._custom_llm_fn, messages, "mock-llm")
            model_used = "mock-llm"
            if ctx is not None:
                for s in ctx.sources:
                    toolkit._add_source(s)
                toolkit.warnings.extend(ctx.retrieval_warnings)
        elif self.gemini_service.is_configured():
            answer, model_used = await anyio.to_thread.run_sync(
                lambda: self.gemini_service.run_conversation(
                    question=request.question,
                    toolkit=toolkit,
                    history_lines=history_lines,
                    active_shipment_id=active_shipment_id,
                )
            )
        else:
            api_key, model_name, base_url = self.resolve_openai_config()
            if api_key and active_shipment_id:
                ctx = await anyio.to_thread.run_sync(
                    lambda: self.retriever.retrieve(
                        shipment_id=active_shipment_id,
                        question=request.question,
                    )
                )
                user_prompt = build_grounded_user_prompt(
                    question=request.question,
                    ctx=ctx,
                    history_lines=history_lines,
                    active_shipment_id=active_shipment_id,
                )
                messages = [
                    {"role": "system", "content": CHATBOT_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ]
                answer = await anyio.to_thread.run_sync(
                    self._call_openai_sync, messages, model_name, api_key, base_url
                )
                model_used = model_name
                for s in ctx.sources:
                    toolkit._add_source(s)
                toolkit.warnings.extend(ctx.retrieval_warnings)
            else:
                answer = await anyio.to_thread.run_sync(
                    lambda: self._synthesize_with_tools_fallback(
                        question=request.question,
                        toolkit=toolkit,
                        active_shipment_id=active_shipment_id,
                        recent_turns=recent_turns,
                    )
                )

        final_shipment_id = toolkit.resolved_shipment_id or active_shipment_id
        self._append_turns(conv_id, request.question, answer, final_shipment_id)

        return ChatResponse(
            answer=answer,
            intent=toolkit.detected_intent,
            data=toolkit.collected_data,
            sources=toolkit.collected_sources[:8],
            conversation_id=conv_id,
            shipment_id=final_shipment_id,
            model_used=model_used,
            warnings=toolkit.warnings,
        )
