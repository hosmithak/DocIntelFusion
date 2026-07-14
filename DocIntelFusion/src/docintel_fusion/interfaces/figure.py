"""Figure and chart understanding interface."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import ExtractionBlock, LayoutRegion, PageAsset
from docintel_fusion.interfaces.base import StageResult


@runtime_checkable
class FigureExtractor(Protocol):
    """
    Extracts figures, charts, images, captions, and bounding boxes.

    Future: optional VLM captioning (SmolDocling / Granite-Docling class).
    """

    stage_id: str
    model_id: str

    def extract(self, page: PageAsset, region: LayoutRegion) -> ExtractionBlock:
        ...

    def process(self, context: PipelineContext) -> StageResult:
        ...

    def supported_formats(self) -> list[str]:
        ...
