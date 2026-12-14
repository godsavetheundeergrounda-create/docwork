"""Shared typed state — keep payloads small; prefer IDs over full text."""

from __future__ import annotations

from typing import Any, Literal, TypedDict


class PipelineState(TypedDict, total=False):
    document_id: str
    version_id: str
    file_path: str
    format: str
    plain_text: str
    structure_json: str
    chunk_ids: list[str]
    error: str
    stage: Literal["parse", "index", "attributes", "done", "failed"]


class QAState(TypedDict, total=False):
    document_id: str
    version_id: str
    question: str
    hit_summaries: list[dict[str, Any]]  # locator, snippet, score, chunk_id — not full doc
    answer: str
    citations: list[dict[str, Any]]
    insufficient: bool


class EditState(TypedDict, total=False):
    document_id: str
    version_id: str
    request_text: str
    # plain_text loaded only inside editor agent, not stored long-term in orchestrator
    proposed_text: str
    diff: list[dict[str, str]]
    summary: str


class DiffState(TypedDict, total=False):
    document_id: str
    version_a_id: str
    version_b_id: str
    text_diff: list[dict[str, str]]
    attribute_diffs: list[dict[str, Any]]
