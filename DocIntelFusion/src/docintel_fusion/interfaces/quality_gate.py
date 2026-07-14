"""OCR quality gate interface."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import ExtractionBlock
from docintel_fusion.interfaces.base import StageResult


@runtime_checkable
class OCRQualityGate(Protocol):
    """
    Validates OCR output before downstream stages.

    Inspired by: Marker DistilBERT ocr_error_detection.
    Rejects: low confidence, garbled text, duplicates, rotation errors, hallucinations.
    """

    stage_id: str
    model_id: str

    def validate(self, block: ExtractionBlock) -> tuple[bool, str]:
        ...

    def process(self, context: PipelineContext) -> StageResult:
        ...

    def supported_formats(self) -> list[str]:
        ...
