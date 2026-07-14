"""OCR engine interface."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import ExtractionBlock, LayoutRegion, PageAsset
from docintel_fusion.interfaces.base import StageResult


@runtime_checkable
class OCREngine(Protocol):
    """
    Interchangeable OCR backend with optional ensemble mode.

    Primary: high-accuracy engine (PP-OCRv6 class).
    Fallback: multilingual engine (PP-OCRv5_server class).
    CPU fallback: RapidOCR class.
    Ensemble: retry with engine B when engine A confidence is low.
    """

    stage_id: str
    model_id: str

    def recognize_region(self, page: PageAsset, region: LayoutRegion) -> ExtractionBlock:
        ...

    def recognize_page(self, page: PageAsset) -> list[ExtractionBlock]:
        ...

    def process(self, context: PipelineContext) -> StageResult:
        ...

    def confidence_threshold(self) -> float:
        ...

    def supported_formats(self) -> list[str]:
        ...
