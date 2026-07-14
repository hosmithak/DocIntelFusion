"""MinerU backend — direct in-process classify + hybrid doc_analyze."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from docintel_fusion.backends.availability import framework_available
from docintel_fusion.backends.base import AdapterResult


class _TableHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[str]] = []
        self._current: list[str] = []
        self._cell = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self._current = []
        elif tag in ("td", "th"):
            self._cell = ""

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th"):
            self._current.append(self._cell.strip())
        elif tag == "tr" and self._current:
            self.rows.append(self._current)

    def handle_data(self, data: str) -> None:
        self._cell += data


def _html_to_rows(html: str) -> list[list[str]]:
    if not html or "<table" not in html.lower():
        return []
    parser = _TableHTMLParser()
    try:
        parser.feed(html)
    except Exception:
        return []
    return parser.rows


def _collect_span_html(block: dict) -> str:
    parts: list[str] = []
    for line in block.get("lines") or []:
        for span in line.get("spans") or []:
            html = span.get("html") or ""
            if html:
                parts.append(html)
    return "".join(parts)


def _collect_block_text(block: dict) -> str:
    parts: list[str] = []
    for line in block.get("lines") or []:
        for span in line.get("spans") or []:
            content = span.get("content") or ""
            if content:
                parts.append(content)
    for sub in block.get("blocks") or []:
        sub_text = _collect_block_text(sub)
        if sub_text:
            parts.append(sub_text)
    return " ".join(parts).strip()


def _extract_tables_from_page(page: dict) -> list[dict]:
    tables: list[dict] = []
    page_idx = page.get("page_idx", 0)
    for block in page.get("para_blocks", []) or page.get("preproc_blocks", []):
        if block.get("type") != "table":
            continue
        html = _collect_span_html(block)
        for sub in block.get("blocks") or []:
            if not html:
                html = _collect_span_html(sub)
        rows = _html_to_rows(html)
        tables.append({
            "page": page_idx,
            "html": html,
            "bbox": block.get("bbox", []),
            "rows": rows,
        })
    return tables


class MinerUBackend:
    framework = "mineru"
    stages = ("router", "layout", "ocr", "tables", "formulas", "vlm", "export")

    def available(self) -> bool:
        return framework_available("mineru")

    def classify(self, source_path: str | Path) -> str | None:
        if not self.available():
            return None
        try:
            from mineru.utils.pdf_classify import classify

            return classify(Path(source_path).read_bytes())
        except Exception:
            return None

    def convert_hybrid(self, source_path: str | Path, *, effort: str = "medium") -> AdapterResult:
        if not self.available():
            return AdapterResult(framework=self.framework, success=False, error="mineru not installed")
        try:
            from mineru.backend.hybrid.hybrid_analyze import doc_analyze
            from mineru.backend.vlm.vlm_middle_json_mkcontent import union_make
            from mineru.data.data_reader_writer import DummyDataWriter
            from mineru.utils.enum_class import MakeMode

            pdf_bytes = Path(source_path).read_bytes()
            middle_json, _model_list = doc_analyze(
                pdf_bytes,
                image_writer=DummyDataWriter(),
                backend="transformers",
                parse_method="auto",
                inline_formula_enable=True,
                effort=effort,
            )
            return self._adapter_from_middle_json(middle_json, union_make, MakeMode)
        except Exception as exc:
            return AdapterResult(framework=self.framework, success=False, error=str(exc))

    def convert_pipeline(
        self,
        source_path: str | Path,
        *,
        parse_method: str = "auto",
        formula_enable: bool = False,
        table_enable: bool = True,
    ) -> AdapterResult:
        """MinerU pipeline (PP-OCR + layout) — faster on CPU than Marker full Surya OCR."""
        if not self.available():
            return AdapterResult(framework=self.framework, success=False, error="mineru not installed")
        try:
            from mineru.backend.pipeline.pipeline_analyze import (
                doc_analyze_streaming as pipeline_doc_analyze_streaming,
            )
            from mineru.backend.pipeline.pipeline_middle_json_mkcontent import union_make as pipeline_union_make
            from mineru.data.data_reader_writer import DummyDataWriter
            from mineru.utils.enum_class import MakeMode

            pdf_bytes = Path(source_path).read_bytes()
            image_writer = DummyDataWriter()
            middle_holder: dict[str, Any] = {}

            def on_doc_ready(_doc_index: int, _model_list: Any, middle_json: dict, ocr_enable: bool) -> None:
                middle_holder["json"] = middle_json
                middle_holder["ocr"] = ocr_enable

            pipeline_doc_analyze_streaming(
                [pdf_bytes],
                [image_writer],
                ["en"],
                on_doc_ready,
                parse_method=parse_method,
                formula_enable=formula_enable,
                table_enable=table_enable,
                client_side_output_generation=False,
            )
            middle_json = middle_holder.get("json")
            if not middle_json:
                return AdapterResult(framework=self.framework, success=False, error="pipeline produced no output")
            result = self._adapter_from_middle_json(middle_json, pipeline_union_make, MakeMode)
            if middle_holder.get("ocr"):
                result.classify = "ocr"
            return result
        except Exception as exc:
            return AdapterResult(framework=self.framework, success=False, error=str(exc))

    def _adapter_from_middle_json(self, middle_json: dict, union_make: Any, make_mode: Any) -> AdapterResult:
        from mineru.utils.enum_class import MakeMode

        pdf_info = middle_json.get("pdf_info", [])
        markdown = union_make(pdf_info, MakeMode.MM_MD, img_buket_path="")
        content_list = union_make(pdf_info, MakeMode.CONTENT_LIST, img_buket_path="")

        blocks, tables, figures = [], [], []
        for page in pdf_info:
            page_idx = page.get("page_idx", 0)
            tables.extend(_extract_tables_from_page(page))
            for block in page.get("para_blocks", []) or page.get("preproc_blocks", []):
                btype = block.get("type", "text")
                if btype == "table":
                    continue
                text = _collect_block_text(block)
                entry = {
                    "text": text.strip(),
                    "label": btype,
                    "page": page_idx,
                    "bbox": block.get("bbox", []),
                }
                if btype in ("image", "figure"):
                    figures.append({
                        "page": page_idx,
                        "caption": text[:80] or "Figure",
                        "bbox": block.get("bbox", []),
                    })
                elif text.strip():
                    blocks.append(entry)

        return AdapterResult(
            framework=self.framework,
            success=bool(blocks or tables or markdown),
            markdown=markdown,
            blocks=blocks,
            tables=tables,
            figures=figures,
            content_list=content_list if isinstance(content_list, list) else [],
            classify="ocr" if middle_json.get("_ocr_enable") else "txt",
            raw={"middle_json": middle_json},
        )
