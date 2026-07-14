"""Pipeline-wide exceptions."""

from __future__ import annotations


class DocIntelError(Exception):
    """Base exception for DocIntel Fusion."""


class PipelineStageError(DocIntelError):
    """Raised when a pipeline stage fails."""

    def __init__(self, stage: str, message: str) -> None:
        self.stage = stage
        super().__init__(f"[{stage}] {message}")


class ModelNotFoundError(DocIntelError):
    """Raised when a requested model implementation is not registered."""

    def __init__(self, stage: str, model_id: str) -> None:
        self.stage = stage
        self.model_id = model_id
        super().__init__(f"No model '{model_id}' registered for stage '{stage}'")


class QualityGateRejectedError(PipelineStageError):
    """Raised when OCR output fails quality validation."""

    def __init__(self, reason: str) -> None:
        super().__init__("ocr_quality_gate", reason)
