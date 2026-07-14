"""Marker backend — direct in-process PdfConverter (pdftext + DistilBERT gate)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from docintel_fusion.backends.availability import framework_available
from docintel_fusion.backends.base import AdapterResult


def _child_text(block: Any) -> str:
    raw = getattr(block, "raw_text", None)
    if callable(raw):
        raw = raw() if raw else ""
    txt = raw if raw else getattr(block, "text", "") or ""
    if callable(txt):
        txt = txt() if txt else ""
    return str(txt).strip()


class MarkerBackend:
    framework = "marker"
    stages = ("fast_path", "quality_gate", "table_detection")
    _converter: Any = None

    def available(self) -> bool:
        return framework_available("marker")

    def _get_converter(self) -> Any:
        if self._converter is not None:
            return self._converter
        from marker.config.parser import ConfigParser
        from marker.converters.pdf import PdfConverter
        from marker.models import create_model_dict

        config = {"output_format": "markdown", "disable_multiprocessing": True}
        parser = ConfigParser(config)
        self._converter = PdfConverter(
            config=parser.generate_config_dict(),
            artifact_dict=create_model_dict(),
            processor_list=parser.get_processors(),
            renderer=parser.get_renderer(),
        )
        return self._converter

    def convert_pdf(self, source_path: str | Path) -> AdapterResult:
        if not self.available():
            return AdapterResult(framework=self.framework, success=False, error="marker-pdf not installed")
        try:
            from marker.output import text_from_rendered
            from marker.schema import BlockTypes

            path = str(source_path)
            converter = self._get_converter()
            # Single pipeline pass — build_document was previously invoked twice.
            document = converter.build_document(path)
            renderer = converter.resolve_dependencies(converter.renderer)
            rendered = renderer(document)
            text, _fmt, _images = text_from_rendered(rendered)

            blocks: list[dict[str, Any]] = []
            tables: list[dict[str, Any]] = []
            method = "unknown"
            try:
                method = getattr(document, "text_extraction_method", "unknown")
                if callable(method):
                    method = "unknown"
                for page in document.pages:
                    for block in page.children:
                        txt = _child_text(block)
                        if txt:
                            blocks.append({
                                "text": txt,
                                "label": str(getattr(block, "block_type", "text")),
                                "page": getattr(page, "page_id", 0),
                            })
                for tbl in document.contained_blocks((BlockTypes.Table,)):
                    tables.append({
                        "html": str(getattr(tbl, "html", "") or ""),
                        "page": getattr(tbl, "page_id", 0),
                    })
            except Exception:
                pass

            if not text and blocks:
                text = "\n\n".join(b["text"] for b in blocks)

            if not text and not blocks:
                return AdapterResult(framework=self.framework, success=False, error="marker produced no output")

            is_pdftext = method == "pdftext" or (method == "unknown" and bool(text))
            return AdapterResult(
                framework=self.framework,
                success=True,
                markdown=text,
                blocks=blocks,
                tables=[{"rows": [], "html": t.get("html", ""), "page": t.get("page", 0)} for t in tables],
                classify="pdftext" if is_pdftext else "surya",
            )
        except Exception as exc:
            return AdapterResult(framework=self.framework, success=False, error=str(exc))
