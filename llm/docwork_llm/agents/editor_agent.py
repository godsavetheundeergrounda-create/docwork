"""Sub-agent: propose edits from a natural-language request + show diff."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from docwork_llm.agents.state import EditState
from app.db.models import DocumentVersion
from app.services.diff_utils import text_diff
from docwork_models.llm import get_llm


async def run_editor(session: AsyncSession, state: EditState) -> EditState:
    version = await session.get(DocumentVersion, state["version_id"])
    if version is None:
        raise ValueError("Версия не найдена")
    if version.document_id != state["document_id"]:
        raise ValueError("Версия не принадлежит документу")

    plain = version.plain_text or ""
    # Cap prompt size — keep only first ~12k chars in LLM context
    plain_for_llm = plain if len(plain) <= 12000 else plain[:12000] + "\n…[обрезано]"

    llm = get_llm()
    system = (
        "Ты субагент редактирования документов. Внеси правку по запросу, "
        "сохраняя структуру. Верни JSON {\"proposed_text\": str, \"summary\": str}."
    )
    user = (
        f"Запрос на правку: {state['request_text']}\n\n"
        f"===TEXT===\n{plain_for_llm}\n===END==="
    )
    data = await llm.complete_json(system=system, user=user)
    proposed = str(data.get("proposed_text") or plain).strip()
    if len(plain) > 12000 and proposed.endswith("…[обрезано]"):
        # If model echoed truncation, fall back to append-style edit on full text
        proposed = plain + f"\n\n[Изменено по запросу] {state['request_text']}"

    diff = text_diff(plain, proposed)
    return {
        **state,
        "proposed_text": proposed,
        "diff": [{"op": h.op, "text": h.text} for h in diff],
        "summary": str(data.get("summary") or "Черновик правки"),
    }


async def load_version_text(session: AsyncSession, version_id: str) -> str:
    version = await session.get(DocumentVersion, version_id)
    if not version:
        raise ValueError("Версия не найдена")
    return version.plain_text or ""
