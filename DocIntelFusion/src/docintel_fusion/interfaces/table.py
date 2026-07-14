"""Table pipeline interface."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import LayoutRegion, PageAsset, TableStructure
from docintel_fusion.interfaces.base import StageResult


@runtime_checkable
class TablePipeline(Protocol):
    """
    End-to-end table recovery with ensemble support.

    Stages: detect → classify (wired/wireless/borderless) → cell detection →
    structure recovery → confidence merge.

    Inspired by: MinerU SLANet+/U-Net, Docling TableFormer, PaddleOCR SLANeXt +
    RT-DETR cell detection, Marker Donut-Swin.
    """

    stage_id: str
    model_id: str

    def detect_tables(self, page: PageAsset, regions: list[LayoutRegion]) -> list[LayoutRegion]:
        ...

    def recover_structure(
        self,
        page: PageAsset,
        table_region: LayoutRegion,
        *,
        ensemble: bool = True,
    ) -> TableStructure:
        ...

    def merge_ensemble(self, candidates: list[TableStructure]) -> TableStructure:
        ...

    def process(self, context: PipelineContext) -> StageResult:
        ...

    def supported_formats(self) -> list[str]:
        ...
