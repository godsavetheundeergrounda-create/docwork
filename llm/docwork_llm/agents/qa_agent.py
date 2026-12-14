"""Sub-agent: RAG Q&A over a single document version with citations."""

from __future__ import annotations

import json

from docwork_llm.agents.state import QAState
from app.core.config import get_settings
from docwork_models.llm import get_llm
from app.services.vectorstore import get_vectorstore


async def run_qa(state: QAState) -> QAState:
    settings = get_settings()
    vs = get_vectorstore()
    llm = get_llm()

    hits = vs.search(
        query=state["question"],
        document_id=state["document_id"],
        version_id=state["version_id"],
        top_k=settings.retrieval_top_k,
    )

    # Compact hit summaries only — never full document
    hit_summaries = [
        {
            "chunk_id": h.chunk_id,
            "locator": h.locator,
            "snippet": h.text[:450],
            "score": round(h.score, 4),
        }
        for h in hits
    ]

    if not hit_summaries:
        return {
            **state,
            "hit_summaries": [],
            "answer": "В выбранной версии документа недостаточно информации для ответа.",
            "citations": [],
            "insufficient": True,
        }

    context = "\n".join(f"[{h['locator']}] {h['snippet']}" for h in hit_summaries)
    system = (
        "Ты субагент Q&A по одному документу. Отвечай только по фрагментам. "
        "Если данных мало — честно скажи. Верни JSON: "
        '{"answer": str, "insufficient": bool, "used_locators": [str]}.'
    )
    user = f"Фрагменты:\n{context}\n\nВопрос: {state['question']}"
    data = await llm.complete_json(system=system, user=user)

    used = set(data.get("used_locators") or [])
    citations = []
    for h in hit_summaries:
        if not used or h["locator"] in used:
            citations.append(
                {
                    "chunk_id": h["chunk_id"],
                    "locator": h["locator"],
                    "snippet": h["snippet"],
                    "score": h["score"],
                }
            )
    if not citations:
        citations = [
            {
                "chunk_id": hit_summaries[0]["chunk_id"],
                "locator": hit_summaries[0]["locator"],
                "snippet": hit_summaries[0]["snippet"],
                "score": hit_summaries[0]["score"],
            }
        ]

    insufficient = bool(data.get("insufficient"))
    answer = str(data.get("answer") or "").strip()
    if not answer:
        insufficient = True
        answer = "Не удалось сформировать ответ по найденным фрагментам."

    return {
        **state,
        "hit_summaries": hit_summaries,
        "answer": answer,
        "citations": citations,
        "insufficient": insufficient,
    }


# Optional LangGraph node wrapper
def qa_node(state: QAState) -> QAState:
    import asyncio

    return asyncio.get_event_loop().run_until_complete(run_qa(state))
