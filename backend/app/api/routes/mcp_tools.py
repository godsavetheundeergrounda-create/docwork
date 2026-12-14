from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import require_viewer
from app.auth.identity import Viewer
from app.auth.ownership import get_owned_document, get_owned_version
from app.auth.rate_limit import check_rate_limit
from app.db.session import get_session
from docwork_mcp.tools import TOOL_SPECS, dispatch_tool

router = APIRouter()
_NO_STORE = {"Cache-Control": "private, no-store"}


class ToolCall(BaseModel):
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


@router.get("/tools")
async def list_tools(
    response: Response,
    viewer: Viewer = Depends(require_viewer),
) -> dict:
    response.headers.update(_NO_STORE)
    _ = viewer
    return {"tools": TOOL_SPECS}


@router.post("/tools/call")
async def call_tool(
    body: ToolCall,
    response: Response,
    session: AsyncSession = Depends(get_session),
    viewer: Viewer = Depends(require_viewer),
) -> dict:
    response.headers.update(_NO_STORE)
    check_rate_limit(viewer.sub, "mcp")

    args = dict(body.arguments)
    # Enforce ownership before tool execution
    if "document_id" in args:
        await get_owned_document(session, str(args["document_id"]), viewer)
    if "version_id" in args and "document_id" in args:
        await get_owned_version(session, str(args["document_id"]), str(args["version_id"]), viewer)
    elif "version_id" in args:
        # read_version only has version_id — resolve via owned join
        from sqlalchemy import select
        from app.db.models import Document, DocumentVersion

        row = (
            await session.execute(
                select(DocumentVersion, Document)
                .join(Document, Document.id == DocumentVersion.document_id)
                .where(
                    DocumentVersion.id == str(args["version_id"]),
                    Document.owner_sub == viewer.sub,
                )
            )
        ).first()
        if not row:
            raise HTTPException(404, "Версия не найдена")

    try:
        result = await dispatch_tool(session, body.name, args)
    except TypeError as e:
        raise HTTPException(400, f"Неверные аргументы: {e}") from e
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    return {"name": body.name, "result": result}
