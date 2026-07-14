"""Reading order recovery interface."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import LayoutRegion
from docintel_fusion.interfaces.base import StageResult


@runtime_checkable
class ReadingOrderRecoverer(Protocol):
    """
    Orders regions for human reading sequence.

    Handles: multi-column, headers, footers, sidebars, captions, tables, figures.
    Inspired by: PP-DocLayoutV2 reading-order head, Docling reading_order_rb,
    Surya column-split mode for government forms.
    """

    stage_id: str
    model_id: str

    def recover(self, regions: list[LayoutRegion], column_count: int | None = None) -> list[LayoutRegion]:
        ...

    def process(self, context: PipelineContext) -> StageResult:
        ...

    def supported_formats(self) -> list[str]:
        ...
