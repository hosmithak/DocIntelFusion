"""Tests for heuristic document classifier."""

from __future__ import annotations

from docintel_fusion.core.types import DocumentInput, DocumentType, ProcessingMode
from docintel_fusion.router.classifier import HeuristicDocumentClassifier


def test_classify_digital_pdf() -> None:
    clf = HeuristicDocumentClassifier()
    doc = DocumentInput(
        source_path="/tmp/report.pdf",
        mime_type="application/pdf",
        file_format="pdf",
        has_native_text=True,
        is_scanned=False,
    )
    result = clf.classify(doc)
    assert result.document_type == DocumentType.DIGITAL_PDF
    assert result.processing_mode == ProcessingMode.NATIVE_TEXT


def test_classify_scanned_image() -> None:
    clf = HeuristicDocumentClassifier()
    doc = DocumentInput(
        source_path="/tmp/scan.png",
        mime_type="image/png",
        file_format="png",
        is_scanned=True,
    )
    result = clf.classify(doc)
    assert result.document_type == DocumentType.IMAGE
    assert result.processing_mode == ProcessingMode.VISION_OCR


def test_classify_spreadsheet() -> None:
    clf = HeuristicDocumentClassifier()
    doc = DocumentInput(
        source_path="/tmp/data.xlsx",
        mime_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        file_format="xlsx",
    )
    result = clf.classify(doc)
    assert result.processing_mode == ProcessingMode.TABLE_HEAVY
