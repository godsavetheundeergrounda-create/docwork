from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.deps import require_viewer
from app.auth.identity import Viewer
from app.auth.ownership import get_owned_document, get_owned_version
from app.auth.rate_limit import check_rate_limit
from app.db.models import Document, DocumentVersion, ProcessingStatus
from app.db.session import get_session
from docwork_contracts.common import DocumentOut, DocumentSummary, VersionOut
from app.services.storage import detect_format, save_upload
from app.workers.tasks import process_version_job

router = APIRouter()

_NO_STORE = {"Cache-Control": "private, no-store"}


def _doc_summary(doc: Document) -> DocumentSummary:
    latest = doc.versions[-1] if doc.versions else None
    return DocumentSummary(
        id=doc.id,
        title=doc.title,
        original_filename=doc.original_filename,
        format=doc.format,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
        latest_version=latest.version_number if latest else None,
        latest_status=latest.status.value if latest else None,
    )


@router.get("", response_model=list[DocumentSummary])
async def list_documents(
    response: Response,
    session: AsyncSession = Depends(get_session),
    viewer: Viewer = Depends(require_viewer),
) -> list[DocumentSummary]:
    response.headers.update(_NO_STORE)
    result = await session.execute(
        select(Document)
        .where(Document.owner_sub == viewer.sub)
        .options(selectinload(Document.versions))
        .order_by(Document.created_at.desc())
    )
    docs = result.scalars().unique().all()
    return [_doc_summary(d) for d in docs]


@router.post("", response_model=DocumentOut, status_code=201)
async def upload_document(
    response: Response,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
    viewer: Viewer = Depends(require_viewer),
) -> DocumentOut:
    response.headers.update(_NO_STORE)
    check_rate_limit(viewer.sub, "upload")
    if not file.filename:
        raise HTTPException(400, "Файл без имени")
    try:
        fmt = detect_format(file.filename)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e

    data = await file.read()
    if not data:
        raise HTTPException(400, "Пустой файл")
    if len(data) > 40 * 1024 * 1024:
        raise HTTPException(400, "Максимальный размер файла — 40 МБ")

    title = Path(file.filename).stem
    doc = Document(
        owner_sub=viewer.sub,
        title=title,
        original_filename=file.filename,
        format=fmt,
    )
    session.add(doc)
    await session.flush()

    path = await save_upload(file.filename, data, doc.id, version=1)
    version = DocumentVersion(
        document_id=doc.id,
        version_number=1,
        status=ProcessingStatus.pending,
        status_message="В очереди на обработку",
        file_path=str(path),
    )
    session.add(version)
    await session.commit()

    result = await session.execute(
        select(Document)
        .where(Document.id == doc.id, Document.owner_sub == viewer.sub)
        .options(selectinload(Document.versions).selectinload(DocumentVersion.attributes))
    )
    doc = result.scalar_one()
    background_tasks.add_task(process_version_job, version.id)
    return DocumentOut.model_validate(doc)


@router.get("/{document_id}", response_model=DocumentOut)
async def get_document(
    document_id: str,
    response: Response,
    session: AsyncSession = Depends(get_session),
    viewer: Viewer = Depends(require_viewer),
) -> DocumentOut:
    response.headers.update(_NO_STORE)
    doc = await get_owned_document(session, document_id, viewer)
    return DocumentOut.model_validate(doc)


@router.get("/{document_id}/versions/{version_id}", response_model=VersionOut)
async def get_version(
    document_id: str,
    version_id: str,
    response: Response,
    session: AsyncSession = Depends(get_session),
    viewer: Viewer = Depends(require_viewer),
) -> VersionOut:
    response.headers.update(_NO_STORE)
    version = await get_owned_version(session, document_id, version_id, viewer)
    return VersionOut.model_validate(version)


@router.get("/{document_id}/versions/{version_id}/text")
async def get_version_text(
    document_id: str,
    version_id: str,
    response: Response,
    session: AsyncSession = Depends(get_session),
    viewer: Viewer = Depends(require_viewer),
) -> dict:
    response.headers.update(_NO_STORE)
    version = await get_owned_version(session, document_id, version_id, viewer)
    return {
        "version_id": version.id,
        "status": version.status.value,
        "status_message": version.status_message,
        "plain_text": version.plain_text or "",
        "structure": json.loads(version.structure_json) if version.structure_json else None,
    }


@router.get("/{document_id}/versions/{version_id}/download")
async def download_version(
    document_id: str,
    version_id: str,
    session: AsyncSession = Depends(get_session),
    viewer: Viewer = Depends(require_viewer),
):
    version = await get_owned_version(session, document_id, version_id, viewer)
    path = Path(version.file_path)
    if not path.exists():
        alt = path.with_suffix(".content.txt")
        if alt.exists():
            return FileResponse(
                alt,
                filename=f"v{version.version_number}.txt",
                media_type="text/plain",
                headers=_NO_STORE,
            )
        raise HTTPException(404, "Файл версии отсутствует на диске")

    doc = await get_owned_document(session, document_id, viewer)
    filename = f"{doc.title}_v{version.version_number}.{doc.format}"
    media = (
        "application/pdf"
        if path.suffix.lower() == ".pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    return FileResponse(path, filename=filename, media_type=media, headers=_NO_STORE)


@router.delete("/{document_id}", status_code=204)
async def delete_document(
    document_id: str,
    response: Response,
    session: AsyncSession = Depends(get_session),
    viewer: Viewer = Depends(require_viewer),
) -> None:
    response.headers.update(_NO_STORE)
    doc = await get_owned_document(session, document_id, viewer)
    await session.delete(doc)
    await session.commit()
