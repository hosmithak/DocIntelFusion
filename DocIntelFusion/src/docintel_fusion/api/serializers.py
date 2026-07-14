"""Serialize pipeline context for API / frontend responses."""

from __future__ import annotations

import json
from typing import Any

from docintel_fusion.api.feature_matrix import build_feature_verification, build_stage_status
from docintel_fusion.core.context import PipelineContext
from docintel_fusion.export.content import content_list, heading_hierarchy
from docintel_fusion.export.formatters import MultiFormatExporter


def serialize_context(context: PipelineContext, *, filename: str | None = None) -> dict[str, Any]:
    exporter = MultiFormatExporter()
    markdown = exporter._to_markdown(context)
    if context.artifacts.get("canonical_markdown"):
        markdown = context.artifacts["canonical_markdown"]
    graph = exporter._to_graph(context)
    items = content_list(context)
    headings = heading_hierarchy(context)

    return {
        "source": filename or context.input.source_path,
        "mode": context.route.mode.value if context.route else None,
        "skip_ocr": context.route.skip_ocr if context.route else False,
        "summary": {
            "pages": context.input.page_count or len(context.pages),
            "blocks": len(context.blocks),
            "tables": len(context.tables),
            "figures": len(context.artifacts.get("figures", [])),
            "layout_regions": len(context.layout_regions),
            "validations_passed": sum(1 for v in context.validations if v.passed),
            "validations_total": len(context.validations),
            "columns": context.artifacts.get("column_count", 1),
        },
        "stages": build_stage_status(context),
        "feature_verification": build_feature_verification(context),
        "markdown": markdown,
        "json_export": json.loads(exporter._to_json(context)),
        "content_list": items,
        "heading_hierarchy": headings,
        "document_graph": graph.model_dump(),
        "blocks": [b.model_dump() for b in context.blocks],
        "tables": [t.model_dump() for t in context.tables],
        "figures": context.artifacts.get("figures", []),
        "validations": [v.model_dump() for v in context.validations[:100]],
        "layout_regions": [r.model_dump() for r in context.layout_regions[:200]],
        "classification": context.classification.model_dump() if context.classification else None,
        "route": context.route.model_dump() if context.route else None,
        "layout_type": context.artifacts.get("layout_type", "prose"),
        "identification": _build_identification(context),
        "stack_mode": bool(context.artifacts.get("stack_mode")),
        "pipeline_mode": "real_dl_stacks" if context.artifacts.get("stack_mode") else "heuristic",
        "stack_stages": context.artifacts.get("stack_stages", []),
        "stack_blueprint": context.artifacts.get("stack_blueprint", []),
        "stack_backends": context.artifacts.get("stack_backends", []),
        "primary_stack": context.artifacts.get("primary_stack"),
        "fast_path": context.artifacts.get("fast_path"),
        "mineru_classify": context.artifacts.get("mineru_classify"),
        "primary_text_source": context.artifacts.get("primary_text_source"),
        "markdown_has_table": context.artifacts.get("markdown_has_table", False),
    }


def _build_identification(context: PipelineContext) -> dict[str, Any]:
    """Clear document identification for frontend verification."""
    probe = context.artifacts.get("document_probe") or context.input.metadata or {}
    classification = context.classification
    route = context.route
    page_count = context.input.page_count or len(context.pages) or 0

    return {
        "content_origin": probe.get("content_origin") or context.artifacts.get("content_origin"),
        "document_type": probe.get("document_type") or (
            classification.document_type.value if classification else None
        ),
        "processing_mode": probe.get("processing_mode") or (
            route.mode.value if route else ("stack" if context.artifacts.get("stack_mode") else None)
        ),
        "pipeline_reason": probe.get("pipeline_reason") or (
            route.reason if route else (
                f"primary_text: {context.artifacts.get('primary_text_source')}"
                if context.artifacts.get("stack_mode") else None
            )
        ),
        "skip_ocr": probe.get("skip_ocr") if "skip_ocr" in probe else (
            route.skip_ocr if route else context.artifacts.get("content_origin") != "scanned_image"
        ),
        "layout_type": context.artifacts.get("layout_type"),
        "ocr_engine": probe.get("ocr_engine") or context.artifacts.get("ocr_engine"),
        "probe_confidence": probe.get("probe_confidence"),
        "page_breakdown": probe.get("page_breakdown", []),
        "pages_digital": probe.get("pages_digital", page_count if context.artifacts.get("content_origin") == "digital_text" else 0),
        "pages_scanned": probe.get("pages_scanned", page_count if context.artifacts.get("content_origin") == "scanned_image" else 0),
        "pages_needing_ocr": probe.get("pages_needing_ocr", 0),
        "pages_rasterized": page_count,
        "warnings": context.artifacts.get("warnings", []),
    }
