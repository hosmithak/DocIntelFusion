# Implementation Roadmap

Each phase must be fully working before the next begins.

## Phase 1 — Architecture ✅

- [x] System architecture document
- [x] Evaluation insights mapped to design decisions
- [x] Weakness mitigation matrix
- [x] Project folder structure
- [x] Default YAML configuration

## Phase 2 — Interfaces ✅

- [x] `PipelineStage` base protocol
- [x] 14 stage-specific protocols (loader, classifier, router, layout, OCR, etc.)
- [x] `PipelineContext` shared state object
- [x] `ModelRegistry` for plug-and-play models
- [x] Pydantic domain types with provenance tracking

## Phase 3 — Router ✅

- [x] `HeuristicDocumentClassifier`
- [x] `IntelligentPipelineRouter` with mode-specific stage lists
- [x] `FusionPipeline` orchestrator
- [x] CLI: `docintel plan`, `docintel convert`, `docintel stack-status`
- [x] FastAPI upload UI + `?stack=true` real-stack mode

## Phase 4 — Real DL Stack Integration ✅

Direct invocation of reference frameworks (not reimplemented heuristics):

| Stage | Framework | Backend |
|-------|-----------|---------|
| Input | Docling | `backends/docling.py` |
| Fast path | Marker pdftext | `backends/marker.py` |
| Router | MinerU classify | `backends/mineru.py` |
| Layout + OCR | MinerU hybrid | `backends/mineru.py` |
| OCR fallback | PaddleOCR | `backends/paddleocr.py` |
| Quality gate | Marker DistilBERT | `backends/marker.py` |
| Tables | MinerU + Docling + Paddle | `backends/fusion_stack.py` |
| Cell refine | Paddle RT-DETR-L | `backends/paddleocr.py` |
| Formulas | MinerU + Paddle | hybrid scripts |
| Hard blocks | MinerU VLM → Surya | `backends/surya.py` |
| Multi-column | Surya columns | `backends/surya.py` |
| Structure | Docling graph | `backends/docling.py` |
| Export | MinerU content_list + MD | `backends/adapter_context.py` |

- [x] `FusionStackOrchestrator` blueprint wiring
- [x] Subprocess adapters into each framework `.venv`
- [x] `--stack` CLI flag and `use_real_stacks` config
- [x] `/api/stack/status` endpoint
- [ ] End-to-end benchmark on all 21 test PDFs in stack mode

## Phase 5 — Heuristic Fast Path ✅ (default mode)

Lightweight pdfplumber/RapidOCR pipeline for speed when `use_real_stacks: false`:

- [x] Layout, OCR, tables, figures, validation heuristics
- [x] 62+ tests including sample files and edge cases

## Phase 6 — Tables 🔲 (stack mode benchmark)

- [ ] Cross-validated table merge tuning
- [ ] Benchmark on `emergency_hotlines.pdf` — target ≥95% strict pairing in stack mode

## Phase 7 — Validation 🔲

- [x] Phone, email, date validators (heuristic mode)
- [ ] Stack-mode validation against reference outputs

## Phase 8 — VLM Fallback 🔲

- [x] Surya block/column adapters wired
- [ ] Auto-invoke Surya on low-confidence regions without `force_full`

## Phase 9 — Benchmarking 🔲

- [ ] Reproduce comparison vs MinerU, Docling, Marker, PaddleOCR, Surya
- [ ] Metrics: accuracy, speed, GPU memory, per-stage latency
- [ ] Publish results alongside evaluation report

## Phase 10 — Optimization & Enterprise 🔲

- [ ] ONNX export path
- [ ] Quantization support
- [ ] Streaming page processing
- [ ] docling-serve + MCP compatibility
- [ ] Docker + Kubernetes manifests
- [ ] Prometheus metrics
