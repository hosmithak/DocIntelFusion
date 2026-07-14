"""Shared content serialization helpers."""

from __future__ import annotations

from typing import Any

from docintel_fusion.core.context import PipelineContext


def content_list(context: PipelineContext) -> list[dict[str, Any]]:
    """MinerU-style structured content list."""
    items: list[dict[str, Any]] = []
    for block in context.blocks:
        if not block.text.strip():
            continue
        items.append({
            "type": block.block_type,
            "text": block.text,
            "bbox": block.bbox.model_dump() if block.bbox else None,
            "confidence": block.confidence.value,
        })
    for table in context.tables:
        grid: dict[tuple[int, int], str] = {}
        for cell in table.cells:
            grid[(cell.row, cell.col)] = cell.text
        if not grid:
            continue
        max_row = max(r for r, _ in grid)
        max_col = max(c for _, c in grid)
        rows = [
            [grid.get((r, c), "") for c in range(max_col + 1)]
            for r in range(max_row + 1)
        ]
        items.append({
            "type": "table",
            "page": table.page,
            "rows": table.rows,
            "cols": table.cols,
            "cells": rows,
            "confidence": table.confidence.value,
        })
    return items


def heading_hierarchy(context: PipelineContext) -> list[dict[str, Any]]:
    """Docling-style heading tree from title/header blocks."""
    headings: list[dict[str, Any]] = []
    for block in context.blocks:
        if block.block_type in {"title", "header"} and block.text.strip():
            headings.append({
                "level": 1 if block.block_type == "title" else 2,
                "text": block.text.strip(),
                "bbox": block.bbox.model_dump() if block.bbox else None,
            })
    return headings
