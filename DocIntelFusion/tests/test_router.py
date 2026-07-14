"""Tests for intelligent pipeline router."""

from __future__ import annotations

from docintel_fusion.core.types import (
    Confidence,
    DocumentClassification,
    DocumentInput,
    DocumentType,
    ProcessingMode,
)
from docintel_fusion.router.pipeline_router import IntelligentPipelineRouter


def _classification(mode: ProcessingMode, **signals: object) -> DocumentClassification:
    return DocumentClassification(
        document_type=DocumentType.DIGITAL_PDF,
        processing_mode=mode,
        confidence=Confidence(value=0.9),
        signals=signals,
    )


def test_native_text_route_skips_ocr() -> None:
    router = IntelligentPipelineRouter()
    route = router.route(_classification(ProcessingMode.NATIVE_TEXT))
    assert route.skip_ocr is True
    assert "ocr" not in route.enabled_stages
    assert "layout_detection" in route.enabled_stages
    assert "table_structure" in route.enabled_stages
    assert route.enable_table_ensemble is True


def test_table_heavy_enables_ensemble() -> None:
    router = IntelligentPipelineRouter()
    route = router.route(_classification(ProcessingMode.TABLE_HEAVY))
    assert route.enable_table_ensemble is True
    assert "table_structure" in route.enabled_stages


def test_vision_ocr_enables_vlm() -> None:
    router = IntelligentPipelineRouter()
    route = router.route(_classification(ProcessingMode.VISION_OCR))
    assert route.enable_vlm_fallback is True
