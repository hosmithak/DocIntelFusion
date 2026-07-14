"""OCR quality gate — heuristic + pattern validation."""

from __future__ import annotations

import re

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.exceptions import QualityGateRejectedError
from docintel_fusion.core.types import ExtractionBlock
from docintel_fusion.interfaces.base import StageResult

_GARBLED = re.compile(r"[^\w\s\(\)\[\]\-\.,/@:+#'\"]{3,}")
_REPEAT = re.compile(r"\b(\w+)\s+\1\b", re.I)


class HeuristicOCRQualityGate:
    """
    Rejects low-quality OCR before downstream stages.

    Inspired by Marker DistilBERT ocr_error_detection — implemented with
    heuristics so the pipeline runs without GPU model weights.
    """

    stage_id = "ocr_quality_gate"
    model_id = "heuristic-quality-gate-v1"
    min_confidence = 0.55

    def validate(self, block: ExtractionBlock) -> tuple[bool, str]:
        if block.confidence.value < self.min_confidence:
            return False, f"confidence {block.confidence.value:.2f} below {self.min_confidence}"
        text = block.text.strip()
        if not text:
            return False, "empty text"
        if _GARBLED.search(text):
            return False, "garbled characters detected"
        if _REPEAT.search(text):
            return False, "duplicate word pattern"
        if len(text) > 10 and sum(c.isalpha() for c in text) / len(text) < 0.3:
            return False, "low alphabetic ratio"
        return True, "ok"

    def process(self, context: PipelineContext) -> StageResult:
        accepted: list[ExtractionBlock] = []
        rejected: list[dict] = []
        for block in context.blocks:
            ok, reason = self.validate(block)
            if ok:
                accepted.append(block)
            else:
                rejected.append({"text": block.text[:80], "reason": reason})
                block.confidence.value = max(0.1, block.confidence.value * 0.5)
                accepted.append(block)  # keep with lowered confidence for VLM fallback
        context.blocks = accepted
        context.artifacts["ocr_rejected"] = rejected
        return StageResult(
            success=True,
            message=f"Quality gate: {len(rejected)} flagged, {len(accepted)} passed through",
            metadata={"rejected_count": len(rejected)},
        )

    def supported_formats(self) -> list[str]:
        return ["*"]
