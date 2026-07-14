"""Formula recognition — LaTeX pattern detection."""

from __future__ import annotations

import re

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import ExtractionBlock, LayoutRegion, ModelProvenance, PageAsset
from docintel_fusion.interfaces.base import StageResult

_MATH = re.compile(r"\$.*?\$|\\\(|\\\[|\\\)|\\\]|\\frac|\\sum|\\int")


class HeuristicFormulaRecognizer:
    stage_id = "formula_recognition"
    model_id = "heuristic-formula-v1"

    def recognize(self, page: PageAsset, region: LayoutRegion) -> ExtractionBlock:
        text = page.native_text or ""
        formulas = _MATH.findall(text)
        return ExtractionBlock(
            region_id=region.id,
            text=" ".join(formulas),
            block_type="formula",
            provenance=ModelProvenance(model_id=self.model_id, stage=self.stage_id),
        )

    def process(self, context: PipelineContext) -> StageResult:
        count = 0
        for page in context.pages:
            if page.native_text and _MATH.search(page.native_text):
                count += 1
        context.artifacts["formula_pages"] = count
        return StageResult(success=True, message=f"Formula scan: {count} page(s) with math")

    def supported_formats(self) -> list[str]:
        return ["*"]
