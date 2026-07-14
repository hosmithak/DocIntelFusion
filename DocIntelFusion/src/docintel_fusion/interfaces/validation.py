"""Semantic validation interface."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import ExtractionBlock, ValidationResult
from docintel_fusion.interfaces.base import StageResult


@runtime_checkable
class SemanticValidator(Protocol):
    """
    Cross-checks extracted entities against patterns and OCR confidence.

    Validates: phone numbers, emails, dates, currency, addresses, URLs, table rows.
    Inspired by evaluation harness strict-pairing logic.
    """

    stage_id: str
    model_id: str

    def validate_block(self, block: ExtractionBlock) -> list[ValidationResult]:
        ...

    def process(self, context: PipelineContext) -> StageResult:
        ...

    def supported_formats(self) -> list[str]:
        ...
