#!/usr/bin/env python3
"""Generate the Enterprise OCR Framework Evaluation PDF report."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

# Prefer MinerU venv reportlab if available
ROOT = Path(__file__).resolve().parents[1]
MINERU_VENV = ROOT / "MinerU" / ".venv" / "lib"
for site in sorted(MINERU_VENV.glob("python*/site-packages"), reverse=True):
    if str(site) not in sys.path:
        sys.path.insert(0, str(site))

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

OUTPUT_DIR = Path(__file__).resolve().parent
OUTPUT_PDF = OUTPUT_DIR / "OCR_Framework_Evaluation_Report.pdf"


def styles():
    base = getSampleStyleSheet()
    return {
        "cover_title": ParagraphStyle(
            "CoverTitle",
            parent=base["Title"],
            fontSize=26,
            leading=32,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#0f2744"),
            spaceAfter=14,
        ),
        "cover_sub": ParagraphStyle(
            "CoverSub",
            parent=base["Normal"],
            fontSize=13,
            leading=18,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#4a5568"),
            spaceAfter=8,
        ),
        "h1": ParagraphStyle(
            "H1",
            parent=base["Heading1"],
            fontSize=16,
            leading=20,
            spaceBefore=14,
            spaceAfter=8,
            textColor=colors.HexColor("#1a4a7a"),
        ),
        "h2": ParagraphStyle(
            "H2",
            parent=base["Heading2"],
            fontSize=12,
            leading=15,
            spaceBefore=10,
            spaceAfter=5,
            textColor=colors.HexColor("#2c5282"),
        ),
        "h3": ParagraphStyle(
            "H3",
            parent=base["Heading3"],
            fontSize=10.5,
            leading=13,
            spaceBefore=8,
            spaceAfter=4,
            textColor=colors.HexColor("#2d3748"),
        ),
        "body": ParagraphStyle(
            "Body",
            parent=base["Normal"],
            fontSize=9.5,
            leading=13,
            alignment=TA_JUSTIFY,
            spaceAfter=5,
        ),
        "bullet": ParagraphStyle(
            "Bullet",
            parent=base["Normal"],
            fontSize=9.5,
            leading=13,
            leftIndent=14,
            bulletIndent=6,
            spaceAfter=3,
        ),
        "small": ParagraphStyle(
            "Small",
            parent=base["Normal"],
            fontSize=8,
            leading=10,
            textColor=colors.HexColor("#4a5568"),
            spaceAfter=3,
        ),
        "mono": ParagraphStyle(
            "Mono",
            parent=base["Code"],
            fontName="Courier",
            fontSize=7.5,
            leading=9.5,
            spaceAfter=4,
        ),
    }


def P(text: str, style: str, st) -> Paragraph:
    return Paragraph(text.replace("\n", "<br/>"), st[style])


def table(data, col_widths=None, header_rows=1):
    t = Table(data, colWidths=col_widths, repeatRows=header_rows)
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, header_rows - 1), colors.HexColor("#1a4a7a")),
        ("TEXTCOLOR", (0, 0), (-1, header_rows - 1), colors.white),
        ("FONTNAME", (0, 0), (-1, header_rows - 1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e0")),
        ("ROWBACKGROUNDS", (0, header_rows), (-1, -1), [colors.white, colors.HexColor("#f7fafc")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    t.setStyle(TableStyle(style_cmds))
    return t


def build_story(st):
    s: list = []
    today = date.today().strftime("%B %d, %Y")

    # Cover
    s.append(Spacer(1, 3 * cm))
    s.append(P("Enterprise OCR &amp; Document Intelligence", "cover_title", st))
    s.append(P("Framework Technical Evaluation Report", "cover_title", st))
    s.append(Spacer(1, 0.8 * cm))
    s.append(P("MinerU 2.5 · Surya 2 · IBM Docling · PaddleOCR · Marker", "cover_sub", st))
    s.append(P(f"Evaluation Date: {today}", "cover_sub", st))
    s.append(P("Open-Source · Self-Hosted · Production Decision Guide", "cover_sub", st))
    s.append(Spacer(1, 1.5 * cm))
    s.append(
        P(
            "<i>Frameworks evaluated against official repositories, research papers, "
            "OmniDocBench v1.6, olmOCR-bench, and workspace benchmark on "
            "emergency_hotlines.pdf (43-row ground truth).</i>",
            "small",
            st,
        )
    )
    s.append(PageBreak())

    # TOC
    s.append(P("Table of Contents", "h1", st))
    toc = [
        "1. Executive Summary",
        "2. Architecture Analysis",
        "3. Technology Stack",
        "4. Feature Comparison",
        "5. Benchmark Analysis",
        "6. Performance Analysis",
        "7. Strengths",
        "8. Weaknesses",
        "9. Enterprise Readiness",
        "10. Best Use Cases",
        "11. Future Roadmap",
        "12. Final Ranking",
    ]
    for item in toc:
        s.append(P(f"• {item}", "bullet", st))
    s.append(PageBreak())

    # 1 Executive Summary
    s.append(P("1. Executive Summary", "h1", st))
    s.append(
        table(
            [
                ["Category", "Winner", "Rationale"],
                ["Overall Winner", "MinerU 2.5 Hybrid (Medium)", "OmniDocBench 95.26; 100% phone / 90.7% strict on local benchmark"],
                ["Best OCR", "PaddleOCR PP-OCRv5", "Best lightweight OCR across 17 scenarios in PaddleOCR 3.0 report"],
                ["Best Document Parser", "MinerU 2.5-Pro", "OmniDocBench Overall 95.75 (MinerU2.5-Pro)"],
                ["Best Enterprise Solution", "IBM Docling", "MIT license, modular pipelines, docling-serve, MCP, integrations"],
                ["Best Research Project", "MinerU 2.5", "ACL 2026 Industry Track; decoupled VLM architecture"],
                ["Best Lightweight", "Surya 2 (~650M)", "5 pages/s RTX 5090; GGUF CPU via llama.cpp"],
                ["Best CPU Framework", "Docling", "Layout sub-second on CPU; TableFormer ONNX"],
                ["Best GPU Framework", "MinerU 2.5 Hybrid/VLM", "vLLM 1.2B VLM + native text extraction"],
                ["Best Future-Proof", "MinerU + Docling", "VLM SOTA vs modular enterprise evolution"],
            ],
            col_widths=[4.2 * cm, 4.8 * cm, 8.5 * cm],
        )
    )
    s.append(Spacer(1, 0.3 * cm))
    s.append(
        P(
            "MinerU wins overall because it is the only framework scoring 95+ on OmniDocBench v1.6, "
            "shipping three production backends (pipeline / vlm / hybrid), natively supporting PDF, "
            "DOCX, PPTX, XLSX, and images, and achieving perfect phone extraction on the 4-column "
            "emergency hotlines benchmark.",
            "body",
            st,
        )
    )
    s.append(PageBreak())

    # 2 Architecture
    s.append(P("2. Architecture Analysis", "h1", st))

    arch_blocks = [
        (
            "2.1 MinerU 2.5 (Hybrid Engine — Medium)",
            "Input → Backend Router → Page render + PDF text probe → "
            "Stage 1: Layout on downsampled image (MinerU2.5-Pro 1.2B VLM) → "
            "Stage 2: Native-resolution crops per block → Native text (digital PDF) OR VLM OCR → "
            "Table structure + cross-page merge → Reading order → Markdown / HTML / JSON.",
            "OCR: PP-OCRv6 (pipeline) or VLM. Layout: two-stage coarse-to-fine VLM. "
            "Tables: wired table model + hybrid structure algorithm. "
            "GPU: 8GB+ VRAM hybrid/vlm; CPU: pipeline backend (OmniDocBench 86.47).",
        ),
        (
            "2.2 Surya Document OCR 2",
            "EfficientViT Segformer (line detection, pure PyTorch) + Surya 2 VLM (~650M, Qwen3.5-style) "
            "for layout JSON, full-page/per-block HTML OCR, and HTML table_rec via vLLM or llama.cpp.",
            "Unified VLM for layout/OCR/tables. Reading order in constrained JSON schema. "
            "Trade-off: simpler deployment but weaker multi-column grid reasoning.",
        ),
        (
            "2.3 IBM Docling",
            "DocumentConverter → format router → Standard PDF Pipeline: "
            "PDF backend → preprocessing → OCR (pluggable) → Heron layout (RT-DETRv2) → "
            "TableFormer (OTSL) → PageAssemble → ReadingOrderModel → DoclingDocument → exports. "
            "Optional VLM pipeline (Granite-Docling, SmolDocling) and chart/formula enrichment.",
            "Modular stages optimized independently. Heron: 69.9% mAP DocLayNet (+19.4% vs legacy). "
            "CPU-friendly layout at 72 DPI sub-second per page.",
        ),
        (
            "2.4 PaddleOCR PP-StructureV3",
            "Preprocessing → PP-OCRv5 → PP-DocBlockLayout region detection → "
            "PP-DocLayout_plus-L (20+ categories) → specialized modules (PP-TableMagic, "
            "PP-FormulaNet, PP-Chart2Table, seal) → XY-Cut Enhanced reading order → MD/JSON/HTML.",
            "Layout-first pipeline. Best pure OCR. Table HTML reconstruction assumes grid geometry.",
        ),
        (
            "2.5 Marker",
            "Page render → OCR if needed (Surya) else PDF text → Surya layout + reading order → "
            "block processors (tables, equations, code) → optional LLM patch → MD/JSON/HTML/chunks.",
            "Fast CV pipeline. FinTabNet table 0.816 (0.907 with LLM). 0.18 s/page serial. GPL-3.0.",
        ),
    ]
    for title, pipeline, notes in arch_blocks:
        s.append(P(title, "h2", st))
        s.append(P(f"<b>Pipeline:</b> {pipeline}", "body", st))
        s.append(P(f"<b>Notes:</b> {notes}", "body", st))
        s.append(Spacer(1, 0.15 * cm))

    s.append(PageBreak())

    # 3 Technology Stack
    s.append(P("3. Technology Stack", "h1", st))
    s.append(
        table(
            [
                ["Dimension", "MinerU", "Surya 2", "Docling", "PaddleOCR", "Marker"],
                ["Language", "Python", "Python", "Python", "Python+C++", "Python"],
                ["DL Framework", "PyTorch", "PyTorch", "PyTorch+ONNX", "PaddlePaddle", "PyTorch"],
                ["Vision/VLM", "MinerU2.5 1.2B", "Surya 650M", "Heron RT-DETRv2", "PP-DocLayout", "Surya+Texify"],
                ["OCR", "PP-OCRv6/VLM", "VLM+EfficientViT", "Pluggable", "PP-OCRv5", "Surya"],
                ["Tables", "Hybrid algo", "VLM table_rec", "TableFormer", "PP-TableMagic", "Surya+heuristics"],
                ["Inference", "vLLM,LMD,MLX", "vLLM,llama.cpp", "ONNX,MLX,vLLM", "Paddle,ONNX", "PyTorch"],
                ["Serving", "mineru-api", "InferenceMgr", "docling-serve", "FastDeploy,MCP", "marker_server"],
                ["License", "Apache-based", "Apache/OpenRAIL", "MIT", "Apache 2.0", "GPL/OpenRAIL"],
            ],
            col_widths=[2.8 * cm, 2.5 * cm, 2.3 * cm, 2.3 * cm, 2.5 * cm, 2.3 * cm],
        )
    )
    s.append(PageBreak())

    # 4 Feature Comparison (abbreviated key rows)
    s.append(P("4. Feature Comparison (Selected)", "h1", st))
    s.append(P("Legend: ●●● = best-in-class among these five; ●● = strong; ● = supported", "small", st))
    s.append(Spacer(1, 0.2 * cm))
    s.append(
        table(
            [
                ["Feature", "MinerU", "Surya", "Docling", "PaddleOCR", "Marker"],
                ["OCR", "●●●", "●●●", "●●", "●●●", "●●"],
                ["Layout", "●●●", "●●", "●●●", "●●●", "●●"],
                ["Reading Order", "●●●", "●●", "●●●", "●●", "●●"],
                ["Borderless Tables", "●●", "●", "●●●", "●●", "●"],
                ["Merged Cells", "●●●", "●", "●●", "●●", "● (LLM)"],
                ["Charts", "● (high)", "—", "●", "●", "—"],
                ["Math/Formulas", "●●●", "●", "●", "●", "●●"],
                ["Digital PDFs", "●●●", "●●", "●●●", "●●", "●●●"],
                ["Scanned PDFs", "●●●", "●●●", "●●●", "●●●", "●●"],
                ["DOCX / XLSX / PPT", "●●●", "—", "●●●", "—", "●●"],
                ["REST API", "●", "—", "●●●", "●", "●"],
                ["CPU Offline", "● (pipe)", "●", "●●●", "●●", "●"],
                ["Fine-tuning", "Limited", "Limited", "●", "●●●", "Limited"],
            ],
            col_widths=[3.5 * cm, 2.2 * cm, 2.2 * cm, 2.2 * cm, 2.5 * cm, 2.3 * cm],
        )
    )
    s.append(PageBreak())

    # 5 Benchmark Analysis
    s.append(P("5. Benchmark Analysis", "h1", st))
    s.append(P("5.1 Workspace Benchmark: emergency_hotlines.pdf", "h2", st))
    s.append(
        P(
            "Digital PDF, 4-column pseudo-table, 43 entity→phone pairs across 6 sections. "
            "Ground truth: MinerU/eval/emergency_hotlines/ground_truth.json.",
            "body",
            st,
        )
    )
    s.append(Spacer(1, 0.2 * cm))
    s.append(
        table(
            [
                ["Framework", "Config", "Phone Acc.", "Strict Pairing", "Primary Failure"],
                ["MinerU 2.5", "hybrid medium", "100% (43/43)", "90.7% (39/43)", "Entity label truncation"],
                ["PaddleOCR", "PP-StructureV3", "97.7% (42/43)", "~60% est.", "Row/column misassignment"],
                ["PaddleOCR", "Native PDF text", "100% (43/43)", "N/A", "No table structure"],
                ["Surya 2", "VLM OCR blocks", "86.0% (37/43)", "~50% est.", "Column merge + reading order"],
                ["Docling", "Not run locally", "—", "—", "Expected 90–100% phones"],
                ["Marker", "Not run locally", "—", "—", "Expected 90–98% phones"],
            ],
            col_widths=[2.8 * cm, 3 * cm, 2.5 * cm, 2.5 * cm, 4.7 * cm],
        )
    )

    s.append(P("5.2 Published Benchmarks (OmniDocBench v1.6 End-to-End Overall)", "h2", st))
    s.append(
        table(
            [
                ["Model", "Type", "Overall↑", "Text Edit↓", "Table TEDS↑", "Read Order↓"],
                ["MinerU2.5-Pro", "VLM", "95.75", "0.036", "93.42", "0.120"],
                ["MinerU-Pipeline", "Pipeline", "86.47", "0.055", "81.88", "0.153"],
                ["MinerU-2.5", "VLM", "93.04", "0.045", "87.88", "0.130"],
                ["Marker 1.8.2", "Pipeline", "78.44", "0.157", "65.77", "0.243"],
                ["PP-StructureV3", "Pipeline", "Listed in OmniDocBench", "—", "—", "—"],
            ],
            col_widths=[3.2 * cm, 2.5 * cm, 2 * cm, 2.2 * cm, 2.2 * cm, 2.4 * cm],
        )
    )
    s.append(Spacer(1, 0.2 * cm))
    s.append(P("5.3 Why Results Diverge From Published Scores", "h2", st))
    diverge = [
        "PaddleOCR leads OmniDocBench pipeline tier but fails multi-column pseudo-tables — grid assumption in PP-TableMagic.",
        "Surya scores 83.3% olmOCR-bench but 86% phone presence — finds text but mis-associates columns.",
        "MinerU 90.7% strict vs 100% phone — serialization truncates long entity names, not recognition failure.",
        "Old Docling OmniDocBench (Edit 0.589) predates Heron layout (+19.4% mAP) — not representative of v2.111.",
    ]
    for d in diverge:
        s.append(P(f"• {d}", "bullet", st))

    s.append(PageBreak())

    # 6 Performance
    s.append(P("6. Performance Analysis", "h1", st))
    s.append(
        table(
            [
                ["Metric", "MinerU", "Surya", "Docling", "PaddleOCR", "Marker"],
                ["Speed highlight", "Medium 35–220% faster vs high", "5 pg/s RTX 5090", "0.028 s/img layout", "Edge-optimized", "0.18 s/page"],
                ["VRAM", "4GB pipe / 8GB hybrid", "4–6GB quantized", "2–4GB CPU", "4–8GB", "3.5–5GB/worker"],
                ["CPU viability", "Pipeline backend", "llama.cpp", "Excellent", "Good", "Good"],
                ["Batch / scale", "mineru-router multi-GPU", "vLLM batch", "Threaded pages", "Production batch", "25 pg/s H100 est."],
                ["Large PDFs", "Cross-page tables", "Per-page VLM cost", "Per-page threaded", "Tested 92 pages", "LLM merge option"],
            ],
            col_widths=[3 * cm, 3.2 * cm, 2.8 * cm, 2.8 * cm, 2.8 * cm, 2.9 * cm],
        )
    )
    s.append(PageBreak())

    # 7 Strengths
    s.append(P("7. Strengths by Framework", "h1", st))
    strengths = [
        ("MinerU 2.5", "End-to-end SOTA parsing; hybrid native text; multi-format; cross-page tables; formulas."),
        ("Surya 2", "650M VLM; 90+ languages; fast GPU; olmOCR-bench competitive; GGUF CPU path."),
        ("Docling", "MIT license; modular pipelines; TableFormer borderless tables; docling-serve; RAG chunkers."),
        ("PaddleOCR", "Best pure OCR; edge/mobile/C++; 109 languages; custom training; PP-ChatOCRv4 KIE."),
        ("Marker", "Fastest MD for books/papers; equation support; FinTabNet 0.907 with LLM; simple pip install."),
    ]
    for name, text in strengths:
        s.append(P(f"<b>{name}:</b> {text}", "body", st))

    s.append(PageBreak())

    # 8 Weaknesses
    s.append(P("8. Weaknesses &amp; Failure Modes", "h1", st))
    s.append(
        table(
            [
                ["Failure Case", "MinerU", "Surya", "Docling", "PaddleOCR", "Marker"],
                ["Multi-column layouts", "Rare truncation", "Fails (benchmark)", "Good", "Fails (benchmark)", "Moderate"],
                ["Borderless tables", "Rare", "Weak", "Strong", "Moderate", "Moderate"],
                ["Nested tables", "Improving", "Limited", "Good", "Moderate", "Weak w/o LLM"],
                ["Complex forms", "Good (high effort)", "Moderate", "Good", "Moderate", "LLM needed"],
                ["License risk", "Low", "Low", "None (MIT)", "None", "High (GPL)"],
            ],
            col_widths=[3.5 * cm, 2.5 * cm, 2.5 * cm, 2.5 * cm, 2.5 * cm, 2.4 * cm],
        )
    )
    s.append(Spacer(1, 0.3 * cm))
    s.append(
        P(
            "<b>Root causes:</b> Surya — unified VLM cannot separate grid topology from OCR. "
            "PaddleOCR — table HTML assumes rectangular grids. MinerU — remaining errors are output "
            "serialization not recognition. Marker — GPL limits enterprise adoption.",
            "body",
            st,
        )
    )
    s.append(PageBreak())

    # 9 Enterprise
    s.append(P("9. Enterprise Readiness", "h1", st))
    s.append(
        table(
            [
                ["Criterion", "MinerU", "Surya", "Docling", "PaddleOCR", "Marker"],
                ["GitHub Stars", "74,394", "21,084", "63,054", "85,336", "37,429"],
                ["Open Issues", "31", "174", "939", "224", "433"],
                ["Documentation", "Excellent", "Good", "Excellent", "Excellent", "Good"],
                ["Docker / K8s", "Yes / router", "vLLM Docker", "Yes / serve", "Yes", "Manual"],
                ["REST API", "mineru-api", "via vLLM", "docling-serve", "Multiple", "marker_server"],
                ["Production maturity", "Rapidly maturing", "Growing", "Enterprise-grade", "Mature", "Good"],
                ["Long-term support", "OpenDataLab", "Datalab", "IBM Research", "Baidu", "Datalab/GPL"],
            ],
            col_widths=[3.2 * cm, 2.5 * cm, 2.3 * cm, 2.5 * cm, 2.5 * cm, 2.5 * cm],
        )
    )
    s.append(PageBreak())

    # 10 Use cases
    s.append(P("10. Best Use Cases by Industry", "h1", st))
    s.append(
        table(
            [
                ["Domain", "Recommended", "Runner-up"],
                ["Banking / Insurance", "Docling / MinerU", "Docling for MIT audit; MinerU for forms"],
                ["Healthcare / Government", "Docling", "PaddleOCR (CPU edge)"],
                ["Legal / Research Papers", "MinerU", "Marker"],
                ["Books / Education", "Marker", "MinerU"],
                ["Invoices / Forms", "MinerU (high effort)", "Docling"],
                ["Receipts / Mobile OCR", "PaddleOCR", "Surya"],
                ["RAG / Knowledge Extraction", "Docling", "MinerU"],
                ["Enterprise OCR engine", "PaddleOCR", "Docling"],
            ],
            col_widths=[4.5 * cm, 4.5 * cm, 8.5 * cm],
        )
    )
    s.append(PageBreak())

    # 11 Roadmap
    s.append(P("11. Future Roadmap", "h1", st))
    roadmap = [
        ("MinerU", "3.4 (Jun 2026): PP-OCRv6, hybrid effort levels. ACL 2026 paper. Outlook: excellent."),
        ("Docling", "Heron default, MCP server, VLM table (OTS) in progress. IBM-backed. Outlook: excellent."),
        ("PaddleOCR", "PaddleOCR-VL-1.6 at 96.3% OmniDocBench. Outlook: excellent."),
        ("Surya", "Surya 2 unified VLM (May 2025). Chandra successor at Datalab. Outlook: good."),
        ("Marker", "Maintenance continues; Chandra for higher accuracy. GPL friction remains."),
    ]
    for name, text in roadmap:
        s.append(P(f"<b>{name}:</b> {text}", "body", st))

    s.append(PageBreak())

    # 12 Final Ranking
    s.append(P("12. Final Ranking", "h1", st))
    s.append(P("Weights: OCR 25% · Layout 20% · Tables 20% · Reading Order 10% · Speed 10% · Deploy 5% · Production 5% · Community 5%", "small", st))
    s.append(Spacer(1, 0.2 * cm))
    s.append(
        table(
            [
                ["Rank", "Framework", "Score", "OCR", "Layout", "Table", "RO", "Speed", "Deploy", "Prod", "Comm"],
                ["1", "MinerU 2.5 Hybrid Med.", "92.3", "95", "94", "92", "88", "90", "85", "90", "95"],
                ["2", "IBM Docling", "87.1", "82", "88", "90", "85", "88", "92", "93", "88"],
                ["3", "PaddleOCR PP-StructV3", "86.1", "94", "86", "75", "70", "92", "95", "94", "95"],
                ["4", "Marker", "80.9", "82", "80", "78", "75", "95", "78", "72", "85"],
                ["5", "Surya Document OCR 2", "79.1", "84", "82", "72", "65", "88", "80", "78", "82"],
            ],
            col_widths=[1 * cm, 3.8 * cm, 1.2 * cm, 1 * cm, 1 * cm, 1 * cm, 0.9 * cm, 1 * cm, 1 * cm, 1 * cm, 1 * cm],
        )
    )
    s.append(Spacer(1, 0.4 * cm))
    s.append(P("<b>Best Choice:</b> MinerU 2.5 — hybrid-engine --effort medium", "h2", st))
    s.append(P("<b>Runner-up:</b> IBM Docling — Standard PDF Pipeline + TableFormer accurate mode", "h2", st))
    s.append(Spacer(1, 0.2 * cm))
    s.append(P("<b>Selection Guide:</b>", "h3", st))
    guide = [
        "MinerU — highest parsing accuracy, multi-format, production hybrid throughput.",
        "Docling — MIT license, modular CPU-first pipelines, enterprise RAG integration.",
        "PaddleOCR — OCR engine, edge/mobile, custom training, KIE (PP-ChatOCRv4).",
        "Marker — fastest bulk PDF→Markdown for books/papers (GPL acceptable).",
        "Surya — lightweight embeddable OCR+layout VLM layer in custom pipelines.",
    ]
    for g in guide:
        s.append(P(f"• {g}", "bullet", st))

    s.append(Spacer(1, 0.6 * cm))
    s.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cbd5e0")))
    s.append(
        P(
            f"<i>Report generated {today}. Sources: opendatalab/MinerU, docling-project/docling, "
            "datalab-to/surya, datalab-to/marker, PaddlePaddle/PaddleOCR, OmniDocBench v1.6, "
            "arXiv papers, and local emergency_hotlines benchmark.</i>",
            "small",
            st,
        )
    )
    return s


def main() -> None:
    st = styles()
    doc = SimpleDocTemplate(
        str(OUTPUT_PDF),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title="Enterprise OCR Framework Evaluation Report",
        author="OCR Evaluation Project",
    )

    def footer(canvas, doc_):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#718096"))
        canvas.drawString(1.8 * cm, 1.2 * cm, "Enterprise OCR & Document Intelligence — Framework Evaluation")
        canvas.drawRightString(A4[0] - 1.8 * cm, 1.2 * cm, f"Page {doc_.page}")
        canvas.restoreState()

    doc.build(build_story(st), onFirstPage=footer, onLaterPages=footer)
    print(f"PDF written to: {OUTPUT_PDF}")


if __name__ == "__main__":
    main()
