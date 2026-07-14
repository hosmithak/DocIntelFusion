# DocIntel Fusion — System Architecture

> Based on findings from the [OCR Framework Evaluation Report](../../reports/OCR_Framework_Evaluation_Report.pdf) (22 pages, July 2026).

## 1. Problem Statement

Five evaluated frameworks each excel at different tasks but fail on others:

| Framework | Strict Pairing | Primary Weakness |
|-----------|---------------:|------------------|
| MinerU 2.5 | 90.7% | Entity truncation in dense blocks |
| Marker | 60.5% | Column merge on multi-column tables |
| Docling | 16.3% | Table cell misalignment |
| PaddleOCR | 11.6% | Wrong cell assignment |
| Surya | 14.0% | Reading-order failures |

DocIntel Fusion is a **new modular system** that applies the strongest *architectural ideas* without copying any framework's code.

## 2. Design Principles

1. **Best model per stage** — not best framework per document
2. **Route before inference** — classify, then run only needed stages
3. **Ensemble where benchmarks disagree** — especially tables
4. **Quality gates between stages** — reject bad OCR early
5. **VLM as fallback only** — not primary parser (GPU cost control)
6. **Every artifact is provenance-tagged** — page, bbox, confidence, model ID
7. **Interfaces over implementations** — SOLID; swap models without pipeline changes

## 3. Pipeline Stages

```
┌─────────────┐
│ Input Loader│  PDF DOCX PPTX XLSX CSV images
└──────┬──────┘
       ▼
┌──────────────────┐
│ Doc Classifier   │  native/scanned/mixed, language, doc type
└──────┬───────────┘
       ▼
┌──────────────────┐
│ Intelligent Router│  select processing mode + stage list
└──────┬───────────┘
       ▼
┌──────────────────┐     digital PDF? ──► skip OCR (native text path)
│ Layout Detection │     PP-DocLayoutV2 class (primary)
└──────┬───────────┘
       ▼
┌──────────────────┐
│ Reading Order    │  multi-column reconstruction (up to 4 columns)
└──────┬───────────┘
       ▼
┌──────────────────┐
│ OCR (ensemble)   │  primary → fallback → CPU fallback
└──────┬───────────┘
       ▼
┌──────────────────┐
│ OCR Quality Gate │  DistilBERT-class rejection
└──────┬───────────┘
       ▼
┌──────────────────┐
│ Table Pipeline   │  classify → cells → structure → ensemble merge
└──────┬───────────┘
       ▼
┌──────────────────┐
│ Formula / Figure │  optional per route
└──────┬───────────┘
       ▼
┌──────────────────┐     only if confidence < threshold
│ VLM Fallback     │
└──────┬───────────┘
       ▼
┌──────────────────┐
│ Semantic Valid.  │  phone, email, date, table row pairing
└──────┬───────────┘
       ▼
┌──────────────────┐
│ Export           │  MD JSON HTML CSV Excel Document Graph
└──────────────────┘
```

## 4. Model Selection Rationale (from Evaluation)

| Stage | Recommended Model Class | Why (from benchmark) |
|-------|------------------------|----------------------|
| Router | Hybrid classifier | MinerU skips vision on digital PDFs — 100% phone, fast |
| Layout | RT-DETR + reading-order head | MinerU 90.7% strict — best column alignment |
| OCR primary | PP-OCRv6 class | 100% phone accuracy in benchmark |
| OCR fallback | PP-OCRv5_server class | PaddleOCR multilingual strength |
| OCR CPU | RapidOCR class | Docling ran successfully on CPU |
| Quality gate | DistilBERT classifier | Marker rejects bad OCR before export |
| Table wired | U-Net class | MinerU 100% on NCR/GMMA tables |
| Table wireless | SLANet+ class | MinerU wireless table engine |
| Table transformer | TableFormer Accurate | Docling purpose-built for borderless |
| Cell detection | RT-DETR-L class | PaddleOCR pixel-precise cells |
| Table complement | SLANeXt class | PaddleOCR wired/wireless split |
| Multi-column | Column-split algorithm | Surya mode for government forms |
| VLM fallback | 1.2B VLM → 650M prompt VLM | MinerU hard blocks; Surya last resort |
| Validation | Pattern + confidence cross-check | Fixes entity truncation (MinerU's 4 errors) |

## 5. Weakness Mitigation Matrix

| Benchmark Failure | Source Framework | DocIntel Fusion Fix |
|-------------------|------------------|---------------------|
| Column merge | Docling, Marker | Layout RO head + TableFormer cross-check |
| Entity truncation | MinerU | Semantic validation + optional LLM repair |
| Wrong cell | PaddleOCR | RT-DETR cell refine + ensemble vote |
| Missing numbers | Surya | Surya demoted to fallback only |
| Slow digital PDFs | All vision tools | Native text fast path |

## 6. Target Metrics

| Metric | Best Evaluated | DocIntel Fusion Target |
|--------|---------------:|-----------------------:|
| Strict pairing | 90.7% | ≥ 95% |
| Phone accuracy | 100% | 100% |
| 1-page CPU time | ~23s | ~20s (fast path) |
| GPU usage | Always-on VLM | Conditional VLM only |

## 7. Module Boundaries

Each package is independently replaceable:

- `interfaces/` — contracts only (Phase 2 ✅)
- `router/` — classification + routing (Phase 3 ✅)
- `models/layout/` — layout detector implementations (Phase 4)
- `models/ocr/` — OCR engine implementations (Phase 5)
- `models/tables/` — table ensemble (Phase 6)
- `models/validation/` — semantic validators (Phase 7)
- `models/vlm/` — conditional VLM (Phase 8)
- `export/` — output formatters
- `api/` — FastAPI + MCP (Phase 9+)

## 8. Output Schema

Every extracted object carries:

```json
{
  "text": "911",
  "bbox": {"x0": 0, "y0": 0, "x1": 100, "y1": 20, "page": 0},
  "confidence": 0.97,
  "provenance": {"model_id": "ppocr-v6", "stage": "ocr"},
  "validation_score": 1.0
}
```

## 9. Implementation Status

See [roadmap.md](roadmap.md) for phase-by-phase delivery plan.
