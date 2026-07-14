"""Prose / paragraph text extraction — no forced table splitting."""

from __future__ import annotations

from docintel_fusion.core.types import BBox, Confidence, LayoutRegion, ModelProvenance
from docintel_fusion.models.layout.column_split import cluster_lines


def _line_text(line: list[dict]) -> str:
    return " ".join(w["text"] for w in sorted(line, key=lambda w: w["x0"])).strip()


def extract_prose_regions(pdf_path: str, page_index: int) -> list[LayoutRegion]:
    """Extract paragraphs as text regions — never split into entity/value table rows."""
    import pdfplumber

    regions: list[LayoutRegion] = []
    model_id = "prose-layout-v1"

    with pdfplumber.open(pdf_path) as pdf:
        if page_index >= len(pdf.pages):
            return regions
        page = pdf.pages[page_index]
        words = page.extract_words(x_tolerance=2, y_tolerance=2, keep_blank_chars=False) or []
        if not words:
            return regions

        lines = cluster_lines(words, tolerance=5.0)
        if not lines:
            return regions

        # Build line records with geometry
        line_records: list[tuple[float, float, str]] = []
        for line in lines:
            y0 = min(w["top"] for w in line)
            y1 = max(w["bottom"] for w in line)
            text = _line_text(line)
            if text:
                line_records.append((y0, y1, text))

        # Group into paragraphs by vertical gap
        paragraphs: list[tuple[float, float, str]] = []
        para_lines: list[tuple[float, float, str]] = []
        prev_bottom: float | None = None
        para_gap = 14.0

        for y0, y1, text in line_records:
            if prev_bottom is not None and y0 - prev_bottom > para_gap:
                if para_lines:
                    paragraphs.append(_merge_paragraph(para_lines))
                para_lines = []
            para_lines.append((y0, y1, text))
            prev_bottom = y1
        if para_lines:
            paragraphs.append(_merge_paragraph(para_lines))

        page_w = float(page.width)
        for order, (y0, y1, text) in enumerate(paragraphs):
            if not text.strip():
                continue
            # Title: short standalone heading lines at top of page
            label = "text"
            if order < 5 and len(text) < 120 and text[0].isupper() and not text.endswith("."):
                words = text.split()
                if len(words) <= 12 and not text.startswith(("1.", "2.", "3.", "4.", "5.")):
                    if len(words) <= 6 or text.endswith("Flow") or "-Technical" in text:
                        label = "title"
            if any(kw in text.lower() for kw in ("policy", "confidential", "control", "prevention")):
                label = "title"
            if text.lower().startswith("strictly private"):
                label = "header"

            regions.append(
                LayoutRegion(
                    label=label,
                    bbox=BBox(x0=0, y0=y0, x1=page_w, y1=y1, page=page_index),
                    confidence=Confidence(value=0.94, label=label),
                    reading_order=order,
                    text=text,
                    column_index=0,
                    provenance=ModelProvenance(model_id=model_id, stage="layout_detection"),
                )
            )

    return regions


def _merge_paragraph(lines: list[tuple[float, float, str]]) -> tuple[float, float, str]:
    y0 = lines[0][0]
    y1 = lines[-1][1]
    text = " ".join(t for _, _, t in lines)
    return y0, y1, text
