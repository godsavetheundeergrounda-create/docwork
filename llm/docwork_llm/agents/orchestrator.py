"""Thin orchestrator: routes tasks to focused sub-agents.

Design rule — the orchestrator never holds full document text longer than needed.
Pipeline graph: parse → index → attributes → done
Side graphs: qa | edit | diff (invoked on demand)
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from langgraph.graph import END, StateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from docwork_llm.agents.attributes_agent import run_attributes
from docwork_llm.agents.diff_agent import run_diff
from docwork_llm.agents.editor_agent import run_editor
from docwork_llm.agents.indexer_agent import run_indexer
from docwork_llm.agents.parser_agent import run_parser
from docwork_llm.agents.qa_agent import run_qa
from docwork_llm.agents.state import DiffState, EditState, PipelineState, QAState
from app.db.models import DocumentVersion, ProcessingStatus


class AgentOrchestrator:
    def __init__(self) -> None:
        self._pipeline = self._build_pipeline_graph()

    def _build_pipeline_graph(self):
        """Sync parse node; async nodes are invoked manually with session."""
        g = StateGraph(PipelineState)
        g.add_node("parse", run_parser)
        g.set_entry_point("parse")
        g.add_edge("parse", END)
        return g.compile()

    async def process_version(self, session: AsyncSession, version: DocumentVersion) -> None:
        """Full ingest pipeline for one version (async-friendly)."""
        version.status = ProcessingStatus.processing
        version.status_message = "Извлечение текста и структуры…"
        await session.commit()

        state: PipelineState = {
            "document_id": version.document_id,
            "version_id": version.id,
            "file_path": version.file_path,
            "format": version.file_path.rsplit(".", 1)[-1].lower(),
            "stage": "parse",
        }

        try:
            # 1) Parse (CPU) — isolated sub-agent
            state = run_parser(state)
            version.plain_text = state.get("plain_text")
            version.structure_json = state.get("structure_json")
            version.status_message = "Индексация фрагментов…"
            await session.commit()

            # 2) Index — isolated sub-agent
            state = await run_indexer(session, state)
            version.structure_json = state.get("structure_json")
            version.status_message = "Извлечение атрибутов…"
            await session.commit()

            # 3) Attributes — isolated sub-agent (LLM sees only snippets)
            state = await run_attributes(session, state)

            from docwork_models.llm import get_llm

            llm = get_llm()
            version.status = ProcessingStatus.ready
            if llm.fallback_to_mock:
                version.status_message = "Готово (LLM: Live -> Mock)"
            else:
                version.status_message = "Готово"
            await session.commit()
        except Exception as exc:  # noqa: BLE001 — surface to UI
            version.status = ProcessingStatus.failed
            version.status_message = str(exc)[:1000]
            await session.commit()
            raise

    async def ask(self, session: AsyncSession, *, document_id: str, version_id: str, question: str) -> dict[str, Any]:
        state: QAState = {
            "document_id": document_id,
            "version_id": version_id,
            "question": question,
        }
        result = await run_qa(state)
        return {
            "answer": result.get("answer", ""),
            "citations": result.get("citations", []),
            "insufficient": bool(result.get("insufficient")),
        }

    async def propose_edit(
        self,
        session: AsyncSession,
        *,
        document_id: str,
        version_id: str,
        request_text: str,
    ) -> dict[str, Any]:
        state: EditState = {
            "document_id": document_id,
            "version_id": version_id,
            "request_text": request_text,
        }
        result = await run_editor(session, state)
        return {
            "proposed_text": result["proposed_text"],
            "diff": result["diff"],
            "summary": result.get("summary", ""),
        }

    async def compare(
        self,
        session: AsyncSession,
        *,
        document_id: str,
        version_a_id: str,
        version_b_id: str,
    ) -> dict[str, Any]:
        state: DiffState = {
            "document_id": document_id,
            "version_a_id": version_a_id,
            "version_b_id": version_b_id,
        }
        result = await run_diff(session, state)
        return {
            "text_diff": result.get("text_diff", []),
            "attribute_diffs": result.get("attribute_diffs", []),
        }


@lru_cache
def get_orchestrator() -> AgentOrchestrator:
    return AgentOrchestrator()
