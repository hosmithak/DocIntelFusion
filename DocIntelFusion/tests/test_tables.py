"""Table extraction tests."""

from __future__ import annotations

from pathlib import Path

from docintel_fusion.models.tables.ensemble import PdfPlumberTableEngine

BENCHMARK_PDF = Path(__file__).resolve().parents[2] / ".." / "reports" / "benchmark" / "emergency_hotlines.pdf"


def test_pdfplumber_extracts_tables() -> None:
    pdf = BENCHMARK_PDF.resolve()
    if not pdf.is_file():
        return

    engine = PdfPlumberTableEngine()
    tables = engine.extract(str(pdf), 0)
    assert tables
    assert tables[0].rows >= 2
    assert tables[0].cols >= 2
