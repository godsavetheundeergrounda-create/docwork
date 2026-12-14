from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Citation(BaseModel):
    chunk_id: str
    locator: str
    snippet: str
    score: float | None = None


class AttributeOut(ORMModel):
    id: str
    key: str
    label: str
    value: str | None
    status: str
    source_fragment: str | None
    source_locator: str | None
    normalized_date: str | None = None


class VersionOut(ORMModel):
    id: str
    document_id: str
    version_number: int
    status: str
    status_message: str | None = None
    created_at: datetime
    edit_request: str | None = None
    parent_version_id: str | None = None
    attributes: list[AttributeOut] = Field(default_factory=list)


class DocumentOut(ORMModel):
    id: str
    title: str
    original_filename: str
    format: str
    created_at: datetime
    updated_at: datetime
    versions: list[VersionOut] = Field(default_factory=list)


class DocumentSummary(ORMModel):
    id: str
    title: str
    original_filename: str
    format: str
    created_at: datetime
    updated_at: datetime
    latest_version: int | None = None
    latest_status: str | None = None


class ChatAskRequest(BaseModel):
    version_id: str
    question: str = Field(min_length=1, max_length=4000)


class ChatAnswer(BaseModel):
    answer: str
    citations: list[Citation]
    insufficient: bool = False
    message_id: str | None = None


class ChatMessageOut(ORMModel):
    id: str
    role: str
    content: str
    citations: list[Citation] = Field(default_factory=list)
    created_at: datetime


class EditRequestIn(BaseModel):
    version_id: str
    request_text: str = Field(min_length=1, max_length=8000)


class DiffHunk(BaseModel):
    op: str  # equal | insert | delete
    text: str


class EditProposalOut(BaseModel):
    id: str
    document_id: str
    base_version_id: str
    request_text: str
    proposed_text: str
    diff: list[DiffHunk]
    status: str
    created_at: datetime


class EditConfirmIn(BaseModel):
    accept: bool = True


class CompareRequest(BaseModel):
    version_a_id: str
    version_b_id: str


class AttributeDiff(BaseModel):
    key: str
    label: str
    old_value: str | None
    new_value: str | None
    old_status: str | None = None
    new_status: str | None = None
    old_source_locator: str | None = None
    new_source_locator: str | None = None
    old_normalized_date: str | None = None
    new_normalized_date: str | None = None
    changed: bool


class CompareResult(BaseModel):
    version_a: VersionOut
    version_b: VersionOut
    text_diff: list[DiffHunk]
    attribute_diffs: list[AttributeDiff]
    meta: dict[str, Any] = Field(default_factory=dict)
