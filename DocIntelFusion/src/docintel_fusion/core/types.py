"""Shared domain types for the DocIntel Fusion pipeline."""

from __future__ import annotations

from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class DocumentType(str, Enum):
    """High-level document category used by the router."""

    DIGITAL_PDF = "digital_pdf"
    SCANNED_PDF = "scanned_pdf"
    MIXED_PDF = "mixed_pdf"
    IMAGE = "image"
    OFFICE = "office"
    SPREADSHEET = "spreadsheet"
    TEXT = "text"
    UNKNOWN = "unknown"


class ProcessingMode(str, Enum):
    """Execution path selected by the router."""

    NATIVE_TEXT = "native_text"
    VISION_OCR = "vision_ocr"
    HYBRID_PER_PAGE = "hybrid_per_page"
    TABLE_HEAVY = "table_heavy"
    FORM_LAYOUT = "form_layout"
    FORMULA = "formula"
    KEY_VALUE = "key_value"
    MULTI_COLUMN = "multi_column"
    FULL_PIPELINE = "full_pipeline"


class OutputFormat(str, Enum):
    MARKDOWN = "markdown"
    JSON = "json"
    HTML = "html"
    CSV = "csv"
    EXCEL = "excel"
    DOCUMENT_GRAPH = "document_graph"


class Confidence(BaseModel):
    """Normalized confidence score in [0, 1]."""

    value: float = Field(ge=0.0, le=1.0)
    label: str = "overall"

    def is_low(self, threshold: float = 0.65) -> bool:
        return self.value < threshold


class BBox(BaseModel):
    """Axis-aligned bounding box in page coordinates."""

    x0: float
    y0: float
    x1: float
    y1: float
    page: int = 0

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0

    @property
    def area(self) -> float:
        return max(0.0, self.width) * max(0.0, self.height)


class ModelProvenance(BaseModel):
    """Tracks which model produced an artifact."""

    model_id: str
    model_version: str = "unknown"
    stage: str
    backend: str = "torch"


class DocumentInput(BaseModel):
    """Normalized input descriptor after loading."""

    source_path: str
    mime_type: str
    file_format: str
    page_count: int = 1
    has_native_text: bool = False
    is_scanned: bool = False
    language_hint: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class PageAsset(BaseModel):
    """Single page ready for downstream stages."""

    page_index: int
    width: float | None = None
    height: float | None = None
    image_path: str | None = None
    native_text: str | None = None
    needs_ocr: bool = False
    rotation_degrees: int = 0


class LayoutRegion(BaseModel):
    """Detected region on a page."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    label: str
    bbox: BBox
    confidence: Confidence
    reading_order: int | None = None
    column_index: int | None = None
    text: str = ""
    provenance: ModelProvenance | None = None


class ExtractionBlock(BaseModel):
    """Text or structured content extracted from a region."""

    region_id: str | None = None
    text: str = ""
    bbox: BBox | None = None
    block_type: str = "text"
    confidence: Confidence = Field(default_factory=lambda: Confidence(value=0.0))
    provenance: ModelProvenance | None = None
    validation_score: float | None = None


class TableCell(BaseModel):
    row: int
    col: int
    row_span: int = 1
    col_span: int = 1
    text: str = ""
    bbox: BBox | None = None
    confidence: Confidence = Field(default_factory=lambda: Confidence(value=0.0))


class TableStructure(BaseModel):
    """Recovered table with optional ensemble metadata."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    page: int
    bbox: BBox
    rows: int
    cols: int
    cells: list[TableCell] = Field(default_factory=list)
    is_borderless: bool = False
    confidence: Confidence = Field(default_factory=lambda: Confidence(value=0.0))
    provenance: list[ModelProvenance] = Field(default_factory=list)


class ValidationResult(BaseModel):
    entity_type: str
    expected_pattern: str | None = None
    extracted_value: str
    passed: bool
    score: float = Field(ge=0.0, le=1.0)
    notes: str = ""


class DocumentGraph(BaseModel):
    """Node-edge document representation for RAG and enterprise workflows."""

    nodes: list[dict[str, Any]] = Field(default_factory=list)
    edges: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class DocumentClassification(BaseModel):
    """Output of the document classifier stage."""

    document_type: DocumentType
    processing_mode: ProcessingMode
    confidence: Confidence
    signals: dict[str, Any] = Field(default_factory=dict)


class PipelineRoute(BaseModel):
    """Ordered list of enabled stages for a document."""

    mode: ProcessingMode
    enabled_stages: list[str]
    skip_ocr: bool = False
    enable_vlm_fallback: bool = False
    enable_table_ensemble: bool = False
    enable_semantic_validation: bool = True
    reason: str = ""


class PipelinePlan(BaseModel):
    """Human-readable execution plan before inference."""

    input: DocumentInput
    classification: DocumentClassification
    route: PipelineRoute
    recommended_models: dict[str, str] = Field(default_factory=dict)
