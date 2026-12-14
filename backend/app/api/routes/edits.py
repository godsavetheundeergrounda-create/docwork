from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from docwork_llm.agents.orchestrator import get_orchestrator
from app.auth.deps import require_viewer
from app.auth.identity import Viewer
from app.auth.ownership import get_owned_document, get_owned_version
from app.auth.rate_limit import check_rate_limit
from app.db.models import DocumentVersion, EditProposal, ProcessingStatus
from app.db.session import get_session
from docwork_contracts.common import DiffHunk, EditConfirmIn, EditProposalOut, EditRequestIn, VersionOut
from app.services.storage import copy_version_file
from app.services.writers import write_docx, write_pdf
from app.workers.tasks import process_version_job

router = APIRouter()
_NO_STORE = {"Cache-Control": "private, no-store"}


def _proposal_out(p: EditProposal) -> EditProposalOut:
    diff_raw = json.loads(p.diff_json)
    return EditProposalOut(
        id=p.id,
        document_id=p.document_id,
        base_version_id=p.base_version_id,
        request_text=p.request_text,
        proposed_text=p.proposed_text,
        diff=[DiffHunk(**h) for h in diff_raw],
        status=p.status,
        created_at=p.created_at,
    )


async def _owned_proposal(
    session: AsyncSession, document_id: str, proposal_id: str, viewer: Viewer
) -> EditProposal:
    await get_owned_document(session, document_id, viewer)
    proposal = await session.get(EditProposal, proposal_id)
    if not proposal or proposal.document_id != document_id:
        raise HTTPException(404, "Черновик правки не найден")
    return proposal


@router.post("/{document_id}/edits", response_model=EditProposalOut)
async def create_edit_proposal(
    document_id: str,
    body: EditRequestIn,
    response: Response,
    session: AsyncSession = Depends(get_session),
    viewer: Viewer = Depends(require_viewer),
) -> EditProposalOut:
    response.headers.update(_NO_STORE)
    check_rate_limit(viewer.sub, "edit")
    await get_owned_document(session, document_id, viewer)
    version = await get_owned_version(session, document_id, body.version_id, viewer)
    if version.status != ProcessingStatus.ready:
        raise HTTPException(409, "Редактировать можно только готовую версию")

    result = await get_orchestrator().propose_edit(
        session,
        document_id=document_id,
        version_id=version.id,
        request_text=body.request_text,
    )
    proposal = EditProposal(
        document_id=document_id,
        base_version_id=version.id,
        request_text=body.request_text,
        proposed_text=result["proposed_text"],
        diff_json=json.dumps(result["diff"], ensure_ascii=False),
        status="pending",
    )
    session.add(proposal)
    await session.commit()
    await session.refresh(proposal)
    return _proposal_out(proposal)


@router.get("/{document_id}/edits/{proposal_id}", response_model=EditProposalOut)
async def get_proposal(
    document_id: str,
    proposal_id: str,
    response: Response,
    session: AsyncSession = Depends(get_session),
    viewer: Viewer = Depends(require_viewer),
) -> EditProposalOut:
    response.headers.update(_NO_STORE)
    proposal = await _owned_proposal(session, document_id, proposal_id, viewer)
    return _proposal_out(proposal)


@router.post("/{document_id}/edits/{proposal_id}/confirm", response_model=VersionOut | EditProposalOut)
async def confirm_edit(
    document_id: str,
    proposal_id: str,
    body: EditConfirmIn,
    response: Response,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    viewer: Viewer = Depends(require_viewer),
):
    response.headers.update(_NO_STORE)
    check_rate_limit(viewer.sub, "edit")
    proposal = await _owned_proposal(session, document_id, proposal_id, viewer)
    if proposal.status != "pending":
        raise HTTPException(409, f"Черновик уже в статусе {proposal.status}")

    if not body.accept:
        proposal.status = "rejected"
        await session.commit()
        return _proposal_out(proposal)

    doc = await get_owned_document(session, document_id, viewer)
    base = await get_owned_version(session, document_id, proposal.base_version_id, viewer)

    versions = (
        await session.execute(
            select(DocumentVersion)
            .where(DocumentVersion.document_id == document_id)
            .order_by(DocumentVersion.version_number.desc())
        )
    ).scalars().all()
    next_num = (versions[0].version_number if versions else 0) + 1

    dest_dir = Path(base.file_path).parent
    dest = dest_dir / f"v{next_num}.{doc.format}"
    if doc.format == "docx":
        write_docx(proposal.proposed_text, dest)
    else:
        write_pdf(proposal.proposed_text, dest)
        if not dest.exists():
            dest = copy_version_file(Path(base.file_path), document_id, next_num, doc.format)

    new_version = DocumentVersion(
        document_id=document_id,
        version_number=next_num,
        status=ProcessingStatus.pending,
        status_message="В очереди после правки",
        file_path=str(dest),
        edit_request=proposal.request_text,
        parent_version_id=base.id,
        plain_text=proposal.proposed_text,
    )
    session.add(new_version)
    proposal.status = "accepted"
    await session.commit()

    background_tasks.add_task(process_version_job, new_version.id)

    result = await session.execute(
        select(DocumentVersion)
        .where(DocumentVersion.id == new_version.id)
        .options(selectinload(DocumentVersion.attributes))
    )
    return VersionOut.model_validate(result.scalar_one())
