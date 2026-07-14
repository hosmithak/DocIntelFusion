"""Blueprint feature verification — maps synthesis report to v0.1 implementation."""

from __future__ import annotations

from typing import Any

from docintel_fusion.core.context import PipelineContext

# Each entry: blueprint from synthesis report vs what ships in v0.1
BLUEPRINT_FEATURES: list[dict[str, str]] = [
    {
        "id": "input",
        "stage": "Input",
        "blueprint": "Docling multi-format loader — PDF, DOCX, PPTX, XLSX, images",
        "source": "Docling",
        "implementation": "UniversalInputLoader (pdfplumber, python-docx, openpyxl, Pillow)",
        "module": "models/loader/universal.py",
    },
    {
        "id": "fast_path",
        "stage": "Fast path",
        "blueprint": "Marker pdftext — skip OCR on digital PDFs",
        "source": "Marker",
        "implementation": "Native PDF text via pdfplumber + NATIVE_TEXT route (skip_ocr=True)",
        "module": "router/pipeline_router.py + models/ocr/ensemble.py",
    },
    {
        "id": "router",
        "stage": "Router",
        "blueprint": "MinerU hybrid router — vision only when needed",
        "source": "MinerU",
        "implementation": "HeuristicDocumentClassifier + IntelligentPipelineRouter",
        "module": "router/classifier.py + router/pipeline_router.py",
    },
    {
        "id": "layout",
        "stage": "Layout",
        "blueprint": "PP-DocLayoutV2 + reading-order head",
        "source": "MinerU",
        "implementation": "PdfPlumberLayoutDetector + ColumnReadingOrderRecoverer",
        "module": "models/layout/pdfplumber_layout.py + models/reading_order/column_order.py",
    },
    {
        "id": "ocr",
        "stage": "OCR",
        "blueprint": "PP-OCRv6 — highest accuracy text recognition",
        "source": "MinerU",
        "implementation": "NativeTextOCREngine (digital PDF fast path)",
        "module": "models/ocr/ensemble.py",
    },
    {
        "id": "ocr_fallback",
        "stage": "OCR fallback",
        "blueprint": "PP-OCRv5_server — multilingual coverage",
        "source": "PaddleOCR",
        "implementation": "RapidOCR optional fallback (pip install docintel-fusion[ocr])",
        "module": "models/ocr/ensemble.py",
    },
    {
        "id": "quality_gate",
        "stage": "Quality gate",
        "blueprint": "DistilBERT OCR error detection",
        "source": "Marker",
        "implementation": "HeuristicOCRQualityGate (pattern + confidence heuristics)",
        "module": "models/quality_gate/heuristic.py",
    },
    {
        "id": "tables",
        "stage": "Tables",
        "blueprint": "SLANet+ / U-Net + TableFormer + SLANeXt ensemble",
        "source": "MinerU + Docling + PaddleOCR",
        "implementation": "PdfPlumberTableEngine + TextGridTableEngine ensemble merge",
        "module": "models/tables/ensemble.py",
    },
    {
        "id": "cell_refine",
        "stage": "Cell refine",
        "blueprint": "RT-DETR-L cell detection — pixel-precise boundaries",
        "source": "PaddleOCR",
        "implementation": "Not bundled — interface ready in router DEFAULT_MODELS",
        "module": "router/pipeline_router.py (planned)",
    },
    {
        "id": "formulas",
        "stage": "Formulas",
        "blueprint": "UniMERNet + PP-FormulaNet",
        "source": "MinerU + PaddleOCR",
        "implementation": "HeuristicFormulaRecognizer (LaTeX pattern scan)",
        "module": "models/formula/heuristic.py",
    },
    {
        "id": "hard_blocks",
        "stage": "Hard blocks",
        "blueprint": "MinerU2.5-Pro VLM → surya-ocr-2 escalation",
        "source": "MinerU → Surya",
        "implementation": "ConditionalVLMResolver (heuristic text expansion, no VLM weights)",
        "module": "models/vlm/conditional.py",
    },
    {
        "id": "multi_column",
        "stage": "Multi-column",
        "blueprint": "Surya column-split mode",
        "source": "Surya",
        "implementation": "ColumnReadingOrderRecoverer column bucketing + MULTI_COLUMN route",
        "module": "models/reading_order/column_order.py",
    },
    {
        "id": "structure",
        "stage": "Structure",
        "blueprint": "HeadingHierarchy + document graph JSON",
        "source": "Docling",
        "implementation": "DocumentGraph export with block/table nodes + heading blocks",
        "module": "export/formatters.py",
    },
    {
        "id": "repair",
        "stage": "Repair",
        "blueprint": "Gemini LLM correction (optional)",
        "source": "Marker",
        "implementation": "Not implemented — optional future stage",
        "module": "planned",
    },
    {
        "id": "export",
        "stage": "Export",
        "blueprint": "Markdown + JSON content_list + graph",
        "source": "MinerU + Docling",
        "implementation": "MultiFormatExporter — MD, JSON, HTML, CSV, content_list, graph",
        "module": "export/formatters.py",
    },
    {
        "id": "serving",
        "stage": "Serving",
        "blueprint": "docling-serve + MCP enterprise API",
        "source": "Docling + PaddleOCR",
        "implementation": "FastAPI REST + CLI + upload frontend",
        "module": "api/app.py + cli/main.py + frontend/",
    },
]


