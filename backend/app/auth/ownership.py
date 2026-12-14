from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.identity import Viewer
from app.db.models import Document, DocumentVersion


async def get_owned_document(session: AsyncSession, document_id: str, viewer: Viewer) -> Document:
    result = await session.execute(
        select(Document)
        .where(Document.id == document_id, Document.owner_sub == viewer.sub)
        .options(selectinload(Document.versions).selectinload(DocumentVersion.attributes))
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(404, "Документ не найден")
    return doc


async def get_owned_version(
    session: AsyncSession,
    document_id: str,
    version_id: str,
    viewer: Viewer,
) -> DocumentVersion:
    result = await session.execute(
        select(DocumentVersion)
        .join(Document, Document.id == DocumentVersion.document_id)
        .where(
            DocumentVersion.id == version_id,
            DocumentVersion.document_id == document_id,
            Document.owner_sub == viewer.sub,
        )
        .options(selectinload(DocumentVersion.attributes))
    )
    version = result.scalar_one_or_none()
    if not version:
        raise HTTPException(404, "Версия не найдена")
    return version
