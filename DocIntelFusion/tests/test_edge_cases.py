"""Edge-case input tests — mixed PDFs, CSV, scanned forms, images."""

from __future__ import annotations

from pathlib import Path

import pytest

from docintel_fusion.core.types import ProcessingMode
from docintel_fusion.pipelines.main_pipeline import FusionPipeline

DIGI_SIGN = Path("/home/hosmitha.kummari/Downloads/test files/Digi Sign Integration framework.pdf")
NPC_FORM = Path("/home/hosmitha.kummari/Downloads/all tests/NPC-Form2.pdf")
ARCH_DIAGRAM = Path("/home/hosmitha.kummari/Downloads/all tests/090 Darwinbox Architecture Diagram.pdf")
CSV_FILE = Path("/home/hosmitha.kummari/Downloads/Travel-Policy-Export.csv")
XLSX_FILE = Path("/home/hosmitha.kummari/Downloads/all tests/samplequestions11.xlsx")
PNG_FILE = Path("/home/hosmitha.kummari/Downloads/sample-1.png")


@pytest.fixture(scope="module")
def pipeline() -> FusionPipeline:
    return FusionPipeline.default()


def test_mixed_pdf_uses_hybrid_per_page_route(pipeline: FusionPipeline) -> None:
    if not DIGI_SIGN.is_file():
        return
    ctx = pipeline.run(str(DIGI_SIGN), output_dir="/tmp/edge_digi")
    assert ctx.route.mode == ProcessingMode.HYBRID_PER_PAGE
    assert ctx.route.skip_ocr is False
    assert len(ctx.blocks) >= 50


def test_scanned_form_gets_vision_ocr(pipeline: FusionPipeline) -> None:
    if not NPC_FORM.is_file():
        return
    ctx = pipeline.run(str(NPC_FORM), output_dir="/tmp/edge_npc")
    assert ctx.route.mode == ProcessingMode.VISION_OCR
    assert len(ctx.blocks) >= 5


def test_csv_extracts_as_table(pipeline: FusionPipeline) -> None:
    if not CSV_FILE.is_file():
        return
    ctx = pipeline.run(str(CSV_FILE), output_dir="/tmp/edge_csv")
    assert len(ctx.tables) >= 1
    table = ctx.tables[0]
    assert table.rows >= 10
    assert table.cols >= 5


def test_xlsx_extracts_table(pipeline: FusionPipeline) -> None:
    if not XLSX_FILE.is_file():
        return
    ctx = pipeline.run(str(XLSX_FILE), output_dir="/tmp/edge_xlsx")
    assert len(ctx.tables) >= 1


def test_image_file_vision_route(pipeline: FusionPipeline) -> None:
    if not PNG_FILE.is_file():
        return
    ctx = pipeline.run(str(PNG_FILE), output_dir="/tmp/edge_png")
    assert ctx.route.mode == ProcessingMode.VISION_OCR
    assert len(ctx.blocks) >= 1


def test_architecture_diagram_pdf(pipeline: FusionPipeline) -> None:
    if not ARCH_DIAGRAM.is_file():
        return
    ctx = pipeline.run(str(ARCH_DIAGRAM), output_dir="/tmp/edge_arch")
    assert ctx.route.skip_ocr is True
    assert len(ctx.blocks) >= 10
