"""Sub-agent: persist chunks + Qdrant upsert. Scoped to one version."""

from __future__ import annotations

import json
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from docwork_llm.agents.state import PipelineState
from app.db.models import Chunk
from app.services.vectorstore import get_vectorstore


async def run_indexer(session: AsyncSession, state: PipelineState) -> PipelineState:
    structure = json.loads(state["structure_json"])
    raw_chunks = structure.get("chunks", [])
    version_id = state["version_id"]
    document_id = state["document_id"]

    # Clear previous chunks for this version (reprocess-safe)
    existing = (await session.execute(select(Chunk).where(Chunk.version_id == version_id))).scalars().all()
    for ch in existing:
        await session.delete(ch)
    await session.flush()

    vs = get_vectorstore()
    try:
        vs.delete_version(version_id)
    except Exception:
        pass

    db_chunks: list[Chunk] = []
    payload: list[dict] = []
    for i, raw in enumerate(raw_chunks):
        cid = str(uuid.uuid4())
        db_chunks.append(
            Chunk(
                id=cid,
                version_id=version_id,
                ordinal=i,
                text=raw["text"],
                locator=raw["locator"],
                page_or_section=raw.get("page_or_section"),
            )
        )
        payload.append({"id": cid, "text": raw["text"], "locator": raw["locator"]})

    session.add_all(db_chunks)
    await session.flush()

    point_ids = vs.upsert_chunks(document_id=document_id, version_id=version_id, chunks=payload)
    for ch, pid in zip(db_chunks, point_ids):
        ch.qdrant_point_id = pid

    await session.flush()
    return {
        **state,
        "chunk_ids": [c.id for c in db_chunks],
        "stage": "attributes",
        # Drop bulky structure from state after indexing — keep plain_text for attributes
        "structure_json": json.dumps({"meta": structure.get("meta", {}), "chunk_count": len(db_chunks)}),
    }
