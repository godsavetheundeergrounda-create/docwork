"""Fire-and-forget version processing with its own DB session."""

from __future__ import annotations

import logging

from docwork_llm.agents.orchestrator import get_orchestrator
from app.db.models import DocumentVersion
from app.db.session import SessionLocal

logger = logging.getLogger(__name__)


async def process_version_job(version_id: str) -> None:
    async with SessionLocal() as session:
        version = await session.get(DocumentVersion, version_id)
        if not version:
            logger.error("Version %s not found", version_id)
            return
        try:
            await get_orchestrator().process_version(session, version)
        except Exception:
            logger.exception("Failed processing version %s", version_id)
