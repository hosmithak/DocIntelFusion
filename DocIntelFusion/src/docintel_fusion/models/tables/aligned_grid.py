"""Detect compact aligned data grids embedded in prose documents."""

from __future__ import annotations

import re

from docintel_fusion.core.types import BBox, Confidence, ModelProvenance, TableCell, TableStructure
from docintel_fusion.models.layout.column_split import cluster_lines

_IDENTIFIER = re.compile(r"^[a-z][a-z0-9_]*$", re.I)
_DATE = re.compile(r"\d{2}-\d{2}-\d{4}")
_SENTENCE = re.compile(r"[.!?]\s")
_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "for", "from", "here", "if",
    "in", "into", "is", "it", "of", "on", "or", "sample", "that", "the", "then", "this",
    "to", "will", "with", "above", "below", "when", "where", "which", "while",
}
_CODE_CHARS = re.compile(r'[{}\[\]"]|"\s*:')


def _word_center(word: dict) -> float:
    return (word["x0"] + word["x1"]) / 2


def _column_boundaries(header_words: list[dict]) -> list[float]:
    """Midpoints between header column centers define cell boundaries."""
    centers = sorted(_word_center(w) for w in header_words)
    if len(centers) < 2:
        return []
    bounds = [header_words[0]["x0"] - 20]
    for i in range(len(centers) - 1):
        bounds.append((centers[i] + centers[i + 1]) / 2)
    bounds.append(header_words[-1]["x1"] + 20)
    return bounds


def _assign_row(words: list[dict], bounds: list[float]) -> list[str]:
    cols = len(bounds) - 1
    cells = [""] * cols
    for word in sorted(words, key=lambda w: w["x0"]):
        cx = _word_center(word)
        col = 0
        for i in range(cols):
            if cx >= bounds[i]:
                col = i
        cells[col] = f"{cells[col]} {word['text']}".strip()
    return cells


def _duplicate_header_values(cells: list[str]) -> bool:
    vals = [c.strip().lower() for c in cells if c.strip()]
    return len(vals) >= 2 and len(vals) != len(set(vals))


def _sentence_fragment_headers(cells: list[str]) -> bool:
    """Reject headers that are prose/diagram labels split across columns."""
    non_empty = [c.strip() for c in cells if c.strip()]
    if len(non_empty) < 2:
        return True
    if _duplicate_header_values(cells):
        return True
    words = " ".join(non_empty).lower().split()
    if len(words) >= 3:
        stop_hits = sum(1 for w in words if w in _STOPWORDS)
        if stop_hits >= max(2, len(words) * 0.28):
            return True
    # Single generic tokens repeated across diagram columns (SAP/HCM/Learning)
    if len(non_empty) >= 3 and all(len(c) <= 14 and len(c.split()) <= 2 for c in non_empty):
        if sum(1 for c in non_empty if c.lower() in {"sap", "hcm", "core", "learning", "action", "change"}) >= 2:
            return True
    return False


def _grid_occupancy(rows: list[list[str]]) -> float:
    total = sum(len(row) for row in rows)
    if not total:
        return 0.0
    filled = sum(1 for row in rows for cell in row if cell.strip())
    return filled / total


def _leading_column_sparse(rows: list[list[str]], threshold: float = 0.5) -> bool:
    data = rows[1:]
    if not data:
        return False
    empty_first = sum(1 for row in data if row and not row[0].strip())
    return empty_first / len(data) >= threshold


def _column_alignment_stable(rows: list[list[str]]) -> bool:
    """Real grids keep similar per-column fill; diagram callouts do not."""
    if len(rows) < 3:
        return False
    cols = len(rows[0])
    data = rows[1:]
    col_fill = []
    for col in range(cols):
        vals = [row[col].strip() if col < len(row) else "" for row in data]
        col_fill.append(sum(1 for v in vals if v) / max(len(vals), 1))
    active_cols = sum(1 for f in col_fill if f >= 0.4)
    return active_cols >= max(2, int(cols * 0.55))


def _looks_like_header(cells: list[str]) -> bool:
    non_empty = [c.strip() for c in cells if c.strip()]
    if len(non_empty) < 3:
        return False
    if any(len(c) > 35 for c in non_empty):
        return False
    if any(_SENTENCE.search(c) for c in non_empty):
        return False
    if any(_CODE_CHARS.search(c) for c in non_empty):
        return False
    if any(len(c) <= 2 and not c.replace("_", "").isalnum() for c in non_empty):
        return False

    lower_cells = [c.lower() for c in non_empty]
    prose_hits = sum(
        1 for c in lower_cells for w in re.split(r"[\s,]+", c) if w in _STOPWORDS
    )
    if prose_hits >= 2:
        return False

    id_like = sum(1 for c in non_empty if _IDENTIFIER.match(c.replace(" ", "_")))
    if any(c.strip().isdigit() for c in non_empty) and id_like < 3:
        return False
    if id_like >= 3:
        return True

    # Short technical tokens without prose (e.g. Entity | Value)
    if all(len(c) <= 20 and len(c.split()) <= 2 for c in non_empty):
        return id_like >= 2 and prose_hits == 0
    return False


