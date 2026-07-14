"""Formula recognition interface."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import ExtractionBlock, LayoutRegion, PageAsset
from docintel_fusion.interfaces.base import StageResult


@runtime_checkable
class FormulaRecognizer(Protocol):
    """
    Recognizes mathematical content as LaTeX or MathML.

    Inspired by: UniMERNet, PP-FormulaNet family.
    """

    stage_id: str
    model_id: str

    def recognize(self, page: PageAsset, region: LayoutRegion) -> ExtractionBlock:
        ...

    def process(self, context: PipelineContext) -> StageResult:
        ...

    def supported_formats(self) -> list[str]:
        ...
