from __future__ import annotations

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.identity import Viewer
from app.auth.tokens import decode_access_token
from app.db.models import User
from app.db.session import get_session

_bearer = HTTPBearer(auto_error=False)


async def require_viewer(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: AsyncSession = Depends(get_session),
) -> Viewer:
    raw = None
    if creds is not None and creds.scheme.lower() == "bearer" and creds.credentials:
        raw = creds.credentials
    elif request.query_params.get("access_token"):
        # Allow token in query for file downloads via <a href>
        raw = request.query_params.get("access_token")

    if not raw:
        raise HTTPException(
            status_code=401,
            detail={"error": "unauthorized", "reason": "missing_token", "hint": "Войдите по логину и паролю."},
        )
    try:
        payload = decode_access_token(raw)
        user_id = str(payload.get("sub") or "")
    except Exception as e:
        raise HTTPException(
            status_code=401,
            detail={"error": "unauthorized", "reason": "invalid_token"},
        ) from e

    user = (
        await session.execute(select(User).where(User.id == user_id))
    ).scalar_one_or_none()
    if not user:
        raise HTTPException(401, detail={"error": "unauthorized", "reason": "user_not_found"})

    viewer = Viewer(
        sub=user.id,
        username=user.username,
        name=user.display_name or user.username,
        is_admin=bool(user.is_admin),
    )
    request.state.viewer = viewer
    return viewer
