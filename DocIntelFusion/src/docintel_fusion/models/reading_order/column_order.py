"""Multi-column reading order recovery."""

from __future__ import annotations

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import Confidence, ExtractionBlock, LayoutRegion, ModelProvenance
from docintel_fusion.interfaces.base import StageResult


class ColumnReadingOrderRecoverer:
    """
    Reorders layout regions for human reading sequence.

    Handles multi-column pages by sorting: column left-to-right, then top-to-bottom.
    Inspired by PP-DocLayoutV2 reading-order head and Surya column-split mode.
    """

    stage_id = "reading_order"
    model_id = "column-reading-order-v1"

    def recover(self, regions: list[LayoutRegion], column_count: int | None = None) -> list[LayoutRegion]:
        if not regions:
            return []
        columns = column_count or self._estimate_columns(regions)
        page_width = max(r.bbox.x1 for r in regions) or 612
        col_width = page_width / max(columns, 1)

        def sort_key(region: LayoutRegion) -> tuple[int, int, int, float]:
            page = region.bbox.page if region.bbox else 0
            center_x = (region.bbox.x0 + region.bbox.x1) / 2
            col = int(center_x / col_width) if col_width else 0
            priority = 0 if region.label in {"header", "title"} else 1
            if region.label == "footer":
                priority = 2
            return (page, priority, col, region.bbox.y0)

        ordered = sorted(regions, key=sort_key)
        for index, region in enumerate(ordered):
            region.reading_order = index
            region.column_index = int(((region.bbox.x0 + region.bbox.x1) / 2) / col_width) if col_width else 0
        return ordered

    def _estimate_columns(self, regions: list[LayoutRegion]) -> int:
        text_regions = [r for r in regions if r.label in {"text", "title", "table"}]
        if len(text_regions) < 4:
            return 1
        page_width = max(r.bbox.x1 for r in text_regions)
        centers = sorted((r.bbox.x0 + r.bbox.x1) / 2 for r in text_regions)
        gaps = [centers[i + 1] - centers[i] for i in range(len(centers) - 1)]
        large_gaps = [g for g in gaps if g > page_width * 0.08]
        return max(1, min(4, len(large_gaps) + 1))

    def process(self, context: PipelineContext) -> StageResult:
        column_count = int(context.artifacts.get("column_count", 1))
        context.layout_regions = self.recover(context.layout_regions, column_count)
        if not context.blocks and context.layout_regions:
            context.blocks = self._blocks_from_regions(context)
        return StageResult(
            success=True,
            message=f"Ordered {len(context.layout_regions)} regions across {column_count} column(s)",
        )

    def _blocks_from_regions(self, context: PipelineContext) -> list[ExtractionBlock]:
        blocks: list[ExtractionBlock] = []
        for region in context.layout_regions:
            if region.label == "table":
                continue
            text = region.text.strip()
            if not text:
                continue
            blocks.append(
                ExtractionBlock(
                    region_id=region.id,
                    text=text,
                    bbox=region.bbox,
                    block_type=region.label,
                    confidence=region.confidence,
                    provenance=region.provenance
                    or ModelProvenance(model_id=self.model_id, stage=self.stage_id),
                )
            )
        return blocks

    def supported_formats(self) -> list[str]:
        return ["*"]
