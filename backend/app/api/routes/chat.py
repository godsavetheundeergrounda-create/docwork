from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from docwork_llm.agents.orchestrator import get_orchestrator
from app.auth.deps import require_viewer
from app.auth.identity import Viewer
from app.auth.ownership import get_owned_document, get_owned_version
from app.auth.rate_limit import check_rate_limit
from app.db.models import ChatMessage, ProcessingStatus
from app.db.session import get_session
from docwork_contracts.common import ChatAnswer, ChatAskRequest, ChatMessageOut, Citation

router = APIRouter()
_NO_STORE = {"Cache-Control": "private, no-store"}


@router.get("/{document_id}/chat", response_model=list[ChatMessageOut])
async def list_chat(
    document_id: str,
    response: Response,
    version_id: str | None = None,
    session: AsyncSession = Depends(get_session),
    viewer: Viewer = Depends(require_viewer),
) -> list[ChatMessageOut]:
    response.headers.update(_NO_STORE)
    await get_owned_document(session, document_id, viewer)
    q = select(ChatMessage).where(ChatMessage.document_id == document_id)
    if version_id:
        await get_owned_version(session, document_id, version_id, viewer)
        q = q.where(ChatMessage.version_id == version_id)
    q = q.order_by(ChatMessage.created_at.asc())
    rows = (await session.execute(q)).scalars().all()
    out: list[ChatMessageOut] = []
    for m in rows:
        citations = [Citation(**c) for c in json.loads(m.citations_json)] if m.citations_json else []
        out.append(
            ChatMessageOut(
                id=m.id,
                role=m.role,
                content=m.content,
                citations=citations,
                created_at=m.created_at,
            )
        )
    return out


@router.post("/{document_id}/chat", response_model=ChatAnswer)
async def ask_document(
    document_id: str,
    body: ChatAskRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
    viewer: Viewer = Depends(require_viewer),
) -> ChatAnswer:
    response.headers.update(_NO_STORE)
    check_rate_limit(viewer.sub, "chat")
    await get_owned_document(session, document_id, viewer)
    version = await get_owned_version(session, document_id, body.version_id, viewer)
    if version.status != ProcessingStatus.ready:
        raise HTTPException(409, f"Версия ещё не готова (статус: {version.status.value})")

    session.add(
        ChatMessage(
            document_id=document_id,
            version_id=version.id,
            role="user",
            content=body.question,
        )
    )
    await session.flush()

    result = await get_orchestrator().ask(
        session,
        document_id=document_id,
        version_id=version.id,
        question=body.question,
    )
    citations = [Citation(**c) for c in result.get("citations", [])]
    assistant = ChatMessage(
        document_id=document_id,
        version_id=version.id,
        role="assistant",
        content=result["answer"],
        citations_json=json.dumps([c.model_dump() for c in citations], ensure_ascii=False),
    )
    session.add(assistant)
    await session.commit()

    return ChatAnswer(
        answer=result["answer"],
        citations=citations,
        insufficient=bool(result.get("insufficient")),
        message_id=assistant.id,
    )