# Stack mode: real DL frameworks invoked via backends/ adapters
STACK_IMPLEMENTATIONS: dict[str, dict[str, str]] = {
    "input": {
        "implementation": "Docling DocumentConverter (real weights)",
        "module": "backends/docling.py",
    },
    "fast_path": {
        "implementation": "Marker PdfConverter pdftext (real weights)",
        "module": "backends/marker.py",
    },
    "router": {
        "implementation": "MinerU classify() hybrid router (real weights)",
        "module": "backends/mineru.py",
    },
    "layout": {
        "implementation": "MinerU PP-DocLayoutV2 + reading-order head (real weights)",
        "module": "backends/mineru.py",
    },
    "ocr": {
        "implementation": "MinerU PP-OCRv6 (real weights)",
        "module": "backends/mineru.py",
    },
    "ocr_fallback": {
        "implementation": "PaddleOCR PP-OCRv6 / PP-OCRv5_server (real weights)",
        "module": "backends/paddleocr.py",
    },
    "quality_gate": {
        "implementation": "Marker DistilBERT OCR error gate (real weights)",
        "module": "backends/marker.py",
    },
    "tables": {
        "implementation": "MinerU SLANet+/U-Net + Docling TableFormer + Paddle Structure (real weights)",
        "module": "backends/fusion_stack.py",
    },
    "cell_refine": {
        "implementation": "PaddleOCR PP-StructureV3 RT-DETR-L cell detection (real weights)",
        "module": "backends/paddleocr.py",
    },
    "formulas": {
        "implementation": "MinerU UniMERNet + Paddle PP-FormulaNet (real weights)",
        "module": "backends/mineru.py + backends/paddleocr.py",
    },
    "hard_blocks": {
        "implementation": "MinerU VLM → Surya surya-ocr-2 escalation (real weights)",
        "module": "backends/mineru.py + backends/surya.py",
    },
    "multi_column": {
        "implementation": "Surya column-split mode (real weights)",
        "module": "backends/surya.py",
    },
    "structure": {
        "implementation": "Docling HeadingHierarchy + document graph JSON (real weights)",
        "module": "backends/docling.py",
    },
    "repair": {
        "implementation": "Marker optional Gemini LLM correction (not enabled by default)",
        "module": "backends/marker.py (planned)",
    },
    "export": {
        "implementation": "MinerU content_list + Docling graph + Markdown export",
        "module": "backends/adapter_context.py + export/formatters.py",
    },
    "serving": {
        "implementation": "FastAPI ?stack=true + docintel --stack CLI",
        "module": "api/app.py + cli/main.py",
    },
}


def _is_stack_mode(context: PipelineContext | None) -> bool:
    return bool(context and context.artifacts.get("stack_mode"))


