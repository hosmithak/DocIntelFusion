"""Document classifier interface."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import DocumentClassification, DocumentInput
from docintel_fusion.interfaces.base import StageResult


@runtime_checkable
class DocumentClassifier(Protocol):
    """
    Classifies document type, scan quality, language, and content profile.

    Determines: native text vs scanned, mixed pages, table-heavy, form, invoice, etc.
    """

    stage_id: str
    model_id: str

    def classify(self, document: DocumentInput) -> DocumentClassification:
        ...

    def process(self, context: PipelineContext) -> StageResult:
        ...

    def supported_formats(self) -> list[str]:
        ...
