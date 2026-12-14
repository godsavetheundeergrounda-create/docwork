from collections.abc import AsyncGenerator

from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import Base

_settings = get_settings()
engine = create_async_engine(_settings.database_url, echo=False)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


def _ensure_owner_column(sync_conn) -> None:
    """Add owner_sub if an older DB predates auth; wipe orphan rows without owner."""
    insp = inspect(sync_conn)
    if "documents" not in insp.get_table_names():
        return
    cols = {c["name"] for c in insp.get_columns("documents")}
    if "owner_sub" in cols:
        return
    # SQLite / Postgres: add column then delete unowned legacy rows
    sync_conn.execute(text("ALTER TABLE documents ADD COLUMN owner_sub VARCHAR(128)"))
    sync_conn.execute(text("DELETE FROM documents WHERE owner_sub IS NULL OR owner_sub = ''"))


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_ensure_owner_column)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        yield session
