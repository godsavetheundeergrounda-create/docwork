"""MCP-style tool definitions callable from agents or an MCP host.

Tools talk to the same services as the HTTP API so context stays thin:
search returns locators+snippets, read_version returns metadata or capped text.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from docwork_llm.agents.orchestrator import get_orchestrator
from app.db.models import DocumentVersion
from app.services.vectorstore import get_vectorstore


TOOL_SPECS = [
    {
        "name": "search_fragments",
        "description": "Семантический поиск фрагментов внутри конкретной версии документа.",
        "parameters": {
            "document_id": "string",
            "version_id": "string",
            "query": "string",
            "top_k": "number?",
        },
    },
    {
        "name": "read_version",
        "description": "Метаданные и усечённый текст версии (не весь файл целиком).",
        "parameters": {"version_id": "string", "max_chars": "number?"},
    },
    {
        "name": "prepare_edit",
        "description": "Подготовить diff правки по текстовому запросу без сохранения версии.",
        "parameters": {
            "document_id": "string",
            "version_id": "string",
            "request_text": "string",
        },
    },
]


async def search_fragments(
    session: AsyncSession,
    *,
    document_id: str,
    version_id: str,
    query: str,
    top_k: int = 6,
) -> list[dict[str, Any]]:
    _ = session
    hits = get_vectorstore().search(
        query=query, document_id=document_id, version_id=version_id, top_k=top_k
    )
    return [
        {
            "chunk_id": h.chunk_id,
            "locator": h.locator,
            "snippet": h.text[:450],
            "score": h.score,
        }
        for h in hits
    ]


async def read_version(
    session: AsyncSession,
    *,
    version_id: str,
    max_chars: int = 4000,
) -> dict[str, Any]:
    version = await session.get(DocumentVersion, version_id)
    if not version:
        return {"error": "version_not_found"}
    text = version.plain_text or ""
    truncated = len(text) > max_chars
    return {
        "version_id": version.id,
        "document_id": version.document_id,
        "version_number": version.version_number,
        "status": version.status.value,
        "text": text[:max_chars],
        "truncated": truncated,
        "total_chars": len(text),
    }


async def prepare_edit(
    session: AsyncSession,
    *,
    document_id: str,
    version_id: str,
    request_text: str,
) -> dict[str, Any]:
    return await get_orchestrator().propose_edit(
        session,
        document_id=document_id,
        version_id=version_id,
        request_text=request_text,
    )


async def dispatch_tool(session: AsyncSession, name: str, arguments: dict[str, Any]) -> Any:
    if name == "search_fragments":
        return await search_fragments(session, **arguments)
    if name == "read_version":
        return await read_version(session, **arguments)
    if name == "prepare_edit":
        return await prepare_edit(session, **arguments)
    raise ValueError(f"Unknown tool: {name}")
