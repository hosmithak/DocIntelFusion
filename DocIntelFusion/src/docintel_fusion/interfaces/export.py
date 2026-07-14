"""Output exporter interface."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import OutputFormat
from docintel_fusion.interfaces.base import StageResult


@runtime_checkable
class OutputExporter(Protocol):
    """
    Serializes pipeline context to requested formats.

    Outputs: Markdown, JSON, HTML, CSV, Excel, Document Graph.
    Every object includes page, bbox, confidence, source model, validation score.
    """

    stage_id: str
    model_id: str

    def export(self, context: PipelineContext, output_dir: Path, formats: list[OutputFormat]) -> StageResult:
        ...

    def process(self, context: PipelineContext) -> StageResult:
        ...

    def supported_formats(self) -> list[str]:
        ...
