"""Detect whether a page is prose/narrative vs tabular data."""

from __future__ import annotations

import re
from dataclasses import dataclass

from docintel_fusion.models.layout.column_split import _PHONE, cluster_lines

_SENTENCE_END = re.compile(r"[.!?;:]\s*$")
# Real phone/contact — NOT bare version numbers or section IDs
_CONTACT = re.compile(
    r"(?:\(0\d\)\s*\d|\(\d{2,4}\)\s*\d{3,}|(?:\+?\d{2,4}[\s\-])?\d{3,4}[\s\-]\d{3,4}|\b\d{3,5}\b)",
)


@dataclass
class PageLayoutAnalysis:
    page: int
    layout_type: str  # "prose" | "tabular"
    column_count: int
    use_column_split: bool
    avg_line_length: float
    phone_line_ratio: float
    prose_score: float
    tabular_score: float


def _line_text(line: list[dict]) -> str:
    return " ".join(w["text"] for w in sorted(line, key=lambda w: w["x0"])).strip()


def analyze_page_words(words: list[dict], page_index: int, page_width: float) -> PageLayoutAnalysis:
    """Classify a single page — defaults to PROSE unless strong tabular signals."""
    lines = cluster_lines(words)
    if not lines:
        return PageLayoutAnalysis(
            page=page_index, layout_type="prose", column_count=1, use_column_split=False,
            avg_line_length=0, phone_line_ratio=0, prose_score=1.0, tabular_score=0,
        )

    texts = [_line_text(line) for line in lines]
    n = max(len(texts), 1)
    avg_len = sum(len(t) for t in texts) / n

    phone_lines = sum(1 for t in texts if _PHONE.search(t))
    contact_lines = sum(1 for t in texts if _CONTACT.search(t))
    phone_ratio = phone_lines / n

    sentence_lines = sum(1 for t in texts if _SENTENCE_END.search(t) or len(t) > 90)
    long_lines = sum(1 for t in texts if len(t) > 70)
    paragraph_lines = sum(1 for t in texts if len(t.split()) > 12)

    # Entity-value rows: short label + phone/contact on SAME line (hotline forms only)
    ev_rows = 0
    for line in lines:
        if len(line) < 4:
            continue
        xs = [(w["x0"] + w["x1"]) / 2 for w in line]
        span = max(xs) - min(xs)
        if span < 100:
            continue
        split = min(xs) + span * 0.42
        left = _line_text([w for w in line if (w["x0"] + w["x1"]) / 2 < split])
        right = _line_text([w for w in line if (w["x0"] + w["x1"]) / 2 >= split])
        if (
            left and right
            and len(left) < 35
            and len(left.split()) <= 5
            and _PHONE.search(right)
            and not _SENTENCE_END.search(left)
        ):
            ev_rows += 1

    ev_ratio = ev_rows / n

    prose_score = 2.0  # strong default toward prose
    tabular_score = 0.0

    if avg_len > 45:
        prose_score += 2.0
    if long_lines / n > 0.25:
        prose_score += 2.0
    if sentence_lines / n > 0.15:
        prose_score += 2.0
    if paragraph_lines / n > 0.2:
        prose_score += 1.5
    if phone_ratio < 0.05:
        prose_score += 1.0

    # Tabular requires strong evidence — hotline-style data grids
    if phone_ratio >= 0.15 and contact_lines >= 3:
        tabular_score += 4.0
    if ev_ratio >= 0.25 and ev_rows >= 6:
        tabular_score += 4.0
    if ev_rows >= 10:
        tabular_score += 2.0

    layout_type = "tabular" if tabular_score > prose_score and tabular_score >= 4.0 else "prose"

    column_count = 1
    use_column_split = False
    if layout_type == "tabular" and page_width > 600 and ev_rows >= 5:
        column_count = 3 if page_width > 700 and ev_rows >= 8 else 2
        use_column_split = True

    return PageLayoutAnalysis(
        page=page_index,
        layout_type=layout_type,
        column_count=column_count,
        use_column_split=use_column_split,
        avg_line_length=avg_len,
        phone_line_ratio=phone_ratio,
        prose_score=prose_score,
        tabular_score=tabular_score,
    )


def analyze_pdf(pdf_path: str, max_pages: int | None = None) -> dict:
    """Analyze document — tabular ONLY when majority of pages have phone-grid data."""
    import pdfplumber

    page_results: list[PageLayoutAnalysis] = []
    with pdfplumber.open(pdf_path) as pdf:
        total = len(pdf.pages)
        limit = total if max_pages is None else min(max_pages, total)
        for i in range(limit):
            page = pdf.pages[i]
            words = page.extract_words(x_tolerance=2, y_tolerance=2, keep_blank_chars=False) or []
            page_results.append(analyze_page_words(words, i, float(page.width)))

    if not page_results:
        return _prose_result()

    tabular_pages = sum(1 for p in page_results if p.layout_type == "tabular")
    total_phones = sum(1 for p in page_results if p.phone_line_ratio >= 0.1)

    # Need majority tabular pages AND phone/contact evidence across doc
    doc_tabular = tabular_pages > len(page_results) * 0.5 and total_phones >= 1
    max_cols = max((p.column_count for p in page_results if p.layout_type == "tabular"), default=1)

    return {
        "layout_type": "tabular" if doc_tabular else "prose",
        "column_count": max_cols if doc_tabular else 1,
        "use_column_split": doc_tabular and any(p.use_column_split for p in page_results),
        "pages": [p.__dict__ for p in page_results],
        "tabular_page_count": tabular_pages,
        "total_pages_sampled": len(page_results),
    }


def _prose_result() -> dict:
    return {
        "layout_type": "prose",
        "column_count": 1,
        "use_column_split": False,
        "pages": [],
        "tabular_page_count": 0,
        "total_pages_sampled": 0,
    }
