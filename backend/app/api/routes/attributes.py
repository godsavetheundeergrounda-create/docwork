from fastapi import APIRouter, Depends, Response

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import require_viewer
from app.auth.identity import Viewer
from app.auth.ownership import get_owned_version
from app.db.session import get_session
from docwork_contracts.common import AttributeOut

router = APIRouter()
_NO_STORE = {"Cache-Control": "private, no-store"}


@router.get("/{document_id}/versions/{version_id}/attributes", response_model=list[AttributeOut])
async def list_attributes(
    document_id: str,
    version_id: str,
    response: Response,
    session: AsyncSession = Depends(get_session),
    viewer: Viewer = Depends(require_viewer),
) -> list[AttributeOut]:
    response.headers.update(_NO_STORE)
    version = await get_owned_version(session, document_id, version_id, viewer)
    return [AttributeOut.model_validate(a) for a in version.attributes]
