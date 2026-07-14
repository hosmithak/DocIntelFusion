"""Input loader interface."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import DocumentInput
from docintel_fusion.interfaces.base import StageResult


@runtime_checkable
class InputLoader(Protocol):
    """
    Loads raw files into normalized DocumentInput + PageAsset objects.

    Inspired by: Docling multi-format ingestion, Marker pdftext fast path.
    Supported formats: PDF, DOCX, PPTX, XLSX, CSV, TXT, PNG, JPEG, TIFF, WEBP, HEIC.
    """

    stage_id: str
    model_id: str

    def load(self, source_path: str) -> DocumentInput:
        ...

    def extract_pages(self, source_path: str) -> StageResult:
        ...

    def process(self, context: PipelineContext) -> StageResult:
        ...

    def supported_formats(self) -> list[str]:
        ...
