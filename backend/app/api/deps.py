from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session

SessionDep = AsyncGenerator[AsyncSession, None]

__all__ = ["get_session", "SessionDep"]
