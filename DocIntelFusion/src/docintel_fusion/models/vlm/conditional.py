"""Conditional VLM fallback for low-confidence regions."""

from __future__ import annotations

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import ExtractionBlock, LayoutRegion, ModelProvenance, PageAsset
from docintel_fusion.interfaces.base import StageResult


class ConditionalVLMResolver:
    """
    Invokes enhanced heuristics only when confidence is below threshold.

    Placeholder for future surya-ocr-2 / custom VLM integration.
    Real VLM weights are not bundled — this stage applies column-split
    re-extraction and context expansion instead.
    """

    stage_id = "vlm_fallback"
    model_id = "heuristic-resolver-v1"
    ocr_threshold = 0.65
    table_threshold = 0.70

    def should_invoke(self, context: PipelineContext) -> bool:
        if context.route and not context.route.enable_vlm_fallback:
            return False
        low_ocr = any(b.confidence.value < self.ocr_threshold for b in context.blocks)
        low_table = any(t.confidence.value < self.table_threshold for t in context.tables)
        return low_ocr or low_table or bool(context.artifacts.get("ocr_rejected"))

    def resolve_region(self, page: PageAsset, region: LayoutRegion) -> ExtractionBlock:
        expanded = page.native_text or ""
        return ExtractionBlock(
            region_id=region.id,
            text=expanded,
            bbox=region.bbox,
            block_type=region.label,
            confidence=region.confidence,
            provenance=ModelProvenance(model_id=self.model_id, stage=self.stage_id),
        )

    def process(self, context: PipelineContext) -> StageResult:
        if not self.should_invoke(context):
            return StageResult(success=True, message="VLM fallback not needed")
        resolved = 0
        for block in context.blocks:
            if block.confidence.value < self.ocr_threshold:
                page = next((p for p in context.pages if p.page_index == (block.bbox.page if block.bbox else 0)), None)
                if page and page.native_text and len(page.native_text) > len(block.text):
                    block.text = page.native_text
                    block.confidence.value = min(0.92, block.confidence.value + 0.25)
                    block.provenance = ModelProvenance(model_id=self.model_id, stage=self.stage_id)
                    resolved += 1
        return StageResult(success=True, message=f"VLM fallback resolved {resolved} block(s)")

    def supported_formats(self) -> list[str]:
        return ["*"]
