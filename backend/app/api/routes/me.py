from fastapi import APIRouter, Depends, Response

from app.auth.deps import require_viewer
from app.auth.identity import Viewer

router = APIRouter()
_NO_STORE = {"Cache-Control": "private, no-store"}


@router.get("/me")
async def me(
    response: Response,
    viewer: Viewer = Depends(require_viewer),
) -> dict:
    """Current company user (JWT). Same payload as /api/auth/me."""
    response.headers.update(_NO_STORE)
    return {
        "id": viewer.sub,
        "username": viewer.username,
        "name": viewer.name,
        "is_admin": viewer.is_admin,
    }
