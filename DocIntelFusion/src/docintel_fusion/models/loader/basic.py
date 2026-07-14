"""Minimal input loader for Phase 3 — metadata only, no ML deps."""

from __future__ import annotations

import mimetypes
from pathlib import Path

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import DocumentInput, PageAsset
from docintel_fusion.interfaces.base import StageResult

_PDF_LIKE = {".pdf"}


class BasicInputLoader:
    """
    Phase 3 loader: file metadata + page stubs.

    Phase 4+ will add real PDF text-layer probing, DOCX/PPTX parsing, image decoding.
    """

    stage_id = "input_loader"
    model_id = "basic-loader-v1"

    SUPPORTED = [
        ".pdf", ".docx", ".pptx", ".xlsx", ".xls", ".csv", ".txt",
        ".png", ".jpg", ".jpeg", ".tiff", ".tif", ".webp", ".heic",
    ]

    def load(self, source_path: str) -> DocumentInput:
        path = Path(source_path)
        if not path.is_file():
            raise FileNotFoundError(source_path)

        mime, _ = mimetypes.guess_type(path.name)
        ext = path.suffix.lower()

        has_native_text = ext in _PDF_LIKE or ext in {".docx", ".pptx", ".xlsx", ".txt", ".csv"}
        is_scanned = ext in {".png", ".jpg", ".jpeg", ".tiff", ".tif", ".webp", ".heic"}

        return DocumentInput(
            source_path=str(path.resolve()),
            mime_type=mime or "application/octet-stream",
            file_format=ext.lstrip("."),
            page_count=1,
            has_native_text=has_native_text,
            is_scanned=is_scanned,
            metadata={"size_bytes": path.stat().st_size},
        )

    def extract_pages(self, source_path: str) -> list[PageAsset]:
        doc = self.load(source_path)
        return [
            PageAsset(
                page_index=i,
                native_text="[native text placeholder]" if doc.has_native_text else None,
            )
            for i in range(doc.page_count)
        ]

    def process(self, context: PipelineContext) -> StageResult:
        context.pages = self.extract_pages(context.input.source_path)
        return StageResult(success=True, message=f"Loaded {len(context.pages)} page(s)")

    def supported_formats(self) -> list[str]:
        return self.SUPPORTED
