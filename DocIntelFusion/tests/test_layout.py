"""Layout detection tests."""

from __future__ import annotations

from pathlib import Path

from docintel_fusion.models.layout.pdfplumber_layout import PdfPlumberLayoutDetector

BENCHMARK_PDF = Path(__file__).resolve().parents[2] / ".." / "reports" / "benchmark" / "emergency_hotlines.pdf"


def test_layout_detects_regions() -> None:
    pdf = BENCHMARK_PDF.resolve()
    if not pdf.is_file():
        return

    detector = PdfPlumberLayoutDetector()
    regions = detector.detect_from_pdf(str(pdf), 0)
    assert len(regions) >= 5
    assert any(r.label == "table" for r in regions)
