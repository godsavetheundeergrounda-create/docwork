from urllib.parse import urlparse

from fastapi import APIRouter
from sqlalchemy.engine.url import make_url

from app import __version__
from app.core.config import get_settings
from docwork_models.llm import get_llm

router = APIRouter()


@router.get("/health")
async def health() -> dict:
    """Public liveness probe — no document data."""
    settings = get_settings()
    llm = get_llm()
    db = make_url(settings.database_url)
    docling_ok = False
    try:
        import docling  # noqa: F401

        docling_ok = True
    except ImportError:
        docling_ok = False
    return {
        "status": "ok",
        "version": __version__,
        "app": settings.app_name,
        "database": db.get_backend_name(),
        "database_host": db.host or "",
        "parser": "docling" if docling_ok else "missing-docling",
        "llm_mode": llm.mode_label,
        "llm_model": settings.llm_model,
        "llm_host": urlparse(settings.llm_base_url).netloc,
        "llm_fallback": llm.fallback_to_mock,
        "llm_last_error": llm.last_error,
        "auth": "password",
    }