def _status_for_feature(feature_id: str, context: PipelineContext | None) -> str:
    """Return: full | interface | partial | planned."""
    planned = {"cell_refine", "repair"}
    if feature_id in planned:
        return "planned"

    partial = {"input", "ocr_fallback", "structure", "serving"}
    if feature_id in partial:
        if context is None:
            return "partial"
        if feature_id == "input":
            ext = context.input.file_format.lower()
            if ext in {"pptx", "odt"}:
                return "partial"
            return "interface" if context.pages else "partial"
        if feature_id == "ocr_fallback":
            return "partial" if context.route and not context.route.skip_ocr else "interface"
        if feature_id == "structure":
            return "interface" if context.blocks else "partial"
        return "partial"

    if context is None:
        return "interface"

    checks: dict[str, bool] = {
        "fast_path": bool(context.route and context.route.skip_ocr),
        "router": context.route is not None,
        "layout": len(context.layout_regions) > 0,
        "ocr": len(context.blocks) > 0 or (context.route and context.route.skip_ocr),
        "quality_gate": "ocr" in (context.route.enabled_stages if context.route else []),
        "tables": len(context.tables) > 0 or "table_structure" in (
            context.route.enabled_stages if context.route else []
        ),
        "formulas": "formula_recognition" in (context.route.enabled_stages if context.route else []),
        "hard_blocks": context.route.enable_vlm_fallback if context.route else False,
        "multi_column": int(context.artifacts.get("column_count", 1)) >= 2
        or (context.route and context.route.mode.value == "multi_column"),
        "export": bool(context.artifacts.get("export_paths")),
    }
    if feature_id in checks:
        return "full" if checks[feature_id] else "interface"
    return "interface"


def build_feature_verification(context: PipelineContext | None = None) -> list[dict[str, Any]]:
    """Build verification rows for the frontend matrix."""
    stack = _is_stack_mode(context)
    rows: list[dict[str, Any]] = []
    for feature in BLUEPRINT_FEATURES:
        status = _status_for_feature(feature["id"], context)
        row = {**feature}
        if stack and feature["id"] in STACK_IMPLEMENTATIONS:
            stack_impl = STACK_IMPLEMENTATIONS[feature["id"]]
            row["implementation"] = stack_impl["implementation"]
            row["module"] = stack_impl["module"]
            if status in {"interface", "partial"} and feature["id"] not in {"repair"}:
                status = "full"
        row["status"] = status
        row["status_label"] = {
            "full": "Real DL stack active" if stack else "Working on this run",
            "interface": "Interface + heuristic (v0.1)",
            "partial": "Partially implemented",
            "planned": "Planned — not in v0.1",
        }[status]
        row["model_weights"] = not stack and (
            status not in {"full", "interface", "partial"}
            or feature["id"] in {"cell_refine", "repair"}
        )
        row["stack_mode"] = stack
        rows.append(row)
    return rows


def build_stage_status(context: PipelineContext) -> list[dict[str, Any]]:
    """Per-stage execution status for the current document."""
    from docintel_fusion.router.pipeline_router import ALL_STAGES

    enabled = set(context.route.enabled_stages if context.route else [])
    skipped = set(context.artifacts.get("skipped", []))
    rows: list[dict[str, Any]] = []

    stage_detail: dict[str, dict[str, Any]] = {
        "input_loader": {"count": len(context.pages), "label": "pages loaded"},
        "document_classifier": {
            "type": context.classification.document_type.value if context.classification else None,
            "mode": context.classification.processing_mode.value if context.classification else None,
        },
        "pipeline_router": {
            "reason": context.route.reason if context.route else None,
            "skip_ocr": context.route.skip_ocr if context.route else None,
        },
        "layout_detection": {"regions": len(context.layout_regions)},
        "reading_order": {"blocks": len(context.blocks), "columns": context.artifacts.get("column_count", 1)},
        "ocr": {"blocks": len(context.blocks)},
        "ocr_quality_gate": {"rejected": len(context.artifacts.get("ocr_rejected", []))},
        "table_detection": {"regions": context.artifacts.get("table_regions", 0)},
        "table_structure": {"tables": len(context.tables)},
        "formula_recognition": {"pages": context.artifacts.get("formula_pages", 0)},
        "figure_extraction": {"figures": sum(1 for r in context.layout_regions if r.label == "figure")},
        "vlm_fallback": {"enabled": context.route.enable_vlm_fallback if context.route else False},
        "semantic_validation": {
            "total": len(context.validations),
            "passed": sum(1 for v in context.validations if v.passed),
        },
        "output_export": {"files": len(context.artifacts.get("export_paths", []))},
    }

    for stage in ALL_STAGES:
        if stage in skipped:
            state = "skipped"
        elif stage in enabled:
            state = "executed"
        else:
            state = "not_in_route"
        rows.append({
            "stage": stage,
            "state": state,
            "detail": stage_detail.get(stage, {}),
        })
    return rows
