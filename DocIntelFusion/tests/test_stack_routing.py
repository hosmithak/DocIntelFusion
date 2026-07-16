"""Tests for geometry-based table helpers."""

from __future__ import annotations

from pathlib import Path

from docintel_fusion.backends.base import AdapterResult
from docintel_fusion.backends.fusion_stack import (
    _has_structured_tables,
    _markdown_has_table,
    _needs_column_fallback,
    _needs_docling_pass,
    _needs_paddle_refine,
    _needs_surya_escalation,
)
from docintel_fusion.backends.pdf_geometry import normalize_table_rows, table_quality_score
from docintel_fusion.backends.runtime import mineru_primary_for_scanned
from docintel_fusion.backends.native_pdf import extract_native_pdf, probe_digital_pdf
from docintel_fusion.backends.stack_finalize import _markdown_quality_score, finalize_stack_context
from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import DocumentInput
from docintel_fusion.backends.stack_finalize import _tables_from_markdown_pipes


def _result(**kwargs) -> AdapterResult:
    return AdapterResult(framework=kwargs.pop("framework", "marker"), success=True, **kwargs)


def test_digital_marker_with_table_skips_docling() -> None:
    primary = _result(
        framework="marker",
        markdown="| A | B |\n|---|---|\n| 1 | 2 |",
        tables=[],
    )
    assert _markdown_has_table(primary)
    assert not _needs_docling_pass(primary, is_digital=True, is_scanned=False)


_VALID_TABLE_ROWS = [
    ["Type", "Amount"],
    ["Death of Employee", "Php150,000"],
    ["Death of Spouse", "Php30,000"],
    ["Death of Child", "Php20,000"],
]


def test_native_pdf_with_tables_skips_docling() -> None:
    primary = _result(
        framework="native_pdf",
        markdown="page text",
        tables=[{"rows": _VALID_TABLE_ROWS}],
    )
    assert _has_structured_tables(primary)
    assert not _needs_docling_pass(primary, is_digital=True, is_scanned=False)


def test_scanned_mineru_with_structured_tables_skips_supplements() -> None:
    primary = _result(
        framework="mineru",
        markdown="long " * 50,
        tables=[{"rows": _VALID_TABLE_ROWS}],
    )
    assert _has_structured_tables(primary)
    assert not _needs_docling_pass(primary, is_digital=False, is_scanned=True)
    assert not _needs_paddle_refine(primary, is_digital=False)
    assert not _needs_surya_escalation(primary, force_full=False)


def test_weak_primary_triggers_surya() -> None:
    primary = _result(framework="marker", markdown="short", blocks=[], tables=[])
    assert _needs_surya_escalation(primary, force_full=False)


def test_mineru_not_primary_on_cpu() -> None:
    assert not mineru_primary_for_scanned(effort="standard", has_gpu=False)
    assert not mineru_primary_for_scanned(effort="accurate", has_gpu=False)
    assert mineru_primary_for_scanned(effort="standard", has_gpu=True)


def test_markdown_pipe_tables_parsed() -> None:
    md = (
        "| Type | Amount |\n|---|---|\n"
        "| Death of Employee | Php150,000 |\n"
        "| Death of Spouse | Php30,000 |\n"
        "| Death of Child | Php20,000 |"
    )
    tables = _tables_from_markdown_pipes(md, framework="marker")
    assert len(tables) == 1
    assert tables[0].rows == 4
    assert tables[0].cols == 2


def test_column_fallback_wide_dense_table() -> None:
    rows = [[f"c{r}{c}" for c in range(5)] for r in range(10)]
    primary = _result(tables=[{"rows": rows, "html": ""}])
    assert _needs_column_fallback(primary, [])


def test_geometry_table_quality_prefers_typed_rows() -> None:
    good = normalize_table_rows([["A", "B"], ["1", "80%"], ["2", "85%"], ["3", "90%"], ["4", "95%"]])
    bad = normalize_table_rows([["big blob\nmany\nlines\nof\ntext"]])
    assert table_quality_score(good) > table_quality_score(bad)


BPI = Path(
    "/home/hosmitha.kummari/Downloads/1336087849692410044874b3_91428446_1763971076_2023 BPI Benefits Summary - AM-AVP.pdf"
)


def test_native_markdown_side_headings_score_above_flat_prose() -> None:
    native = _result(
        framework="native_pdf",
        markdown="## Page 3\n\n# Title\n\n### Clothing Allowance\n\n- bullet\n\n### Funeral Assistance\n\n- bullet",
        tables=[{"rows": _VALID_TABLE_ROWS}],
    )
    docling = _result(
        framework="docling",
        markdown="Allowances and Others. Clothing Allowance eligible upon regularization. " * 8,
        tables=[],
    )
    assert native.markdown.count("\n### ") > docling.markdown.count("\n### ")
    assert native.markdown.count("\n### ") >= 2


def test_finalize_keeps_native_side_heading_blocks() -> None:
    if not BPI.is_file():
        return
    native = extract_native_pdf(BPI)
    assert native and native.success
    docling = _result(
        framework="docling",
        markdown="flat prose without headings\n" * 200,
        tables=[],
    )
    ctx = PipelineContext(
        input=DocumentInput(
            source_path=str(BPI),
            mime_type="application/pdf",
            file_format="pdf",
            page_count=1,
        )
    )
    finalize_stack_context(ctx, native, [docling], classify="txt", ext=".pdf")
    page3 = [b for b in ctx.blocks if b.bbox.page == 2]
    headings = [b.text for b in page3 if b.block_type == "side_heading"]
    assert "Clothing Allowance" in headings
    assert "Funeral Assistance" in headings
    assert ctx.artifacts.get("primary_text_source") == "native_pdf"


def test_probe_digital_pdf_detects_bpi_text_layer() -> None:
    if not BPI.is_file():
        return
    assert probe_digital_pdf(BPI)
