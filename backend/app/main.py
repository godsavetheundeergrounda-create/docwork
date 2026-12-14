from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import api_router
from app.core.config import ROOT, get_settings
from app.db.session import init_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("docwork")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    try:
        await init_db()
    except Exception as exc:
        db = settings.database_url.split("@")[-1] if "@" in settings.database_url else settings.database_url
        raise RuntimeError(
            "Не удалось подключиться к БД (%s): %s. "
            "Запустите PostgreSQL: docker compose up -d postgres "
            "(из корня проекта) и проверьте DATABASE_URL в backend/.env"
            % (db, exc)
        ) from exc
    from app.auth.bootstrap import ensure_admin_user
    from app.services.vectorstore import get_vectorstore

    await ensure_admin_user()
    get_vectorstore()
    logger.info(
        "DocWork ready on port %s (llm=%s, auth=login/password)",
        settings.port,
        "mock" if not settings.llm_api_key or settings.use_mock_llm else "live",
    )
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list or ["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router, prefix=settings.api_prefix)

    static_dir = ROOT / "frontend" / "dist"
    if static_dir.exists():
        app.mount("/assets", StaticFiles(directory=static_dir / "assets"), name="assets")

        @app.get("/")
        async def spa_index():
            index = static_dir / "index.html"
            if index.exists():
                return FileResponse(index)
            return {"message": "Frontend not built. Run frontend dev server or npm run build."}

        @app.get("/{full_path:path}")
        async def spa_fallback(full_path: str):
            # Don't swallow API
            if full_path.startswith("api"):
                return {"detail": "Not Found"}
            index = static_dir / "index.html"
            if index.exists():
                return FileResponse(index)
            return {"detail": "Not Found"}

    return app


app = create_app()


def run() -> None:
    import uvicorn

    settings = get_settings()
    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=False)


if __name__ == "__main__":
    run()
