"""Build identification / probe metadata for real DL stack mode."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from docintel_fusion.core.context import PipelineContext

_IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tiff", ".tif", ".webp"}
_OFFICE_EXT = {".docx", ".pptx", ".xlsx", ".xls", ".csv", ".html", ".md"}


def _infer_document_type(ctx: PipelineContext, ext: str) -> str:
    if ext in {".xlsx", ".xls", ".csv"}:
        return "spreadsheet"
    if ext in {".docx", ".pptx"}:
        return "office_document"
    if ext in _IMAGE_EXT:
        return "image_document"
    if len(ctx.tables) >= 2:
        return "tabular"
    if ctx.tables:
        return "prose_with_tables"
    return "prose"


def build_stack_probe(
    ctx: PipelineContext,
    *,
    classify: str | None,
    ext: str,
    primary_framework: str,
) -> dict[str, Any]:
    """Populate ctx.artifacts document_probe for Identification tab."""
    page_count = ctx.input.page_count or 1
    ext = ext.lower()

    if ext in _IMAGE_EXT:
        content_origin = "image_file"
        pages_digital = 0
        pages_scanned = page_count
        pages_needing_ocr = page_count
        skip_ocr = False
        ocr_engine = primary_framework
    elif ext in _OFFICE_EXT:
        content_origin = "office_native"
        pages_digital = page_count
        pages_scanned = 0
        pages_needing_ocr = 0
        skip_ocr = True
        ocr_engine = "docling"
    elif classify == "ocr":
        content_origin = "scanned_image"
        pages_digital = 0
        pages_scanned = page_count
        pages_needing_ocr = page_count
        skip_ocr = False
        ocr_engine = primary_framework if primary_framework != "marker" else "mineru"
    elif classify in {"txt", "pdftext"}:
        content_origin = "digital_text"
        pages_digital = page_count
        pages_scanned = 0
        pages_needing_ocr = 0
        skip_ocr = True
        ocr_engine = "native_pdf" if primary_framework == "native_pdf" else primary_framework
    else:
        content_origin = "mixed"
        pages_digital = max(0, page_count - 1)
        pages_scanned = min(1, page_count)
        pages_needing_ocr = pages_scanned
        skip_ocr = pages_scanned == 0
        ocr_engine = primary_framework

    page_breakdown = [
        {
            "page": i + 1,
            "type": "digital" if content_origin == "digital_text" else (
                "scanned" if content_origin in {"scanned_image", "image_file"} else "mixed"
            ),
            "text_chars": 0,
            "images": 0,
            "needs_ocr": content_origin in {"scanned_image", "image_file"},
        }
        for i in range(page_count)
    ]
    native_breakdown = (ctx.artifacts.get("native_page_breakdown") or [])
    if native_breakdown:
        page_breakdown = native_breakdown
        pages_digital = sum(1 for p in native_breakdown if not p.get("needs_ocr"))
        pages_scanned = sum(1 for p in native_breakdown if p.get("needs_ocr"))
        pages_needing_ocr = pages_scanned
        if pages_digital and pages_scanned:
            content_origin = "mixed"
            skip_ocr = pages_scanned == 0
        elif pages_scanned:
            content_origin = "scanned_image"
            skip_ocr = False
        else:
            content_origin = "digital_text"
            skip_ocr = True

    fast_path = ctx.artifacts.get("fast_path")
    primary_stack = ctx.artifacts.get("primary_stack") or primary_framework
    if classify == "ocr" and primary_stack == "mineru_pipeline":
        pipeline_reason = "Scanned PDF → MinerU PP-OCR pipeline (classify=ocr)"
        ocr_engine = "mineru_pipeline"
    elif classify == "ocr":
        pipeline_reason = f"MinerU hybrid OCR (classify=ocr) via {primary_stack}"
    elif fast_path == "native_pdftext":
        pipeline_reason = f"Digital PDF native text (pdfplumber) — OCR skipped, {len(ctx.tables)} validated table(s)"
    elif ext in _OFFICE_EXT:
        pipeline_reason = f"Docling multi-format loader ({ext.lstrip('.')})"
    elif ext in _IMAGE_EXT:
        pipeline_reason = f"Vision OCR via {primary_stack} (image input)"
    else:
        pipeline_reason = f"primary_text: {primary_framework}, stack: {primary_stack}"

    probe: dict[str, Any] = {
        "content_origin": content_origin,
        "document_type": _infer_document_type(ctx, ext),
        "processing_mode": "stack",
        "pipeline_reason": pipeline_reason,
        "skip_ocr": skip_ocr,
        "ocr_engine": ocr_engine,
        "probe_confidence": 0.92 if classify else 0.85,
        "page_breakdown": page_breakdown,
        "pages_digital": pages_digital,
        "pages_scanned": pages_scanned,
        "pages_needing_ocr": pages_needing_ocr,
        "mineru_classify": classify,
    }
    ctx.artifacts["document_probe"] = probe
    ctx.artifacts["content_origin"] = content_origin
    ctx.artifacts["ocr_engine"] = ocr_engine
    return probe
