"""PaddleOCR backend — direct in-process PaddleOCR + PPStructureV3."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from docintel_fusion.backends.availability import framework_available
from docintel_fusion.backends.base import AdapterResult


class PaddleBackend:
    framework = "paddleocr"
    stages = ("ocr_fallback", "tables", "cell_refine", "formulas")
    _ocr: Any = None
    _structure: Any = None

    def available(self) -> bool:
        return framework_available("paddleocr")

    def _get_ocr(self) -> Any:
        if self._ocr is None:
            from paddleocr import PaddleOCR

            os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
            self._ocr = PaddleOCR(
                device="cpu",
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_textline_orientation=False,
            )
        return self._ocr

    def _get_structure(self) -> Any:
        if self._structure is None:
            from paddleocr import PPStructureV3

            os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
            self._structure = PPStructureV3(
                device="cpu",
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_formula_recognition=False,
            )
        return self._structure

    def convert(self, source_path: str | Path, *, mode: str = "structure") -> AdapterResult:
        if not self.available():
            return AdapterResult(framework=self.framework, success=False, error="paddleocr not installed")
        os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
        try:
            path = str(source_path)
            blocks: list[dict[str, Any]] = []
            tables: list[dict[str, Any]] = []
            markdown_parts: list[str] = []

            if mode in ("ocr", "both"):
                for res in self._get_ocr().predict(path):
                    page = res.json.get("res", {})
                    texts = page.get("rec_texts", [])
                    scores = page.get("rec_scores", [])
                    for i, txt in enumerate(texts):
                        blocks.append({
                            "text": txt,
                            "label": "text",
                            "page": 0,
                            "confidence": scores[i] if i < len(scores) else 0.0,
                        })

            if mode in ("structure", "both"):
                for res in self._get_structure().predict(path):
                    data = res.json.get("res", {})
                    for item in data.get("parsing_res_list", []):
                        label = item.get("block_label", "text")
                        content = item.get("block_content", "")
                        bbox = item.get("block_bbox", [])
                        if label == "table":
                            tables.append({"page": 0, "html": content, "bbox": bbox, "rows": []})
                        else:
                            blocks.append({
                                "text": content,
                                "label": label,
                                "page": 0,
                                "bbox": bbox,
                            })
                    md = res.markdown.get("markdown_texts", "") if hasattr(res, "markdown") else ""
                    if md:
                        markdown_parts.append(md)

            return AdapterResult(
                framework=self.framework,
                success=bool(blocks or tables or markdown_parts),
                markdown="\n\n".join(markdown_parts),
                blocks=blocks,
                tables=tables,
            )
        except Exception as exc:
            return AdapterResult(framework=self.framework, success=False, error=str(exc))