def _is_compact_grid(rows: list[list[str]]) -> bool:
    if len(rows) < 3 or len(rows) > 12 or len(rows[0]) < 3 or len(rows[0]) > 8:
        return False
    if _sentence_fragment_headers(rows[0]):
        return False
    if _grid_occupancy(rows) < 0.55:
        return False
    if _leading_column_sparse(rows):
        return False
    if not _column_alignment_stable(rows):
        return False
    flat = [c for row in rows for c in row if c.strip()]
    if len(flat) < 9:
        return False
    if sum(len(c) for c in flat) / len(flat) > 45:
        return False
    if sum(1 for c in flat if len(c) > 80) / len(flat) > 0.1:
        return False
    if not _looks_like_header(rows[0]):
        return False
    data_rows = rows[1:]
    filled = [sum(1 for c in row if c.strip()) for row in data_rows]
    if not data_rows or sum(1 for f in filled if f >= 2) < len(data_rows) * 0.75:
        return False
    data_flat = [c for row in data_rows for c in row if c.strip()]
    if data_flat and sum(len(c) for c in data_flat) / len(data_flat) > 28:
        return False
    if data_flat and sum(1 for c in data_flat if len(c.split()) > 4) / len(data_flat) > 0.2:
        return False
    if data_flat and sum(1 for c in data_flat if _CODE_CHARS.search(c)) / len(data_flat) > 0.15:
        return False
    return True


def extract_aligned_tables(pdf_path: str, page_index: int) -> list[TableStructure]:
    """Find bordered/aligned CSV-style tables inside narrative pages."""
    import pdfplumber

    tables: list[TableStructure] = []
    model_id = "aligned-grid-table-v1"

    with pdfplumber.open(pdf_path) as pdf:
        if page_index >= len(pdf.pages):
            return tables
        page = pdf.pages[page_index]
        words = page.extract_words(x_tolerance=2, y_tolerance=2, keep_blank_chars=False) or []
        if not words:
            return tables

        lines = cluster_lines(words, tolerance=4.0)
        line_records: list[tuple[float, float, list[dict]]] = []
        for line in lines:
            if len(line) < 3:
                continue
            y0 = min(w["top"] for w in line)
            y1 = max(w["bottom"] for w in line)
            text = " ".join(w["text"] for w in sorted(line, key=lambda w: w["x0"]))
            if len(text) > 200 or (len(text.split()) > 15 and not _DATE.search(text)):
                continue
            line_records.append((y0, y1, line))

        if len(line_records) < 3:
            return tables

        groups: list[list[tuple[float, float, list[dict]]]] = []
        current: list[tuple[float, float, list[dict]]] = []
        prev_bottom: float | None = None
        for y0, y1, line in sorted(line_records, key=lambda r: r[0]):
            if prev_bottom is not None and y0 - prev_bottom > 16:
                if len(current) >= 3:
                    groups.append(current)
                current = []
            current.append((y0, y1, line))
            prev_bottom = y1
        if len(current) >= 3:
            groups.append(current)

        for group in groups:
            header_words = sorted(group[0][2], key=lambda w: w["x0"])
            bounds = _column_boundaries(header_words)
            if len(bounds) < 4:
                continue

            grid_rows: list[list[str]] = []
            y0s: list[float] = []
            y1s: list[float] = []
            x0s: list[float] = []
            x1s: list[float] = []

            for gy0, gy1, line in group:
                cells = _assign_row(line, bounds)
                if sum(1 for c in cells if c.strip()) < 2:
                    continue
                grid_rows.append(cells)
                y0s.append(gy0)
                y1s.append(gy1)
                for w in line:
                    x0s.append(w["x0"])
                    x1s.append(w["x1"])

            if not _is_compact_grid(grid_rows):
                continue

            cells: list[TableCell] = []
            for r, row in enumerate(grid_rows):
                for c, value in enumerate(row):
                    cells.append(
                        TableCell(
                            row=r,
                            col=c,
                            text=value.strip(),
                            confidence=Confidence(value=0.88, label="aligned_grid"),
                        )
                    )

            tables.append(
                TableStructure(
                    page=page_index,
                    bbox=BBox(
                        x0=min(x0s) - 5,
                        y0=min(y0s) - 2,
                        x1=max(x1s) + 5,
                        y1=max(y1s) + 2,
                        page=page_index,
                    ),
                    rows=len(grid_rows),
                    cols=len(grid_rows[0]),
                    cells=cells,
                    is_borderless=True,
                    confidence=Confidence(value=0.88, label="aligned_grid"),
                    provenance=[ModelProvenance(model_id=model_id, stage="table_structure")],
                )
            )

    return tables
