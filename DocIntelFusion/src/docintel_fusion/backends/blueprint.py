"""Blueprint stage → real framework mapping (exact stacks from evaluation)."""

from __future__ import annotations

from typing import Any

# Each row: stage, component, source framework, purpose
STACK_BLUEPRINT: list[dict[str, str]] = [
    {"stage": "Input", "component": "Docling multi-format loader", "source": "Docling", "purpose": "Open any document type"},
    {"stage": "Fast path", "component": "Marker pdftext", "source": "Marker", "purpose": "Instant text from digital PDFs"},
    {"stage": "Router", "component": "MinerU hybrid router", "source": "MinerU", "purpose": "Choose fast vs full vision path"},
    {"stage": "Layout", "component": "PP-DocLayoutV2 + reading-order head", "source": "MinerU", "purpose": "Best column and reading order"},
    {"stage": "OCR", "component": "PP-OCRv6", "source": "MinerU", "purpose": "Highest accuracy text recognition"},
    {"stage": "OCR fallback", "component": "PP-OCRv5_server", "source": "PaddleOCR", "purpose": "Multilingual coverage"},
    {"stage": "Quality gate", "component": "DistilBERT OCR error detection", "source": "Marker", "purpose": "Block bad OCR before export"},
    {"stage": "Tables", "component": "SLANet+ / U-Net + TableFormer + SLANeXt", "source": "MinerU + Docling + PaddleOCR", "purpose": "Cross-validated table cells"},
    {"stage": "Cell refine", "component": "RT-DETR-L cell detection", "source": "PaddleOCR", "purpose": "Pixel-precise cell boundaries"},
    {"stage": "Formulas", "component": "UniMERNet + PP-FormulaNet", "source": "MinerU + PaddleOCR", "purpose": "Math and equation blocks"},
    {"stage": "Hard blocks", "component": "MinerU2.5-Pro VLM → surya-ocr-2", "source": "MinerU → Surya", "purpose": "Escalation for ambiguous regions"},
    {"stage": "Multi-column", "component": "Surya column-split mode", "source": "Surya", "purpose": "Fallback for merged-column pages"},
    {"stage": "Structure", "component": "HeadingHierarchy + document graph JSON", "source": "Docling", "purpose": "Section tree and RAG graph"},
    {"stage": "Repair", "component": "Gemini LLM correction (optional)", "source": "Marker", "purpose": "Fix pairing errors on demand"},
    {"stage": "Export", "component": "Markdown + JSON content_list + graph", "source": "MinerU + Docling", "purpose": "Human and machine outputs"},
    {"stage": "Serving", "component": "docling-serve + MCP", "source": "Docling + PaddleOCR", "purpose": "Enterprise API layer"},
]

FRAMEWORK_FEATURES: dict[str, dict[str, Any]] = {
    "MinerU": {"features": 7, "role": "Core brain — routing, layout, OCR, tables, VLM, JSON export"},
    "Docling": {"features": 6, "role": "Input formats, TableFormer, document graph, enterprise API"},
    "Marker": {"features": 4, "role": "Speed (pdftext), quality gate, table parser, optional LLM fix"},
    "PaddleOCR": {"features": 5, "role": "Multilingual OCR, cell detection, formula, deployment"},
    "Surya": {"features": 3, "role": "Multi-column fallback, VLM resolver, bbox UI output"},
}


def record_stage(ctx_artifacts: dict[str, Any], stage: str, source: str, component: str, *, status: str, detail: str = "") -> None:
    ctx_artifacts.setdefault("stack_stages", []).append({
        "stage": stage,
        "source": source,
        "component": component,
        "status": status,
        "detail": detail,
    })
