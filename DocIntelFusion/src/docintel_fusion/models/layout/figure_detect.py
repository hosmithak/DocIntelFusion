"""Detect embedded figures and diagrams in PDF pages."""

from __future__ import annotations

import re

from docintel_fusion.core.types import BBox, Confidence, LayoutRegion, ModelProvenance

_CAPTION_HINT = re.compile(
    r"\b(architecture|diagram|figure|flow|chart|illustration|sample)\b",
    re.I,
)
_MIN_WIDTH = 180.0
_MIN_HEIGHT = 80.0
_MIN_AREA_RATIO = 0.04


def _caption_for_image(
    words: list[dict],
    img_top: float,
    page_index: int,
    page_width: float,
) -> str:
    """Find caption text directly above an embedded image."""
    candidates: list[tuple[float, str]] = []
    for w in words:
        if w["bottom"] <= img_top and img_top - w["bottom"] < 40:
            candidates.append((w["top"], w["text"]))
    if not candidates:
        return "Figure"

    lines: dict[int, list[str]] = {}
    for y, text in candidates:
        key = round(y)
        lines.setdefault(key, []).append(text)
    if not lines:
        return "Figure"

    caption = " ".join(lines[min(lines.keys(), key=lambda k: img_top - k)])
    return caption.strip() or "Figure"


def detect_embedded_figures(
    pdf_path: str,
    page_index: int,
    *,
    max_area_ratio: float = 1.0,
) -> list[LayoutRegion]:
    """Detect raster diagrams/images embedded in digital PDF pages."""
    import pdfplumber

    regions: list[LayoutRegion] = []
    model_id = "embedded-figure-v1"

    with pdfplumber.open(pdf_path) as pdf:
        if page_index >= len(pdf.pages):
            return regions
        page = pdf.pages[page_index]
        page_area = float(page.width) * float(page.height)
        words = page.extract_words(x_tolerance=2, y_tolerance=2) or []

        for order, img in enumerate(page.images or []):
            width = float(img.get("width") or (img["x1"] - img["x0"]))
            height = float(img.get("height") or (img["bottom"] - img["top"]))
            if height < 25:
                continue
            if width < _MIN_WIDTH or height < _MIN_HEIGHT:
                continue
            if (width * height) / max(page_area, 1) < _MIN_AREA_RATIO:
                continue
            area_ratio = (width * height) / max(page_area, 1)
            if area_ratio > max_area_ratio:
                continue

            x0, y0 = float(img["x0"]), float(img["top"])
            x1, y1 = float(img["x1"]), float(img["bottom"])
            page_w, page_h = float(page.width), float(page.height)
            x0 = max(0.0, min(x0, page_w - 1))
            y0 = max(0.0, min(y0, page_h - 1))
            x1 = max(x0 + 1, min(x1, page_w))
            y1 = max(y0 + 1, min(y1, page_h))
            caption = _caption_for_image(words, y0, page_index, float(page.width))
            if y0 < page_h * 0.22 and width > page_w * 0.8:
                caption = caption if caption != "Figure" else "Page header"
            figure_type = "architecture_diagram" if _CAPTION_HINT.search(caption) else "figure"

            regions.append(
                LayoutRegion(
                    label="figure",
                    bbox=BBox(x0=x0, y0=y0, x1=x1, y1=y1, page=page_index),
                    confidence=Confidence(value=0.91, label=figure_type),
                    reading_order=900 + order,
                    text=caption,
                    provenance=ModelProvenance(model_id=model_id, stage="layout_detection"),
                )
            )

    return regions
