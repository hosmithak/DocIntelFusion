"""Intelligent pipeline router — Phase 3 implementation."""

from __future__ import annotations

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import (
    DocumentClassification,
    DocumentType,
    PipelinePlan,
    PipelineRoute,
    ProcessingMode,
)
from docintel_fusion.interfaces.base import StageResult

# Canonical stage order — every route is a subset of this list.
ALL_STAGES = [
    "input_loader",
    "document_classifier",
    "pipeline_router",
    "layout_detection",
    "reading_order",
    "ocr",
    "ocr_quality_gate",
    "table_detection",
    "table_structure",
    "formula_recognition",
    "figure_extraction",
    "vlm_fallback",
    "semantic_validation",
    "output_export",
]

# Default model recommendations from evaluation (conceptual IDs — not copied code).
DEFAULT_MODELS: dict[str, str] = {
    "layout_detection": "rtdetr-doclayout-v2",
    "reading_order": "doclayout-reading-order",
    "ocr_primary": "ppocr-v6",
    "ocr_fallback": "ppocr-v5-server",
    "ocr_cpu_fallback": "rapidocr",
    "ocr_quality_gate": "distilbert-ocr-error",
    "table_classifier": "lcnet-table-cls",
    "table_wired": "unet-table",
    "table_wireless": "slanet-plus",
    "table_transformer": "tableformer-v1-accurate",
    "table_cell_det": "rtdetr-l-cell",
    "table_slannext": "slannext",
    "formula": "unimernet-small",
    "figure_classifier": "doc-figure-cls-v2",
    "vlm_primary": "docintel-vlm-1.2b",
    "vlm_fallback": "prompt-vlm-650m",
    "column_split": "column-split-v1",
}


class IntelligentPipelineRouter:
    """
    Maps document classification to an optimized stage list.

    Key ideas from evaluation:
    - MinerU hybrid routing: skip vision on digital PDFs
    - Marker pdftext: native text fast path
    - Table ensemble only when needed
    - VLM only on low-confidence regions
    - Surya column-split for multi-column government forms
    """

    stage_id = "pipeline_router"
    model_id = "intelligent-router-v1"

    def route(self, classification: DocumentClassification) -> PipelineRoute:
        mode = classification.processing_mode
        signals = classification.signals

        if mode == ProcessingMode.NATIVE_TEXT:
            return PipelineRoute(
                mode=mode,
                enabled_stages=[
                    "input_loader",
                    "document_classifier",
                    "pipeline_router",
                    "layout_detection",
                    "reading_order",
                    "table_detection",
                    "table_structure",
                    "figure_extraction",
                    "semantic_validation",
                    "output_export",
                ],
                skip_ocr=True,
                enable_vlm_fallback=False,
                enable_table_ensemble=True,
                reason="Digital PDF — native text layer detected, OCR skipped (MinerU fast path)",
            )

        if mode == ProcessingMode.VISION_OCR:
            origin = signals.get("content_origin", "scanned_image")
            label = "Image file" if origin == "image_file" else "Scanned PDF"
            return PipelineRoute(
                mode=mode,
                enabled_stages=ALL_STAGES,
                skip_ocr=False,
                enable_vlm_fallback=True,
                enable_table_ensemble=True,
                reason=f"{label} — vision OCR required (no usable native text layer)",
            )

        if mode == ProcessingMode.TABLE_HEAVY:
            return PipelineRoute(
                mode=mode,
                enabled_stages=ALL_STAGES,
                skip_ocr=False,
                enable_vlm_fallback=True,
                enable_table_ensemble=True,
                reason="Spreadsheet or table-heavy document — full table ensemble enabled",
            )

        if mode == ProcessingMode.HYBRID_PER_PAGE:
            scanned = signals.get("pages_needing_ocr", 0)
            digital = signals.get("pages_digital", 0)
            return PipelineRoute(
                mode=mode,
                enabled_stages=[
                    s for s in ALL_STAGES if s != "vlm_fallback"
                ],
                skip_ocr=False,
                enable_vlm_fallback=False,
                enable_table_ensemble=True,
                reason=f"Hybrid per-page — {digital} native + {scanned} OCR page(s) (MinerU/Marker style)",
            )

        if mode == ProcessingMode.FULL_PIPELINE and signals.get("content_origin") == "mixed":
            scanned = signals.get("pages_needing_ocr", 0)
            digital = signals.get("pages_digital", 0)
            return PipelineRoute(
                mode=ProcessingMode.FULL_PIPELINE,
                enabled_stages=ALL_STAGES,
                skip_ocr=False,
                enable_vlm_fallback=True,
                enable_table_ensemble=True,
                reason=f"Mixed PDF — {digital} digital + {scanned} scanned page(s); per-page routing",
            )

        if mode == ProcessingMode.FORMULA:
            return PipelineRoute(
                mode=mode,
                enabled_stages=[
                    s for s in ALL_STAGES if s != "table_structure" or True
                ],
                skip_ocr=False,
                enable_vlm_fallback=True,
                enable_table_ensemble=False,
                reason="Scientific document — formula pipeline prioritized",
            )

        if mode == ProcessingMode.MULTI_COLUMN or signals.get("column_count", 0) >= 2:
            return PipelineRoute(
                mode=ProcessingMode.MULTI_COLUMN,
                enabled_stages=ALL_STAGES,
                skip_ocr=False,
                enable_vlm_fallback=True,
                enable_table_ensemble=True,
                reason="Multi-column layout — column reconstruction + table ensemble",
            )

        # FULL_PIPELINE default (mixed office docs, unknown)
        reason = "Full pipeline"
        if signals.get("content_origin") == "mixed":
            reason = f"Mixed PDF — {signals.get('pages_digital', 0)} digital + {signals.get('pages_needing_ocr', 0)} scanned pages"
        return PipelineRoute(
            mode=ProcessingMode.FULL_PIPELINE,
            enabled_stages=ALL_STAGES,
            skip_ocr=False,
            enable_vlm_fallback=True,
            enable_table_ensemble=True,
            reason=reason,
        )

    def build_plan(self, context: PipelineContext) -> PipelinePlan:
        if context.classification is None:
            raise ValueError("Document must be classified before routing")
        route = self.route(context.classification)
        context.route = route

        models = dict(DEFAULT_MODELS)
        if route.skip_ocr:
            models.pop("ocr_primary", None)
        if not route.enable_table_ensemble:
            models = {k: v for k, v in models.items() if not k.startswith("table_")}
        if not route.enable_vlm_fallback:
            models.pop("vlm_fallback", None)

        plan = PipelinePlan(
            input=context.input,
            classification=context.classification,
            route=route,
            recommended_models=models,
        )
        context.plan = plan
        return plan

    def process(self, context: PipelineContext) -> StageResult:
        plan = self.build_plan(context)
        return StageResult(
            success=True,
            message=f"Routed to {plan.route.mode.value} with {len(plan.route.enabled_stages)} stages",
            metadata={"stages": plan.route.enabled_stages},
        )

    def supported_formats(self) -> list[str]:
        return ["*"]
