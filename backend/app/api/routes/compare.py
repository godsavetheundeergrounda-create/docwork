from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.ext.asyncio import AsyncSession

from docwork_llm.agents.orchestrator import get_orchestrator
from app.auth.deps import require_viewer
from app.auth.identity import Viewer
from app.auth.ownership import get_owned_document, get_owned_version
from app.auth.rate_limit import check_rate_limit
from app.db.session import get_session
from docwork_contracts.common import (
    AttributeDiff,
    CompareRequest,
    CompareResult,
    DiffHunk,
    VersionOut,
)

router = APIRouter()
_NO_STORE = {"Cache-Control": "private, no-store"}


@router.post("/{document_id}/compare", response_model=CompareResult)
async def compare_versions(
    document_id: str,
    body: CompareRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
    viewer: Viewer = Depends(require_viewer),
) -> CompareResult:
    response.headers.update(_NO_STORE)
    check_rate_limit(viewer.sub, "compare")
    if body.version_a_id == body.version_b_id:
        raise HTTPException(400, "Выберите две разные версии")

    await get_owned_document(session, document_id, viewer)
    va = await get_owned_version(session, document_id, body.version_a_id, viewer)
    vb = await get_owned_version(session, document_id, body.version_b_id, viewer)

    result = await get_orchestrator().compare(
        session,
        document_id=document_id,
        version_a_id=va.id,
        version_b_id=vb.id,
    )
    return CompareResult(
        version_a=VersionOut.model_validate(va),
        version_b=VersionOut.model_validate(vb),
        text_diff=[DiffHunk(**h) for h in result["text_diff"]],
        attribute_diffs=[AttributeDiff(**a) for a in result["attribute_diffs"]],
        meta={"mode": "git-like"},
    )
