# DocIntel Fusion

**A brand-new, modular, self-hosted Document Intelligence platform.**

DocIntel Fusion is **not** a wrapper or fork of MinerU, Docling, Marker, PaddleOCR, or Surya. It is an original open-source architecture that applies the strongest *ideas* identified in our [evaluation report](../reports/OCR_Framework_Evaluation_Report.pdf) — hybrid routing, ensemble tables, OCR quality gates, multi-column reconstruction, and conditional VLM fallback.

## Design Goals

| Goal | How |
|------|-----|
| **Accuracy** | Best model per stage; ensemble + cross-validation on tables |
| **Modularity** | Every pipeline stage is swappable via interfaces |
| **Speed** | Native-text fast path; VLM only when confidence is low |
| **Enterprise** | REST API, CLI, SDK, Docker, MCP, metrics |
| **Open source** | Apache 2.0; local-first; no proprietary APIs required |

## Benchmark Motivation

From `emergency_hotlines.pdf` (43-row ground truth):

| Framework | Strict Pairing | Weakness DocIntel Fusion addresses |
|-----------|---------------:|-------------------------------------|
| MinerU 2.5 | **90.7%** | Entity truncation in dense blocks |
| Marker | 60.5% | Column merge on National Agencies |
| Docling | 16.3% | Table column misalignment |
| PaddleOCR | 11.6% | Cell assignment errors |
| Surya | 14.0% | Reading-order failures |

**Target:** ≥95% strict pairing via ensemble tables, quality gates, and semantic validation.

## Pipeline Overview

```
Input Loader → Document Classifier → Router → Layout → Reading Order
    → OCR (+ ensemble) → Quality Gate → Table Pipeline → Formula
    → Figure Understanding → VLM Fallback (conditional) → Validation
    → Export (MD / JSON / HTML / CSV / Excel / Document Graph)
```

## Project Structure

```
DocIntelFusion/
├── src/docintel_fusion/
│   ├── core/           # Types, context, registry, exceptions
│   ├── interfaces/     # Swappable stage contracts (Phase 2)
│   ├── router/         # Document classification & routing (Phase 3)
│   ├── pipelines/      # Pipeline orchestration
│   ├── models/         # Model implementations (Phases 4–8)
│   ├── export/         # Output formatters
│   ├── api/            # FastAPI service (Phase 9+)
│   └── cli/            # Command-line interface
├── configs/            # YAML pipeline configuration
├── docs/               # Architecture & design documents
├── tests/              # Unit tests
├── benchmarks/         # Comparison harness vs evaluated frameworks
├── examples/           # Usage examples
└── docker/             # Container deployment
```

## Quick Start

```bash
cd DocIntelFusion
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Inspect pipeline plan for a document
docintel plan path/to/document.pdf

# Convert a document (Markdown, JSON, HTML, document graph)
docintel convert path/to/document.pdf -o output/

# Run full pipeline with JSON summary
docintel run path/to/document.pdf -o output/

# Start REST API (requires api extras)
pip install -e ".[api]"
docintel serve --port 8080
# Open http://localhost:8080 — upload UI with blueprint verification

# Benchmark against emergency_hotlines ground truth
python benchmarks/run_benchmark.py

# Run tests
pytest
```

### Benchmark Results (v0.1.0)

On `emergency_hotlines.pdf` (43-row ground truth):

| Metric | DocIntel Fusion |
|--------|----------------:|
| Phone accuracy | **97.7%** |
| Tables recovered | 1 |
| Processing mode | `native_text` (OCR skipped) |
| Validations passed | 95/95 |

## Implementation Phases

| Phase | Status | Deliverable |
|-------|--------|-------------|
| 1 — Architecture | ✅ Done | `docs/architecture.md`, design principles |
| 2 — Interfaces | ✅ Done | All stage protocols in `interfaces/` |
| 3 — Router | ✅ Done | Document classifier + pipeline router |
| 4 — Layout | ✅ Done | `PdfPlumberLayoutDetector` (heuristic; swappable) |
| 5 — OCR | ✅ Done | Native text + optional RapidOCR ensemble |
| 6 — Tables | ✅ Done | pdfplumber + text-grid ensemble |
| 7 — Validation | ✅ Done | Semantic phone/email/date validation |
| 8 — VLM | ✅ Done | Conditional heuristic fallback resolver |
| 9 — API & CLI | ✅ Done | `docintel convert`, FastAPI `/convert` |
| 10 — Benchmarking | ✅ Done | `benchmarks/run_benchmark.py` |
| 11 — Optimization | 🔲 Planned | ONNX, quantization, streaming |

## License

Apache License 2.0 — see [LICENSE](LICENSE).
