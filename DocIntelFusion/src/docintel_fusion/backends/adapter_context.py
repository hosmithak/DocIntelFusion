"""Fuse outputs from real framework stacks into PipelineContext."""

from __future__ import annotations

from docintel_fusion.backends.base import AdapterResult
from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import (
    BBox,
    Confidence,
    ExtractionBlock,
    ModelProvenance,
    TableCell,
    TableStructure,
)


def _bbox_from_raw(raw: list | tuple, page: int = 0) -> BBox:
    if not raw or len(raw) < 4:
        return BBox(x0=0, y0=0, x1=100, y1=20, page=page)
    return BBox(x0=float(raw[0]), y0=float(raw[1]), x1=float(raw[2]), y1=float(raw[3]), page=page)


def adapter_to_context(
    ctx: PipelineContext,
    result: AdapterResult,
    *,
    stage: str,
    include_blocks: bool = True,
) -> None:
    """Merge a backend AdapterResult into pipeline context."""
    prov = ModelProvenance(model_id=f"{result.framework}-stack", stage=stage, backend=result.framework)

    if include_blocks:
        for block in result.blocks:
            text = (block.get("text") or "").strip()
            if not text:
                continue
            page = int(block.get("page", 0))
            bbox_raw = block.get("bbox")
            bbox = _bbox_from_raw(bbox_raw, page) if bbox_raw else BBox(x0=0, y0=0, x1=600, y1=20, page=page)
            conf = float(block.get("confidence", 0.9))
            ctx.blocks.append(
                ExtractionBlock(
                    text=text,
                    bbox=bbox,
                    block_type=block.get("block_type") or block.get("label", "text"),
                    confidence=Confidence(value=min(1.0, conf)),
                    provenance=prov,
                )
            )

    for table in result.tables:
        rows_data = table.get("rows") or []
        if rows_data:
            cols = max(len(r) for r in rows_data)
            cells: list[TableCell] = []
            for r, row in enumerate(rows_data):
                for c, val in enumerate(row):
                    cells.append(TableCell(row=r, col=c, text=str(val), confidence=Confidence(value=0.9)))
            ctx.tables.append(
                TableStructure(
                    page=int(table.get("page", 0)),
                    bbox=_bbox_from_raw(table.get("bbox", []), int(table.get("page", 0))),
                    rows=len(rows_data),
                    cols=cols,
                    cells=cells,
                    confidence=Confidence(value=0.9, label=result.framework),
                    provenance=[prov],
                )
            )
        elif table.get("html"):
            ctx.artifacts.setdefault("table_html", []).append({
                "page": table.get("page", 0),
                "html": table["html"],
                "source": result.framework,
            })

    if result.figures:
        existing = ctx.artifacts.get("figures", [])
        existing.extend(result.figures)
        ctx.artifacts["figures"] = existing

    if result.content_list:
        ctx.artifacts["content_list"] = result.content_list

    if result.document_graph:
        ctx.artifacts["document_graph_raw"] = result.document_graph

    if result.markdown:
        ctx.artifacts["markdown_stack"] = result.markdown

    ctx.artifacts.setdefault("stack_backends", []).append({
        "framework": result.framework,
        "stage": stage,
        "success": result.success,
        "error": result.error,
        "classify": result.classify,
    })


def merge_adapter_results(primary: AdapterResult, *supplements: AdapterResult) -> AdapterResult:
    """Merge supplement tables/figures into primary — never merge supplement text blocks."""
    merged = AdapterResult(
        framework=primary.framework,
        success=primary.success,
        markdown=primary.markdown,
        blocks=list(primary.blocks),
        tables=list(primary.tables),
        figures=list(primary.figures),
        content_list=list(primary.content_list),
        document_graph=primary.document_graph,
        classify=primary.classify,
        raw=dict(primary.raw),
    )
    for sup in supplements:
        if not sup.success:
            continue
        merged.tables.extend(sup.tables)
        merged.figures.extend(sup.figures)
        if sup.document_graph and not merged.document_graph:
            merged.document_graph = sup.document_graph
        if sup.content_list:
            merged.content_list.extend(sup.content_list)
        merged.raw[sup.framework] = sup.raw
    return merged
