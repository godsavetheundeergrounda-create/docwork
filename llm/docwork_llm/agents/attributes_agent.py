"""Sub-agent: extract process / purpose / parties / dates with source fragments.

Context budget: only top retrieved snippets + a short head of the document,
never the full file in the LLM prompt when it is huge.
"""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from docwork_llm.agents.state import PipelineState
from app.db.models import AttributeStatus, Chunk, ExtractedAttribute
from docwork_models.llm import get_llm
from app.services.vectorstore import get_vectorstore

ATTRIBUTE_QUERIES = {
    "process": "процесс процедура регламент workflow",
    "purpose": "цель назначение документа purpose",
    "parties": "ответственный исполнитель утвердил директор стороны",
    "dates": "дата срок дедлайн утверждено подписано",
}

LABELS = {
    "process": "Процесс",
    "purpose": "Назначение документа",
    "parties": "Ответственные",
    "dates": "Даты",
}


async def run_attributes(session: AsyncSession, state: PipelineState) -> PipelineState:
    document_id = state["document_id"]
    version_id = state["version_id"]
    vs = get_vectorstore()
    llm = get_llm()

    # Gather compact evidence per attribute key (top-3 each, deduped)
    evidence: list[str] = []
    locator_map: dict[str, str] = {}
    seen: set[str] = set()
    for key, q in ATTRIBUTE_QUERIES.items():
        hits = vs.search(query=q, document_id=document_id, version_id=version_id, top_k=3)
        for h in hits:
            if h.chunk_id in seen:
                continue
            seen.add(h.chunk_id)
            snippet = h.text[:500]
            evidence.append(f"[{h.locator}] {snippet}")
            locator_map[h.locator] = h.chunk_id

    # Fallback: first chunks from DB if vector search empty
    if not evidence:
        rows = (
            await session.execute(
                select(Chunk).where(Chunk.version_id == version_id).order_by(Chunk.ordinal).limit(8)
            )
        ).scalars().all()
        for r in rows:
            evidence.append(f"[{r.locator}] {r.text[:500]}")
            locator_map[r.locator] = r.id

    head = (state.get("plain_text") or "")[:1500]
    user_prompt = (
        "Извлеки атрибуты документа. Для каждого значения укажи исходный фрагмент.\n"
        "Ключи: process, purpose, parties, dates.\n"
        "Статусы: found | missing | ambiguous.\n"
        "Для dates добавь normalized_date в ISO (YYYY-MM-DD) если возможно.\n\n"
        f"Начало документа:\n{head}\n\n"
        f"Фрагменты:\n" + "\n".join(evidence[:12])
    )
    system = (
        "Ты субагент извлечения атрибутов. Работай только по переданным фрагментам. "
        "Не выдумывай факты. Верни JSON {\"attributes\":[...]}."
    )
    data = await llm.complete_json(system=system, user=user_prompt)

    # Clear old attributes
    old = (
        await session.execute(select(ExtractedAttribute).where(ExtractedAttribute.version_id == version_id))
    ).scalars().all()
    for a in old:
        await session.delete(a)
    await session.flush()

    attrs_raw = data.get("attributes") or []
    # Ensure all four keys exist
    by_key = {a.get("key"): a for a in attrs_raw if isinstance(a, dict)}
    for key, label in LABELS.items():
        raw = by_key.get(key) or {
            "key": key,
            "label": label,
            "value": None,
            "status": "missing",
            "source_fragment": None,
            "source_locator": None,
            "normalized_date": None,
        }
        status_str = str(raw.get("status") or "missing")
        try:
            status = AttributeStatus(status_str)
        except ValueError:
            status = AttributeStatus.missing

        locator = raw.get("source_locator")
        fragment = raw.get("source_fragment")
        # Attach locator from evidence if missing
        if fragment and not locator:
            for loc, _cid in locator_map.items():
                if fragment[:80] in evidence_text_for(loc, evidence):
                    locator = loc
                    break

        session.add(
            ExtractedAttribute(
                version_id=version_id,
                key=key,
                label=raw.get("label") or label,
                value=raw.get("value"),
                status=status,
                source_fragment=fragment,
                source_locator=locator,
                normalized_date=raw.get("normalized_date"),
            )
        )

    await session.flush()
    return {**state, "stage": "done", "plain_text": state.get("plain_text", "")}


def evidence_text_for(locator: str, evidence: list[str]) -> str:
    for line in evidence:
        if line.startswith(f"[{locator}]"):
            return line
    return ""
