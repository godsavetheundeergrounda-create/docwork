from __future__ import annotations

import shutil
import uuid
from pathlib import Path

import aiofiles

from app.core.config import get_settings


ALLOWED_EXTENSIONS = {".pdf", ".docx"}


def detect_format(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Поддерживаются только PDF и DOCX, получено: {ext or 'без расширения'}")
    return ext.lstrip(".")


async def save_upload(filename: str, data: bytes, document_id: str, version: int) -> Path:
    settings = get_settings()
    fmt = detect_format(filename)
    dest_dir = settings.versions_dir / document_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"v{version}.{fmt}"
    async with aiofiles.open(dest, "wb") as f:
        await f.write(data)
    # Keep original upload copy for audit
    upload_copy = settings.upload_dir / f"{document_id}_{uuid.uuid4().hex[:8]}_{Path(filename).name}"
    async with aiofiles.open(upload_copy, "wb") as f:
        await f.write(data)
    return dest


def copy_version_file(src: Path, document_id: str, version: int, fmt: str) -> Path:
    settings = get_settings()
    dest_dir = settings.versions_dir / document_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"v{version}.{fmt}"
    shutil.copy2(src, dest)
    return dest
