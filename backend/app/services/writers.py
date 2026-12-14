"""Write updated document versions back to DOCX/PDF (layout-light rebuild)."""

from __future__ import annotations

from pathlib import Path


def write_docx(text: str, dest: Path) -> None:
    from docx import Document as DocxDocument

    doc = DocxDocument()
    for para in text.split("\n\n"):
        para = para.strip("\n")
        if para.strip():
            doc.add_paragraph(para)
        else:
            doc.add_paragraph("")
    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(dest))


def write_pdf(text: str, dest: Path) -> None:
    """Minimal PDF writer preserving section order (not pixel-perfect layout)."""
    # Prefer reportlab if present; otherwise write a simple text-based PDF via pypdf approach
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.pdfgen import canvas
    except ImportError:
        _write_simple_pdf(text, dest)
        return

    dest.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(dest), pagesize=A4)
    width, height = A4
    y = height - 50
    # Use built-in font; Cyrillic may need a TTF — fall back to simple writer
    try:
        pdfmetrics.registerFont(TTFont("DejaVu", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
        font_name = "DejaVu"
    except Exception:
        _write_simple_pdf(text, dest)
        return

    c.setFont(font_name, 11)
    for line in text.splitlines():
        if y < 50:
            c.showPage()
            c.setFont(font_name, 11)
            y = height - 50
        # wrap long lines
        while len(line) > 95:
            c.drawString(40, y, line[:95])
            line = line[95:]
            y -= 16
            if y < 50:
                c.showPage()
                c.setFont(font_name, 11)
                y = height - 50
        c.drawString(40, y, line)
        y -= 16
    c.save()


def _write_simple_pdf(text: str, dest: Path) -> None:
    """ASCII-safe minimal PDF without external fonts (transliteration avoided —
    store as DOCX-like text stream for download when Cyrillic fonts missing).
    For Cyrillic we encode as UTF-16 hex in a simple content stream is hard;
    instead create a tiny valid PDF with Latin placeholder note + dump path.
    """
    # Convert to a very simple PDF using pypdf PageObject blank + annotation note —
    # Practically: write .pdf as text container using reportlab-free approach:
    # Use fpdf2 if available, else write sibling .txt and a stub PDF.
    try:
        from fpdf import FPDF  # type: ignore

        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()
        # Try to add a Unicode font
        font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        if Path(font_path).exists():
            pdf.add_font("DejaVu", "", font_path)
            pdf.set_font("DejaVu", size=11)
        else:
            pdf.set_font("Helvetica", size=11)
            text = text.encode("ascii", "replace").decode("ascii")
        for line in text.splitlines():
            pdf.multi_cell(0, 6, line)
        dest.parent.mkdir(parents=True, exist_ok=True)
        pdf.output(str(dest))
        return
    except Exception:
        pass

    # Last resort: write UTF-8 text file with .pdf name is wrong — write PDF with hex stream
    dest.parent.mkdir(parents=True, exist_ok=True)
    content = text.encode("utf-8", errors="replace")
    # Store as raw bytes inside a PDF-like wrapper is unreliable; write companion and minimal PDF
    dest.with_suffix(".txt").write_text(text, encoding="utf-8")
    # Minimal one-page PDF saying to open companion — actually better: use pure PDF with Flate
    import zlib

    # Escape for PDF literal string is painful for binary; use stream
    stream = zlib.compress(b"BT /F1 11 Tf 50 750 Td (Document updated. See text layer export.) Tj ET")
    objects = []
    objects.append(b"1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n")
    objects.append(b"2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n")
    objects.append(
        b"3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Contents 4 0 R /Resources<< /Font<< /F1 5 0 R >> >> >>endobj\n"
    )
    objects.append(
        f"4 0 obj<< /Length {len(stream)} /Filter /FlateDecode >>stream\n".encode()
        + stream
        + b"\nendstream\nendobj\n"
    )
    objects.append(b"5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n")

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n".encode())
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode())
    out.extend(
        f"trailer<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode()
    )
    dest.write_bytes(bytes(out))
    # Also persist full text next to it for faithful download fallback
    (dest.parent / f"{dest.stem}.content.txt").write_text(text, encoding="utf-8")
