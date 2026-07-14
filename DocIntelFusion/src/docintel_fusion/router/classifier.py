"""Heuristic document classifier with MinerU-style hybrid probing."""

from __future__ import annotations

from pathlib import Path

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import (
    Confidence,
    DocumentClassification,
    DocumentInput,
    DocumentType,
    ProcessingMode,
)
from docintel_fusion.interfaces.base import StageResult
from docintel_fusion.models.loader.document_probe import ContentOrigin, probe_document

_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tiff", ".tif", ".webp", ".heic", ".bmp"}
_OFFICE_EXTENSIONS = {".docx", ".pptx", ".odt"}
_SPREADSHEET_EXTENSIONS = {".xlsx", ".xls", ".csv"}
_TEXT_EXTENSIONS = {".txt", ".md", ".rtf"}

_ORIGIN_TO_TYPE: dict[ContentOrigin, DocumentType] = {
    ContentOrigin.DIGITAL_TEXT: DocumentType.DIGITAL_PDF,
    ContentOrigin.SCANNED_IMAGE: DocumentType.SCANNED_PDF,
    ContentOrigin.MIXED: DocumentType.MIXED_PDF,
    ContentOrigin.IMAGE_FILE: DocumentType.IMAGE,
    ContentOrigin.OFFICE_NATIVE: DocumentType.OFFICE,
    ContentOrigin.TEXT_FILE: DocumentType.TEXT,
}

_ORIGIN_TO_MODE: dict[ContentOrigin, ProcessingMode] = {
    ContentOrigin.DIGITAL_TEXT: ProcessingMode.NATIVE_TEXT,
    ContentOrigin.SCANNED_IMAGE: ProcessingMode.VISION_OCR,
    ContentOrigin.MIXED: ProcessingMode.HYBRID_PER_PAGE,
    ContentOrigin.IMAGE_FILE: ProcessingMode.VISION_OCR,
    ContentOrigin.OFFICE_NATIVE: ProcessingMode.FULL_PIPELINE,
    ContentOrigin.TEXT_FILE: ProcessingMode.NATIVE_TEXT,
}


class HeuristicDocumentClassifier:
    """Hybrid classifier — digital fast path vs vision OCR for scans/images."""

    stage_id = "document_classifier"
    model_id = "hybrid-probe-classifier-v1"

    def classify(self, document: DocumentInput) -> DocumentClassification:
        path = Path(document.source_path)
        if path.is_file():
            probe = probe_document(path)
        else:
            probe = self._probe_from_input(document)

        signals = probe.to_metadata()
        signals["extension"] = Path(document.source_path).suffix.lower()

        doc_type = _ORIGIN_TO_TYPE.get(probe.content_origin, DocumentType.UNKNOWN)
        mode = _ORIGIN_TO_MODE.get(probe.content_origin, ProcessingMode.FULL_PIPELINE)

        if probe.content_origin == ContentOrigin.OFFICE_NATIVE and Path(document.source_path).suffix.lower() in _SPREADSHEET_EXTENSIONS:
            doc_type = DocumentType.SPREADSHEET
            mode = ProcessingMode.TABLE_HEAVY

        return DocumentClassification(
            document_type=doc_type,
            processing_mode=mode,
            confidence=Confidence(value=probe.confidence, label=probe.content_origin.value),
            signals=signals,
        )

    def _probe_from_input(self, document: DocumentInput) -> "DocumentProbe":
        """Fallback when probing a non-existent path (tests)."""
        from docintel_fusion.models.loader.document_probe import ContentOrigin, DocumentProbe, PageProbe, PageContentType

        ext = Path(document.source_path).suffix.lower()
        if ext in _SPREADSHEET_EXTENSIONS:
            return DocumentProbe(
                source_path=document.source_path,
                file_format=document.file_format,
                content_origin=ContentOrigin.OFFICE_NATIVE,
                document_type="spreadsheet",
                has_native_text=True,
                is_scanned=False,
                pages=[PageProbe(0, PageContentType.DIGITAL, 100, 10, 0, False)],
            )
        if ext in _IMAGE_EXTENSIONS:
            origin = ContentOrigin.IMAGE_FILE
            doc_type = "image"
            mode_type = DocumentType.IMAGE
        elif document.is_scanned:
            origin = ContentOrigin.SCANNED_IMAGE
            doc_type = "scanned_pdf"
            mode_type = DocumentType.SCANNED_PDF
        elif document.has_native_text:
            origin = ContentOrigin.DIGITAL_TEXT
            doc_type = "digital_pdf"
            mode_type = DocumentType.DIGITAL_PDF
        else:
            origin = ContentOrigin.DIGITAL_TEXT
            doc_type = "unknown"
            mode_type = DocumentType.UNKNOWN

        return DocumentProbe(
            source_path=document.source_path,
            file_format=document.file_format,
            content_origin=origin,
            document_type=doc_type,
            has_native_text=document.has_native_text,
            is_scanned=document.is_scanned,
            pages=[PageProbe(0, PageContentType.DIGITAL, 100, 10, 0, document.is_scanned)],
        )

    def process(self, context: PipelineContext) -> StageResult:
        classification = self.classify(context.input)
        context.classification = classification
        context.artifacts["document_probe"] = classification.signals
        context.artifacts["content_origin"] = classification.signals.get("content_origin", "unknown")
        return StageResult(
            success=True,
            message=f"Identified: {classification.signals.get('content_origin')} → {classification.processing_mode.value}",
            metadata=classification.signals,
        )

    def supported_formats(self) -> list[str]:
        return ["*"]
