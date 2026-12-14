from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py → parents[3] = repository root
ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    # Absolute paths so .env is found even if uvicorn started from another cwd.
    model_config = SettingsConfigDict(
        env_file=(
            str(ROOT / "backend" / ".env"),
            str(ROOT / ".env"),
            ".env",
        ),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "DocWork"
    api_prefix: str = "/api"
    host: str = "0.0.0.0"
    port: int = 8765
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8765"

    # PostgreSQL by default (docker compose service `postgres`).
    # Override with sqlite+aiosqlite:///... only for emergency offline demos.
    database_url: str = "postgresql+asyncpg://docwork:docwork@localhost:5432/docwork"
    upload_dir: Path = ROOT / "data" / "uploads"
    versions_dir: Path = ROOT / "data" / "versions"

    def model_post_init(self, __context: object) -> None:  # noqa: ARG002
        # Platform / docker often provide postgresql:// — force async driver.
        url = (self.database_url or "").strip().strip('"').strip("'")
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+asyncpg://", 1)
        elif url.startswith("postgresql://") and "+asyncpg" not in url:
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        self.database_url = url

        # Normalize LLM URL from .env (trim spaces/quotes pasted from messengers).
        base = (self.llm_base_url or "").strip().strip('"').strip("'")
        if not base:
            base = "https://api.groq.com/openai/v1"
        if not base.startswith(("http://", "https://")):
            base = "https://" + base
        self.llm_base_url = base.rstrip("/") + "/"

        if self.llm_api_key:
            self.llm_api_key = self.llm_api_key.strip().strip('"').strip("'") or None
        if self.llm_model:
            self.llm_model = self.llm_model.strip().strip('"').strip("'")
        if self.qdrant_url:
            q = self.qdrant_url.strip().strip('"').strip("'")
            if q and not q.startswith(("http://", "https://")):
                q = "http://" + q
            self.qdrant_url = q or None

    qdrant_url: str | None = None  # None → in-memory
    qdrant_collection: str = "doc_chunks"
    embedding_dim: int = 384

    llm_api_key: str | None = None
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_model: str = "openai/gpt-oss-20b"
    use_mock_llm: bool = True  # fallback when no API key

    retrieval_top_k: int = 6
    max_chunk_chars: int = 1200
    chunk_overlap: int = 150

    # Company login (JWT) — no Cursor identity required
    jwt_secret: str = "docwork-dev-secret-change-me"
    jwt_expire_hours: int = 72
    admin_username: str = "admin"
    admin_password: str = "admin123"
    allow_self_register: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.versions_dir.mkdir(parents=True, exist_ok=True)
    (ROOT / "data").mkdir(parents=True, exist_ok=True)
    return settings
