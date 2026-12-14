"""Sub-agent: compare two versions — text diff + attribute delta (normalized dates)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from docwork_llm.agents.state import DiffState
from app.db.models import DocumentVersion, ExtractedAttribute
from app.services.diff_utils import text_diff


async def run_diff(session: AsyncSession, state: DiffState) -> DiffState:
    va = (
        await session.execute(
            select(DocumentVersion)
            .where(DocumentVersion.id == state["version_a_id"])
            .options(selectinload(DocumentVersion.attributes))
        )
    ).scalar_one_or_none()
    vb = (
        await session.execute(
            select(DocumentVersion)
            .where(DocumentVersion.id == state["version_b_id"])
            .options(selectinload(DocumentVersion.attributes))
        )
    ).scalar_one_or_none()

    if not va or not vb:
        raise ValueError("Одна из версий не найдена")
    if va.document_id != vb.document_id:
        raise ValueError("Сравнивать можно только версии одного документа")
    if state.get("document_id") and va.document_id != state["document_id"]:
        raise ValueError("Документ не совпадает")

    text_hunks = text_diff(va.plain_text or "", vb.plain_text or "")

    attrs_a = {a.key: a for a in va.attributes}
    attrs_b = {a.key: a for a in vb.attributes}
    keys = sorted(set(attrs_a) | set(attrs_b))
    attribute_diffs = []
    for key in keys:
        a = attrs_a.get(key)
        b = attrs_b.get(key)
        old_val = a.value if a else None
        new_val = b.value if b else None
        old_date = a.normalized_date if a else None
        new_date = b.normalized_date if b else None
        # Dates compared in normalized form when present
        if key == "dates" and (old_date or new_date):
            changed = old_date != new_date or old_val != new_val
        else:
            changed = old_val != new_val or (a.status.value if a else None) != (b.status.value if b else None)

        attribute_diffs.append(
            {
                "key": key,
                "label": (b.label if b else None) or (a.label if a else key),
                "old_value": old_val,
                "new_value": new_val,
                "old_status": a.status.value if a else None,
                "new_status": b.status.value if b else None,
                "old_source_locator": a.source_locator if a else None,
                "new_source_locator": b.source_locator if b else None,
                "old_normalized_date": old_date,
                "new_normalized_date": new_date,
                "changed": changed,
            }
        )

    return {
        **state,
        "document_id": va.document_id,
        "text_diff": [{"op": h.op, "text": h.text} for h in text_hunks],
        "attribute_diffs": attribute_diffs,
    }
