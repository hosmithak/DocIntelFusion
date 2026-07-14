"""Surya/dococr backend — direct in-process column-split and VLM fallback."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from docintel_fusion.backends.availability import framework_available
from docintel_fusion.backends.base import AdapterResult


class SuryaBackend:
    framework = "surya"
    stages = ("multi_column", "vlm_fallback", "hard_blocks")

    def available(self) -> bool:
        return framework_available("surya")

    def convert(self, source_path: str | Path, *, mode: str = "auto") -> AdapterResult:
        if not self.available():
            return AdapterResult(framework=self.framework, success=False, error="dococr (surya) not installed")
        try:
            from dococr.input.load import load_from_file
            from dococr.scripts.ocr_pipeline import resolve_ocr_mode, run_ocr_pages

            path = str(source_path)
            resolved = resolve_ocr_mode(mode, path)
            lowres, _ = load_from_file(path, dpi=96)
            highres, _ = load_from_file(path, dpi=192)

            manager = None
            if resolved != "pdf_text":
                from dococr.inference import InferenceManager

                manager = InferenceManager(lazy=False)

            pages = run_ocr_pages(lowres, highres, manager, resolved, path)
            blocks: list[dict[str, Any]] = []
            tables: list[dict[str, Any]] = []
            figures: list[dict[str, Any]] = []

            for pi, page in enumerate(pages):
                for block in page.blocks:
                    if block.skipped:
                        continue
                    entry = {
                        "text": block.html or "",
                        "label": block.label,
                        "page": pi,
                        "bbox": block.polygon,
                        "confidence": block.confidence,
                    }
                    label = block.label.lower()
                    if label == "table":
                        tables.append({"page": pi, "html": block.html, "rows": []})
                    elif label in ("picture", "figure"):
                        figures.append({"page": pi, "caption": "Figure"})
                    else:
                        blocks.append(entry)

            return AdapterResult(
                framework=self.framework,
                success=bool(blocks or tables or figures),
                blocks=blocks,
                tables=tables,
                figures=figures,
                classify=resolved,
            )
        except Exception as exc:
            return AdapterResult(framework=self.framework, success=False, error=str(exc))
