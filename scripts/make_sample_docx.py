#!/usr/bin/env python3
"""Generate a sample DOCX for local demos."""

from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "samples" / "reglament.docx"


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    doc.add_heading("Регламент согласования договоров", level=1)
    doc.add_paragraph(
        "Назначение документа: описать процесс согласования договоров с контрагентами "
        "и зафиксировать зоны ответственности."
    )
    doc.add_heading("1. Процесс", level=2)
    doc.add_paragraph(
        "Процесс включает подготовку проекта договора, юридическую проверку, "
        "согласование с финансовым блоком и финальное утверждение."
    )
    doc.add_heading("2. Ответственные", level=2)
    doc.add_paragraph(
        "Ответственный за подготовку — менеджер по работе с клиентами. "
        "Утверждает документ директор по правовым вопросам."
    )
    doc.add_heading("3. Сроки", level=2)
    doc.add_paragraph(
        "Документ утверждён 15.03.2024. Срок повторного пересмотра регламента — ежегодно."
    )
    doc.add_paragraph(
        "При отсутствии замечаний договор считается согласованным в течение пяти рабочих дней."
    )
    doc.save(OUT)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
