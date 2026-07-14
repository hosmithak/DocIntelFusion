"""Tests for per-page hybrid OCR routing."""

from __future__ import annotations

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import (
    BBox,
    Confidence,
    DocumentInput,
    LayoutRegion,
    PageAsset,
    PipelineRoute,
    ProcessingMode,
)
from docintel_fusion.models.ocr.ensemble import EnsembleOCREngine


def _context_with_pages(pages: list[PageAsset], regions: list[LayoutRegion]) -> PipelineContext:
    ctx = PipelineContext(
        input=DocumentInput(
            source_path="/tmp/test.pdf",
            mime_type="application/pdf",
            file_format="pdf",
            page_count=len(pages),
        )
    )
    ctx.pages = pages
    ctx.layout_regions = regions
    ctx.route = PipelineRoute(
        mode=ProcessingMode.FULL_PIPELINE,
        enabled_stages=["ocr"],
        skip_ocr=False,
    )
    return ctx


def test_hybrid_ocr_preserves_digital_layout_blocks() -> None:
    """Digital pages must keep paragraph blocks from reading_order, not whole-page dump."""
    page = PageAsset(page_index=0, width=612, height=792, native_text="Hello world", needs_ocr=False)
    region = LayoutRegion(
        label="text",
        bbox=BBox(x0=0, y0=100, x1=500, y1=120, page=0),
        confidence=Confidence(value=0.9),
        reading_order=0,
        text="First paragraph here.",
    )
    ctx = _context_with_pages([page], [region])
    ctx.blocks = [
        __import__("docintel_fusion.core.types", fromlist=["ExtractionBlock"]).ExtractionBlock(
            region_id=region.id,
            text="First paragraph here.",
            bbox=region.bbox,
            block_type="text",
            confidence=Confidence(value=0.94),
        )
    ]

    engine = EnsembleOCREngine()
    result = engine.process(ctx)

    assert result.success
    assert len(ctx.blocks) == 1
    assert ctx.blocks[0].text == "First paragraph here."
    assert ctx.artifacts.get("ocr_page_breakdown", {}).get("digital_pages") == 1


def test_hybrid_ocr_builds_blocks_from_regions_when_missing() -> None:
    page = PageAsset(page_index=0, width=612, height=792, native_text="Line one\nLine two", needs_ocr=False)
    region = LayoutRegion(
        label="text",
        bbox=BBox(x0=0, y0=50, x1=500, y1=70, page=0),
        confidence=Confidence(value=0.9),
        reading_order=0,
        text="Paragraph from layout.",
    )
    ctx = _context_with_pages([page], [region])

    engine = EnsembleOCREngine()
    engine.process(ctx)

    assert len(ctx.blocks) >= 1
    assert any("Paragraph from layout" in b.text for b in ctx.blocks)
