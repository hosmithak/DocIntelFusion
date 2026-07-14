"""Layout detection interface."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import LayoutRegion, PageAsset
from docintel_fusion.interfaces.base import StageResult


@runtime_checkable
class LayoutDetector(Protocol):
    """
    Detects page regions: text, table, figure, header, footer, caption, etc.

    Default recommendation (from evaluation): RT-DETR family with integrated
    reading-order head (PP-DocLayoutV2 class). Pluggable alternatives:
    docling-layout-heron, layout-egret, Surya layout checkpoint.
    """

    stage_id: str
    model_id: str

    def detect(self, page: PageAsset) -> list[LayoutRegion]:
        ...

    def process(self, context: PipelineContext) -> StageResult:
        ...

    def supported_formats(self) -> list[str]:
        ...
