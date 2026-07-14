"""Docling backend — direct in-process DocumentConverter."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from docintel_fusion.backends.availability import framework_available
from docintel_fusion.backends.base import AdapterResult


def _block_text(item: Any) -> str:
    return str(getattr(item, "text", "") or "").strip()


def _item_page_bbox(item: Any) -> tuple[int, list[float]]:
    prov = item.prov[0] if getattr(item, "prov", None) else None
    page = (prov.page_no - 1) if prov and prov.page_no else 0
    bbox: list[float] = []
    if prov and hasattr(prov.bbox, "as_tuple"):
        bbox = list(prov.bbox.as_tuple())
    return page, bbox


class DoclingBackend:
    framework = "docling"
    stage = "input_loader"

    def available(self) -> bool:
        return framework_available("docling")

    def convert(self, source_path: str | Path) -> AdapterResult:
        if not self.available():
            return AdapterResult(framework=self.framework, success=False, error="docling not installed")
        try:
            from docling.document_converter import DocumentConverter
            from docling_core.types.doc import PictureItem, TableItem, TextItem

            path = Path(source_path)
            converter = DocumentConverter()
            result = converter.convert(path)
            doc = result.document
            graph = doc.export_to_dict()
            blocks, tables, figures = [], [], []

            for item, _level in doc.iterate_items():
                page, bbox = _item_page_bbox(item)
                if isinstance(item, TextItem):
                    text = _block_text(item)
                    if text:
                        blocks.append({
                            "text": text,
                            "label": str(item.label),
                            "page": page,
                            "bbox": bbox,
                        })
                elif isinstance(item, TableItem):
                    try:
                        df = item.export_to_dataframe(doc=doc)
                        rows = [[str(c) for c in row] for row in df.fillna("").values.tolist()]
                        hdr = [str(c) for c in df.columns.tolist()]
                        tables.append({"page": page, "rows": [hdr] + rows, "bbox": bbox})
                    except Exception:
                        tables.append({"page": page, "rows": [], "bbox": bbox})
                elif isinstance(item, PictureItem):
                    fig: dict[str, Any] = {"page": page, "caption": "Figure", "bbox": bbox}
                    try:
                        pil = item.get_image(doc=doc)
                        if pil is not None:
                            import base64
                            import io

                            buf = io.BytesIO()
                            pil.save(buf, format="PNG")
                            fig["image_base64"] = base64.b64encode(buf.getvalue()).decode("ascii")
                            fig["image_mime"] = "image/png"
                    except Exception:
                        pass
                    figures.append(fig)

            return AdapterResult(
                framework=self.framework,
                success=True,
                markdown=doc.export_to_markdown(),
                blocks=blocks,
                tables=tables,
                figures=figures,
                document_graph=graph,
            )
        except Exception as exc:
            return AdapterResult(framework=self.framework, success=False, error=str(exc))
