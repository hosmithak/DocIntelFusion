"""Pipeline router interface."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import DocumentClassification, PipelinePlan, PipelineRoute
from docintel_fusion.interfaces.base import StageResult


@runtime_checkable
class PipelineRouter(Protocol):
    """
    Selects processing mode and enabled stages.

    Inspired by: MinerU hybrid router (digital vs vision), Marker pdftext bypass.
    """

    stage_id: str
    model_id: str

    def route(self, classification: DocumentClassification) -> PipelineRoute:
        ...

    def build_plan(self, context: PipelineContext) -> PipelinePlan:
        ...

    def process(self, context: PipelineContext) -> StageResult:
        ...

    def supported_formats(self) -> list[str]:
        ...
