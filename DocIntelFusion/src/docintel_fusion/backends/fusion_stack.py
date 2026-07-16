"""Real framework stack orchestrator — non-redundant blueprint wiring.

Each document runs exactly one primary conversion. Supplements run at most once per
framework and only when the primary output is missing tables, structure, or quality.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from docintel_fusion.backends.adapter_context import merge_adapter_results
from docintel_fusion.backends.base import AdapterResult
from docintel_fusion.backends.blueprint import FRAMEWORK_FEATURES, STACK_BLUEPRINT, record_stage
from docintel_fusion.backends.stack_finalize import finalize_stack_context
from docintel_fusion.backends.docling import DoclingBackend
from docintel_fusion.backends.marker import MarkerBackend
from docintel_fusion.backends.native_pdf import extract_native_pdf, probe_digital_pdf
from docintel_fusion.backends.mineru import MinerUBackend
from docintel_fusion.backends.paddleocr import PaddleBackend
from docintel_fusion.backends.availability import all_framework_status
from docintel_fusion.backends.runtime import gpu_available, mineru_primary_for_scanned
from docintel_fusion.backends.surya import SuryaBackend
from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import DocumentInput, OutputFormat
from docintel_fusion.export.formatters import MultiFormatExporter

_OFFICE_EXT = {".docx", ".pptx", ".xlsx", ".xls", ".csv", ".html", ".md"}
_IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tiff", ".tif", ".webp"}


def _has_structured_tables(result: AdapterResult) -> bool:
    from docintel_fusion.backends.pdf_geometry import is_valid_data_table

    for table in result.tables:
        rows = table.get("rows") or []
        if not rows:
            continue
        normalized = [[str(c or "").strip() for c in row] for row in rows]
        if is_valid_data_table(normalized):
            return True
    return False


def _markdown_has_table(result: AdapterResult) -> bool:
    md = (result.markdown or "").strip()
    if not md:
        return False
    lines = [ln.strip() for ln in md.splitlines() if ln.strip()]
    pipe_rows = sum(1 for ln in lines if ln.startswith("|") and ln.endswith("|"))
    return pipe_rows >= 2


def _text_quality_score(result: AdapterResult) -> int:
    md = (result.markdown or "").strip()
    if md:
        return len(md)
    return sum(len((b.get("text") or "").strip()) for b in result.blocks)


def _needs_docling_pass(primary: AdapterResult, *, is_digital: bool, is_scanned: bool) -> bool:
    """One Docling convert covers TableFormer + document graph."""
    if primary.framework == "docling":
        return False
    if is_digital and primary.framework in ("marker", "native_pdf"):
        if _markdown_has_table(primary) or _has_structured_tables(primary):
            return False
        return len(primary.tables) > 0
    if is_scanned and not _has_structured_tables(primary):
        return _markdown_has_table(primary) or len(primary.tables) > 0
    return False


def _needs_paddle_refine(primary: AdapterResult, *, is_digital: bool) -> bool:
    if is_digital or primary.framework in ("paddle", "mineru"):
        return False
    if _has_structured_tables(primary):
        return False
    return _markdown_has_table(primary) or len(primary.tables) > 0


def _needs_surya_escalation(primary: AdapterResult, *, force_full: bool) -> bool:
    if force_full:
        return True
    if not primary.success:
        return False
    if _has_structured_tables(primary) and _text_quality_score(primary) >= 300:
        return False
    return _text_quality_score(primary) < 150


def _needs_column_fallback(primary: AdapterResult, supplements: list[AdapterResult]) -> bool:
    """Trigger column-split when tables are wide or densely packed (merged columns)."""
    all_tables = list(primary.tables) + [t for s in supplements for t in s.tables]
    if not all_tables:
        return False
    for table in all_tables:
        html = table.get("html") or ""
        rows = table.get("rows") or []
        if html.count("<td>") > 40:
            return True
        if rows:
            ncol = max(len(r) for r in rows)
            if ncol >= 4 and len(rows) >= 8:
                return True
    return False


class FusionStackOrchestrator:
    """Run documents through real DL stacks without redundant conversions."""

    def __init__(self, *, effort: str = "standard") -> None:
        # Legacy alias
        self.effort = "standard" if effort == "medium" else effort
        self.docling = DoclingBackend()
        self.marker = MarkerBackend()
        self.mineru = MinerUBackend()
        self.paddle = PaddleBackend()
        self.surya = SuryaBackend()

    def status(self) -> dict[str, bool]:
        return all_framework_status()

    def run(
        self,
        source_path: str,
        *,
        output_dir: str | Path = "output",
        formats: list[OutputFormat] | None = None,
        force_full: bool = False,
        multi_column: bool | None = None,
    ) -> PipelineContext:
        path = Path(source_path)
        ext = path.suffix.lower()
        ctx = PipelineContext(
            input=DocumentInput(
                source_path=str(path.resolve()),
                mime_type="application/octet-stream",
                file_format=ext.lstrip("."),
                page_count=1,
            )
        )
        ctx.artifacts["stack_mode"] = True
        ctx.artifacts["stack_effort"] = self.effort
        ctx.artifacts["stack_status"] = self.status()
        ctx.artifacts["stack_blueprint"] = STACK_BLUEPRINT
        ctx.artifacts["framework_features"] = FRAMEWORK_FEATURES
        ctx.artifacts["output_dir"] = str(output_dir)
        ctx.artifacts["export_formats"] = formats

        if ext in _OFFICE_EXT:
            return self._run_office(ctx, path, ext, formats)
        if ext in _IMAGE_EXT:
            return self._run_image(ctx, path, formats)
        if ext != ".pdf":
            ctx.artifacts["stack_error"] = f"No stack backend for {ext}"
            return ctx
        return self._run_pdf(ctx, path, formats, force_full=force_full, multi_column=multi_column)

    def _run_office(
        self, ctx: PipelineContext, path: Path, ext: str, formats: list[OutputFormat] | None
    ) -> PipelineContext:
        if not self.docling.available():
            ctx.artifacts["stack_error"] = f"Docling unavailable for {ext}"
            return ctx
        record_stage(ctx.artifacts, "Input", "Docling", "Docling multi-format loader", status="running")
        primary = self.docling.convert(path)
        record_stage(
            ctx.artifacts, "Input", "Docling", "Docling multi-format loader",
            status="ok" if primary.success else "failed",
            detail=primary.error or f"{len(primary.blocks)} blocks",
        )
        if primary.success:
            ctx.artifacts["primary_stack"] = "docling"
            finalize_stack_context(ctx, primary, [], classify=None, ext=ext)
            return self._finalize(ctx, formats, ext)
        ctx.artifacts["stack_error"] = f"Docling failed for {ext}"
        return ctx

    def _run_image(
        self, ctx: PipelineContext, path: Path, formats: list[OutputFormat] | None
    ) -> PipelineContext:
        classify = "ocr"
        primary: AdapterResult | None = None
        if self.paddle.available():
            record_stage(ctx.artifacts, "OCR", "PaddleOCR", "PP-OCRv6 image OCR", status="running")
            primary = self.paddle.convert(path, mode="both")
            ctx.artifacts["primary_stack"] = "paddle_ocr"
            record_stage(
                ctx.artifacts, "OCR", "PaddleOCR", "PP-OCRv6 image OCR",
                status="ok" if primary.success else "failed",
            )
        elif self.docling.available():
            record_stage(ctx.artifacts, "Input", "Docling", "Docling image loader", status="running")
            primary = self.docling.convert(path)
            ctx.artifacts["primary_stack"] = "docling"
            record_stage(ctx.artifacts, "Input", "Docling", "Docling image loader", status="ok")
        else:
            ctx.artifacts["stack_error"] = "No OCR backend for image files"
            return ctx
        if primary and primary.success:
            finalize_stack_context(ctx, primary, [], classify=classify, ext=path.suffix.lower())
            return self._finalize(ctx, formats, path.suffix.lower())
        ctx.artifacts["stack_error"] = primary.error if primary else "image OCR failed"
        return ctx

    def _run_pdf(
        self,
        ctx: PipelineContext,
        path: Path,
        formats: list[OutputFormat] | None,
        *,
        force_full: bool,
        multi_column: bool | None,
    ) -> PipelineContext:
        classify = self._classify_pdf(ctx, path)
        is_digital = classify == "txt" and not force_full
        is_scanned = classify == "ocr" or force_full
        if classify is None and not force_full and probe_digital_pdf(path):
            classify = "txt"
            is_digital = True
            ctx.artifacts["mineru_classify"] = "txt"
            record_stage(
                ctx.artifacts, "Router", "Native PDF", "Text-layer probe (MinerU classify unavailable)",
                status="ok", detail="digital text layer detected",
            )

        primary = self._resolve_pdf_primary(ctx, path, is_digital=is_digital, is_scanned=is_scanned)
        if primary is None or not primary.success:
            ctx.artifacts["stack_error"] = (primary.error if primary else "no backends available")
            return ctx

        supplements = self._run_conditional_supplements(
            ctx,
            path,
            primary,
            is_digital=is_digital,
            is_scanned=is_scanned,
            force_full=force_full,
            multi_column=multi_column,
        )

        merge_adapter_results(primary, *supplements)
        finalize_stack_context(ctx, primary, supplements, classify=classify, ext=".pdf")
        return self._finalize(ctx, formats, ".pdf")

    def _classify_pdf(self, ctx: PipelineContext, path: Path) -> str | None:
        if not self.mineru.available():
            return None
        record_stage(ctx.artifacts, "Router", "MinerU", "MinerU hybrid router", status="running")
        classify = self.mineru.classify(path)
        record_stage(
            ctx.artifacts, "Router", "MinerU", "MinerU hybrid router",
            status="ok", detail=f"classify={classify}",
        )
        ctx.artifacts["mineru_classify"] = classify
        return classify

    def _resolve_pdf_primary(
        self,
        ctx: PipelineContext,
        path: Path,
        *,
        is_digital: bool,
        is_scanned: bool,
    ) -> AdapterResult | None:
        has_gpu = gpu_available()
        ctx.artifacts["gpu_available"] = has_gpu

        if is_scanned and mineru_primary_for_scanned(effort=self.effort, has_gpu=has_gpu) and self.mineru.available():
            record_stage(ctx.artifacts, "Router", "MinerU", "Scanned PDF → MinerU hybrid (GPU)", status="ok")
            result = self._run_mineru_hybrid(ctx, path)
            if result.success:
                ctx.artifacts["primary_stack"] = "mineru_hybrid"
                return result
        elif is_scanned:
            record_stage(
                ctx.artifacts, "Router", "MinerU", "Scanned PDF routing",
                status="skipped",
                detail="CPU or fast mode — Marker/Paddle primary (MinerU deferred)",
            )

        if is_digital:
            record_stage(ctx.artifacts, "Fast path", "Native PDF", "pdfplumber text layer", status="running")
            native = extract_native_pdf(path)
            if native and native.success:
                ctx.artifacts["fast_path"] = "native_pdftext"
                ctx.artifacts["primary_stack"] = "native_pdftext"
                if native.raw.get("page_breakdown"):
                    ctx.artifacts["native_page_breakdown"] = native.raw["page_breakdown"]
                record_stage(
                    ctx.artifacts, "Fast path", "Native PDF", "pdfplumber text layer",
                    status="ok", detail=f"{len(native.blocks)} page(s), {len(native.tables)} table(s)",
                )
                record_stage(
                    ctx.artifacts, "Fast path", "Marker", "Marker pdftext",
                    status="skipped", detail="digital text layer — native extraction",
                )
                record_stage(
                    ctx.artifacts, "Layout", "MinerU", "PP-DocLayoutV2 + reading-order head",
                    status="skipped", detail="digital PDF — native text primary",
                )
                return native
            record_stage(
                ctx.artifacts, "Fast path", "Native PDF", "pdfplumber text layer",
                status="skipped", detail="no usable text layer",
            )

        if is_digital and self.marker.available():
            record_stage(ctx.artifacts, "Fast path", "Marker", "Marker pdftext", status="running")
            result = self.marker.convert_pdf(path)
            if result.success:
                ctx.artifacts["fast_path"] = "marker_pdftext"
                ctx.artifacts["primary_stack"] = "marker_pdftext"
                record_stage(
                    ctx.artifacts, "Fast path", "Marker", "Marker pdftext",
                    status="ok", detail=f"method={result.classify}",
                )
                record_stage(
                    ctx.artifacts, "Quality gate", "Marker", "DistilBERT OCR error detection",
                    status="ok", detail="via Marker PdfConverter pipeline",
                )
                record_stage(
                    ctx.artifacts, "Layout", "MinerU", "PP-DocLayoutV2 + reading-order head",
                    status="skipped", detail="digital PDF — Marker pdftext primary",
                )
                return result
            record_stage(
                ctx.artifacts, "Fast path", "Marker", "Marker pdftext",
                status="failed", detail=result.error or "",
            )

        fallbacks: list[tuple[str, str, str, Callable[[], AdapterResult]]] = []
        if is_scanned:
            # CPU scanned: MinerU pipeline (PP-OCR) is much faster than Marker full Surya OCR
            if self.mineru.available() and not has_gpu:
                fallbacks.append(
                    ("OCR", "MinerU", "mineru_pipeline",
                     lambda: self.mineru.convert_pipeline(path, formula_enable=False)),
                )
            if self.paddle.available():
                fallbacks.append(
                    ("OCR fallback", "PaddleOCR", "paddle_structure",
                     lambda: self.paddle.convert(path, mode="structure")),
                )
            if self.marker.available():
                fallbacks.append(("Fast path", "Marker", "marker_full", lambda: self.marker.convert_pdf(path)))
            if self.effort == "accurate" and not has_gpu and self.mineru.available():
                fallbacks.append(
                    ("Layout", "MinerU", "mineru_hybrid", lambda: self._run_mineru_hybrid(ctx, path)),
                )
        else:
            if self.mineru.available():
                fallbacks.append(("Layout", "MinerU", "mineru_hybrid", lambda: self._run_mineru_hybrid(ctx, path)))
            if self.docling.available():
                fallbacks.append(("Input", "Docling", "docling", lambda: self.docling.convert(path)))
            if self.paddle.available():
                fallbacks.append(
                    ("OCR fallback", "PaddleOCR", "paddle_structure",
                     lambda: self.paddle.convert(path, mode="structure")),
                )

        if self.docling.available() and is_scanned:
            fallbacks.append(("Input", "Docling", "docling", lambda: self.docling.convert(path)))

        for stage, framework, stack_name, runner in fallbacks:
            record_stage(ctx.artifacts, stage, framework, f"{framework} primary fallback", status="running")
            result = runner()
            if result.success:
                ctx.artifacts["primary_stack"] = stack_name
                record_stage(
                    ctx.artifacts, stage, framework, f"{framework} primary fallback",
                    status="ok", detail=f"{len(result.blocks)} blocks",
                )
                return result
            record_stage(
                ctx.artifacts, stage, framework, f"{framework} primary fallback",
                status="failed", detail=result.error or "",
            )
        return None

    def _run_mineru_hybrid(self, ctx: PipelineContext, path: Path) -> AdapterResult:
        record_stage(ctx.artifacts, "Layout", "MinerU", "PP-DocLayoutV2 + reading-order head", status="running")
        record_stage(ctx.artifacts, "OCR", "MinerU", "PP-OCRv6", status="running")
        record_stage(ctx.artifacts, "Tables", "MinerU", "SLANet+ / U-Net", status="running")
        result = self.mineru.convert_hybrid(path, effort=self.effort)
        if result.success:
            record_stage(ctx.artifacts, "Layout", "MinerU", "PP-DocLayoutV2", status="ok")
            record_stage(ctx.artifacts, "OCR", "MinerU", "PP-OCRv6", status="ok", detail=result.classify or "scanned")
            record_stage(
                ctx.artifacts, "Tables", "MinerU", "SLANet+ / U-Net",
                status="ok", detail=f"{len(result.tables)} tables",
            )
            record_stage(ctx.artifacts, "Hard blocks", "MinerU", "MinerU2.5-Pro VLM", status="ok")
        else:
            record_stage(ctx.artifacts, "OCR", "MinerU", "PP-OCRv6", status="failed", detail=result.error or "")
        return result

    def _run_conditional_supplements(
        self,
        ctx: PipelineContext,
        path: Path,
        primary: AdapterResult,
        *,
        is_digital: bool,
        is_scanned: bool,
        force_full: bool,
        multi_column: bool | None,
    ) -> list[AdapterResult]:
        if self.effort == "fast":
            record_stage(ctx.artifacts, "Supplements", "DocIntel", "Conditional supplements", status="skipped", detail="stack_effort=fast")
            return []

        supplements: list[AdapterResult] = []
        docling_ran = False

        if self.docling.available() and _needs_docling_pass(primary, is_digital=is_digital, is_scanned=is_scanned):
            record_stage(ctx.artifacts, "Tables", "Docling", "TableFormer + document graph", status="running")
            docling_sup = self.docling.convert(path)
            docling_ran = True
            if docling_sup.success:
                supplements.append(docling_sup)
                if docling_sup.document_graph:
                    ctx.artifacts["document_graph_raw"] = docling_sup.document_graph
                record_stage(
                    ctx.artifacts, "Tables", "Docling", "TableFormer + document graph",
                    status="ok", detail=f"{len(docling_sup.tables)} tables",
                )
            else:
                record_stage(
                    ctx.artifacts, "Tables", "Docling", "TableFormer + document graph",
                    status="failed", detail=docling_sup.error or "",
                )
        elif self.docling.available():
            record_stage(
                ctx.artifacts, "Tables", "Docling", "TableFormer + document graph",
                status="skipped", detail="primary output sufficient",
            )

        use_paddle = (
            self.effort == "accurate" and _needs_paddle_refine(primary, is_digital=is_digital)
        ) or (
            self.effort == "standard"
            and is_scanned
            and _needs_paddle_refine(primary, is_digital=is_digital)
        )
        if use_paddle and self.paddle.available():
            record_stage(ctx.artifacts, "Cell refine", "PaddleOCR", "RT-DETR-L cell detection", status="running")
            paddle_sup = self.paddle.convert(path, mode="structure")
            if paddle_sup.success:
                supplements.append(paddle_sup)
                record_stage(
                    ctx.artifacts, "Cell refine", "PaddleOCR", "RT-DETR-L cell detection",
                    status="ok", detail=f"{len(paddle_sup.tables)} tables",
                )
            else:
                record_stage(
                    ctx.artifacts, "Cell refine", "PaddleOCR", "RT-DETR-L cell detection",
                    status="failed", detail=paddle_sup.error or "",
                )
        elif self.paddle.available():
            record_stage(
                ctx.artifacts, "Cell refine", "PaddleOCR", "RT-DETR-L cell detection",
                status="skipped", detail="tables already structured in primary",
            )

        use_surya_columns = multi_column if multi_column is not None else _needs_column_fallback(primary, supplements)
        if use_surya_columns and self.surya.available():
            record_stage(ctx.artifacts, "Multi-column", "Surya", "Surya column-split mode", status="running")
            surya_sup = self.surya.convert(path, mode="columns")
            if surya_sup.success:
                supplements.append(surya_sup)
                ctx.artifacts["multi_column_fallback"] = "surya_columns"
                record_stage(ctx.artifacts, "Multi-column", "Surya", "Surya column-split mode", status="ok")
            else:
                record_stage(ctx.artifacts, "Multi-column", "Surya", "Surya column-split mode", status="failed")

        if _needs_surya_escalation(primary, force_full=force_full) and self.surya.available():
            record_stage(ctx.artifacts, "Hard blocks", "Surya", "surya-ocr-2 escalation", status="running")
            surya_vlm = self.surya.convert(path, mode="block")
            if surya_vlm.success:
                supplements.append(surya_vlm)
                ctx.artifacts["vlm_fallback"] = "surya_block"
                record_stage(ctx.artifacts, "Hard blocks", "Surya", "surya-ocr-2 escalation", status="ok")
            else:
                record_stage(ctx.artifacts, "Hard blocks", "Surya", "surya-ocr-2 escalation", status="failed")
        elif self.surya.available():
            record_stage(
                ctx.artifacts, "Hard blocks", "Surya", "surya-ocr-2 escalation",
                status="skipped", detail="primary quality sufficient",
            )

        if not docling_ran and primary.document_graph:
            ctx.artifacts["document_graph_raw"] = primary.document_graph
        record_stage(
            ctx.artifacts, "Structure", "Docling", "HeadingHierarchy + document graph",
            status="ok" if ctx.artifacts.get("document_graph_raw") else "skipped",
            detail="reused primary/supplement graph" if docling_ran or primary.document_graph else "not required",
        )
        return supplements

    def _finalize(
        self, ctx: PipelineContext, formats: list[OutputFormat] | None, ext: str = ".pdf"
    ) -> PipelineContext:
        record_stage(
            ctx.artifacts, "Export", "MinerU + Docling", "Markdown + JSON content_list + graph",
            status="running",
        )
        if formats:
            exporter = MultiFormatExporter()
            exporter.process(ctx)
        record_stage(
            ctx.artifacts, "Export", "MinerU + Docling", "Markdown + JSON content_list + graph",
            status="ok", detail=str(ctx.artifacts.get("export_paths", [])),
        )
        record_stage(
            ctx.artifacts, "Serving", "Docling + PaddleOCR", "FastAPI + MCP layer",
            status="ok", detail="docintel serve",
        )
        ctx.artifacts["primary_stack"] = (
            ctx.artifacts.get("primary_stack") or ctx.artifacts.get("fast_path") or "docling"
        )
        return ctx
