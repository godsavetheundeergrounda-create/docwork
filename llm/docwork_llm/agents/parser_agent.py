"""Sub-agent: parse file → structured blocks. No LLM, minimal memory."""

from __future__ import annotations

from pathlib import Path

from docwork_llm.agents.state import PipelineState
from app.core.config import get_settings
from docwork_mcp.parser import chunk_blocks, parse_document


def run_parser(state: PipelineState) -> PipelineState:
    path = Path(state["file_path"])
    fmt = state["format"]
    parsed = parse_document(path, fmt)
    settings = get_settings()
    chunks = chunk_blocks(
        parsed.blocks,
        max_chars=settings.max_chunk_chars,
        overlap=settings.chunk_overlap,
    )
    # Encode chunks into structure_json for indexer (compact transfer)
    import json

    structure = {
        "meta": parsed.structure,
        "chunks": [
            {
                "text": c.text,
                "locator": c.locator,
                "page_or_section": c.page_or_section,
            }
            for c in chunks
        ],
    }
    return {
        **state,
        "plain_text": parsed.plain_text,
        "structure_json": json.dumps(structure, ensure_ascii=False),
        "stage": "index",
    }
