"""Document parsing via Docling (required). Lightweight fallbacks only if conversion fails."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import asdict, dataclass
from pathlib import Path

logger = logging.getLogger("docwork.parser")


@dataclass
class TextBlock:
    text: str
    locator: str
    page_or_section: str


@dataclass
class ParsedDocument:
    plain_text: str
    blocks: list[TextBlock]
    structure: dict

    def to_structure_json(self) -> str:
        return json.dumps(
            {
                "blocks": [asdict(b) for b in self.blocks],
                "meta": self.structure,
            },
            ensure_ascii=False,
        )


def _require_docling() -> None:
    try:
        import docling  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(
            "Docling не установлен. В каталоге backend выполните: uv sync"
        ) from exc


def _parse_with_docling(path: Path) -> ParsedDocument:
    from docling.document_converter import DocumentConverter

    converter = DocumentConverter()
    result = converter.convert(str(path))
    doc = result.document
    blocks: list[TextBlock] = []
    texts: list[str] = []

    try:
        md = doc.export_to_markdown()
    except Exception:
        md = str(doc)

    if not (md or "").strip():
        raise ValueError("Docling вернул пустой текст — в файле нет извлекаемого текстового слоя.")

    pages = re.split(r"\n(?=#{1,3}\s)", md) if md else [md]
    if len(pages) == 1:
        paras = [p.strip() for p in re.split(r"\n\s*\n", md) if p.strip()]
        for i, para in enumerate(paras, start=1):
            loc = f"section:p{i}"
            blocks.append(TextBlock(text=para, locator=loc, page_or_section=f"§{i}"))
            texts.append(para)
    else:
        for i, page in enumerate(pages, start=1):
            page = page.strip()
            if not page:
                continue
            loc = f"page:{i}"
            blocks.append(TextBlock(text=page, locator=loc, page_or_section=f"стр. {i}"))
            texts.append(page)

    if not blocks:
        raise ValueError("Docling не смог выделить текстовые блоки из документа.")

    return ParsedDocument(
        plain_text="\n\n".join(texts),
        blocks=blocks,
        structure={"engine": "docling", "block_count": len(blocks)},
    )


def _parse_pdf_fallback(path: Path) -> ParsedDocument:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    blocks: list[TextBlock] = []
    texts: list[str] = []
    for i, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if not text:
            continue
        paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()] or [text]
        for j, para in enumerate(paras, start=1):
            loc = f"page:{i}/p:{j}"
            blocks.append(TextBlock(text=para, locator=loc, page_or_section=f"стр. {i}"))
            texts.append(para)

    if not blocks:
        raise ValueError(
            "В PDF не найден текстовый слой. Сканы и OCR в MVP не поддерживаются."
        )

    return ParsedDocument(
        plain_text="\n\n".join(texts),
        blocks=blocks,
        structure={"engine": "pypdf-fallback", "pages": len(reader.pages), "block_count": len(blocks)},
    )


def _parse_docx_fallback(path: Path) -> ParsedDocument:
    from docx import Document as DocxDocument

    doc = DocxDocument(str(path))
    blocks: list[TextBlock] = []
    texts: list[str] = []
    section = 1
    para_in_section = 0

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style = (para.style.name or "") if para.style else ""
        if style.startswith("Heading"):
            section += 1 if para_in_section else 0
            para_in_section = 0
            loc = f"section:{section}/heading"
            blocks.append(TextBlock(text=text, locator=loc, page_or_section=f"§{section}"))
        else:
            para_in_section += 1
            loc = f"section:{section}/p:{para_in_section}"
            blocks.append(TextBlock(text=text, locator=loc, page_or_section=f"§{section}"))
        texts.append(text)

    for ti, table in enumerate(doc.tables, start=1):
        rows = []
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                rows.append(" | ".join(cells))
        if rows:
            text = "\n".join(rows)
            loc = f"table:{ti}"
            blocks.append(TextBlock(text=text, locator=loc, page_or_section=f"табл. {ti}"))
            texts.append(text)

    if not blocks:
        raise ValueError("DOCX пуст или не содержит извлекаемого текста.")

    return ParsedDocument(
        plain_text="\n\n".join(texts),
        blocks=blocks,
        structure={"engine": "python-docx-fallback", "block_count": len(blocks)},
    )


def parse_document(path: Path, fmt: str) -> ParsedDocument:
    """Parse PDF/DOCX through Docling. Fallbacks only if Docling conversion fails."""
    _require_docling()
    try:
        return _parse_with_docling(path)
    except Exception as exc:
        logger.warning("Docling failed for %s (%s); using lightweight fallback", path.name, exc)
        if fmt == "pdf":
            parsed = _parse_pdf_fallback(path)
        elif fmt == "docx":
            parsed = _parse_docx_fallback(path)
        else:
            raise ValueError(f"Неизвестный формат: {fmt}") from exc
        meta = dict(parsed.structure)
        meta["docling_error"] = str(exc)[:500]
        return ParsedDocument(plain_text=parsed.plain_text, blocks=parsed.blocks, structure=meta)


def chunk_blocks(
    blocks: list[TextBlock],
    max_chars: int = 1200,
    overlap: int = 150,
) -> list[TextBlock]:
    """Merge/split blocks into retrieval-sized chunks; keep locators."""
    chunks: list[TextBlock] = []
    buf = ""
    buf_locator = ""
    buf_section = ""

    def flush() -> None:
        nonlocal buf, buf_locator, buf_section
        if buf.strip():
            chunks.append(
                TextBlock(text=buf.strip(), locator=buf_locator, page_or_section=buf_section)
            )
        buf = ""

    for block in blocks:
        if not buf:
            buf = block.text
            buf_locator = block.locator
            buf_section = block.page_or_section
            if len(buf) >= max_chars:
                start = 0
                while start < len(buf):
                    end = min(start + max_chars, len(buf))
                    piece = buf[start:end]
                    chunks.append(
                        TextBlock(
                            text=piece,
                            locator=f"{block.locator}#{start}",
                            page_or_section=block.page_or_section,
                        )
                    )
                    start = max(end - overlap, end) if end < len(buf) else end
                buf = ""
            continue

        candidate = f"{buf}\n\n{block.text}"
        if len(candidate) <= max_chars:
            buf = candidate
        else:
            flush()
            buf = block.text
            buf_locator = block.locator
            buf_section = block.page_or_section

    flush()
    return chunks
