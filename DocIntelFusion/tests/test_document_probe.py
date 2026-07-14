"""Document probe tests — digital vs scanned vs image vs mixed."""

from __future__ import annotations

from pathlib import Path

from docintel_fusion.models.loader.document_probe import ContentOrigin, probe_document, probe_image

BENCHMARK_PDF = Path(__file__).resolve().parents[2] / ".." / "reports" / "benchmark" / "emergency_hotlines.pdf"


def test_digital_pdf_identified() -> None:
    pdf = BENCHMARK_PDF.resolve()
    if not pdf.is_file():
        return
    probe = probe_document(pdf)
    assert probe.content_origin == ContentOrigin.DIGITAL_TEXT
    assert probe.has_native_text is True
    assert probe.is_scanned is False
    assert probe.page_count >= 1
    assert all(not p.needs_ocr for p in probe.pages)


def test_image_file_identified() -> None:
    # Synthetic probe via extension logic
    probe = probe_image(Path("/tmp/test_scan.png"))
    assert probe.content_origin == ContentOrigin.IMAGE_FILE
    assert probe.is_scanned is True
    assert probe.pages[0].needs_ocr is True


def test_probe_metadata_has_page_breakdown() -> None:
    pdf = BENCHMARK_PDF.resolve()
    if not pdf.is_file():
        return
    meta = probe_document(pdf).to_metadata()
    assert "page_breakdown" in meta
    assert "content_origin" in meta
    assert meta["pages_digital"] >= 1
