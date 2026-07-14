"""Mutable state passed through the pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from docintel_fusion.core.types import (
    DocumentClassification,
    DocumentGraph,
    DocumentInput,
    ExtractionBlock,
    LayoutRegion,
    PageAsset,
    PipelinePlan,
    PipelineRoute,
    TableStructure,
    ValidationResult,
)


@dataclass
class PipelineContext:
    """Shared execution context — each stage reads and writes relevant fields."""

    input: DocumentInput
    pages: list[PageAsset] = field(default_factory=list)
    classification: DocumentClassification | None = None
    route: PipelineRoute | None = None
    plan: PipelinePlan | None = None
    layout_regions: list[LayoutRegion] = field(default_factory=list)
    blocks: list[ExtractionBlock] = field(default_factory=list)
    tables: list[TableStructure] = field(default_factory=list)
    validations: list[ValidationResult] = field(default_factory=list)
    document_graph: DocumentGraph | None = None
    artifacts: dict[str, Any] = field(default_factory=dict)
    metrics: dict[str, float] = field(default_factory=dict)

    def add_metric(self, name: str, value: float) -> None:
        self.metrics[name] = value
