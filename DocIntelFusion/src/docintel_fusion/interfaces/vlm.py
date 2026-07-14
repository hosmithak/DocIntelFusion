"""Conditional VLM fallback interface."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import ExtractionBlock, LayoutRegion, PageAsset
from docintel_fusion.interfaces.base import StageResult


@runtime_checkable
class VLMResolver(Protocol):
    """
    Invoked only when OCR/layout/table confidence is low.

    Inspired by: MinerU2.5-Pro VLM, surya-ocr-2 prompt mode.
    NOT used as primary parser — reduces GPU cost.
    """

    stage_id: str
    model_id: str

    def should_invoke(self, context: PipelineContext) -> bool:
        ...

    def resolve_region(self, page: PageAsset, region: LayoutRegion) -> ExtractionBlock:
        ...

    def process(self, context: PipelineContext) -> StageResult:
        ...

    def supported_formats(self) -> list[str]:
        ...
