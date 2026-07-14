"""Core types, context, registry, and exceptions."""

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.exceptions import (
    DocIntelError,
    ModelNotFoundError,
    PipelineStageError,
    QualityGateRejectedError,
)
from docintel_fusion.core.registry import ModelRegistry
from docintel_fusion.core.types import (
    BBox,
    Confidence,
    DocumentClassification,
    DocumentGraph,
    DocumentInput,
    DocumentType,
    ExtractionBlock,
    LayoutRegion,
    ModelProvenance,
    OutputFormat,
    PageAsset,
    PipelinePlan,
    PipelineRoute,
    ProcessingMode,
    TableCell,
    TableStructure,
    ValidationResult,
)

__all__ = [
    "BBox",
    "Confidence",
    "DocIntelError",
    "DocumentClassification",
    "DocumentGraph",
    "DocumentInput",
    "DocumentType",
    "ExtractionBlock",
    "LayoutRegion",
    "ModelNotFoundError",
    "ModelProvenance",
    "ModelRegistry",
    "OutputFormat",
    "PageAsset",
    "PipelineContext",
    "PipelinePlan",
    "PipelineRoute",
    "PipelineStageError",
    "ProcessingMode",
    "QualityGateRejectedError",
    "TableCell",
    "TableStructure",
    "ValidationResult",
]
