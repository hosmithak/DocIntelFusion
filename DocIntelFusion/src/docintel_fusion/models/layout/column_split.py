"""Column-split text extraction — Surya column-split inspired."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field

_PHONE = re.compile(
    r"((?:\(0\d\)|\(04\d{1,2}\)|\d{3,5})[\d\s\-\(\)\./]*)",
    re.I,
)
_EMAIL = re.compile(r"[\w.\-+]+@[\w.\-]+\.\w+", re.I)
_SECTION_HEADERS = {
    "emergency rescue number",
    "emergency rescue",
    "ncr lgu hotlines",
    "gmma hotlines",
    "national agencies",
    "private sector",
    "central security office",
    "emergency hotlines",
}

# Known garbled native-text repairs (PDF text-stream corruption)
_GARBLED_REPAIRS = [
    (
        re.compile(r"Ma\(0n2a\)g e9m11e-n5t0 C61o uton c6il5", re.I),
        "(02) 911-5061 to 65",
    ),
    (
        re.compile(r"Devel\(o0p2m\) 9e3n1t -\(8D1S-W01D\)", re.I),
        "(02) 931-8101",
    ),
]


@dataclass
class ColumnLine:
    """One text line within a single column."""

    page: int
    column: int
    y0: float
    text: str
    entity: str = ""
    value: str = ""
    is_header: bool = False
    is_section: bool = False


@dataclass
class ColumnBounds:
    """Detected column x-boundaries on a page."""

    page: int
    bounds: list[float] = field(default_factory=lambda: [0.0, 285.0, 505.0, 800.0])
    column_count: int = 3


def detect_column_bounds(words: list[dict], page_width: float) -> list[float]:
    """Detect column boundaries for multi-column government/form PDFs."""
    # Proportional 3-column split works reliably for landscape hotline tables
    if page_width > 700:
        return [0.0, page_width * 0.36, page_width * 0.64, page_width]

    if not words:
        return [0.0, page_width / 2, page_width]

    content = [w for w in words if 50 < w["top"] < 380]
    if len(content) < 10:
        return [0.0, page_width / 2, page_width]

    centers = sorted((w["x0"] + w["x1"]) / 2 for w in content)
    gaps = [
        (centers[i + 1] - centers[i], (centers[i] + centers[i + 1]) / 2)
        for i in range(len(centers) - 1)
    ]
    mid_gaps = [
        (g, mid)
        for g, mid in gaps
        if 18 < g < 70 and page_width * 0.2 < mid < page_width * 0.8
    ]
    if len(mid_gaps) >= 1:
        mid_gaps.sort(reverse=True)
        divider = mid_gaps[0][1]
        return [0.0, divider, page_width]

    return [0.0, page_width / 2, page_width]


def column_index(x_center: float, bounds: list[float]) -> int:
    for i in range(len(bounds) - 1):
        if bounds[i] <= x_center < bounds[i + 1]:
            return i
    return max(0, len(bounds) - 2)


def cluster_lines(words: list[dict], tolerance: float = 7.0) -> list[list[dict]]:
    if not words:
        return []
    sorted_words = sorted(words, key=lambda w: (round(w["top"] / tolerance), w["x0"]))
    lines: list[list[dict]] = []
    current: list[dict] = []
    current_top: float | None = None
    for word in sorted_words:
        top = float(word["top"])
        if current_top is None or abs(top - current_top) <= tolerance:
            current.append(word)
            current_top = top if current_top is None else (current_top + top) / 2
        else:
            if current:
                lines.append(sorted(current, key=lambda w: w["x0"]))
            current = [word]
            current_top = top
    if current:
        lines.append(sorted(current, key=lambda w: w["x0"]))
    return lines


def _split_entity_value_in_column(words: list[dict], col_start: float, col_end: float) -> tuple[str, str]:
    """Split words in one column into entity (left) and value (right) by x position."""
    if not words:
        return "", ""
    col_width = col_end - col_start
    # Entity names sit in left ~45% of column; phones/values in right ~55%
    split_x = col_start + col_width * 0.42

    left = [w for w in words if (w["x0"] + w["x1"]) / 2 < split_x]
    right = [w for w in words if (w["x0"] + w["x1"]) / 2 >= split_x]

    entity = " ".join(w["text"] for w in sorted(left, key=lambda w: w["x0"])).strip()
    value = " ".join(w["text"] for w in sorted(right, key=lambda w: w["x0"])).strip()

    if not value and entity:
        # Try regex split on full text
        full = f"{entity} {value}".strip() if value else entity
        ent, val, _ = parse_entity_value(full)
        return ent, val
    return entity, value


def split_line_by_columns(
    line_words: list[dict], bounds: list[float]
) -> list[tuple[int, str, str, str, float]]:
    """Return (column, text, entity, value, y0) per non-empty column."""
    cols: dict[int, list[dict]] = defaultdict(list)
    for w in line_words:
        cx = (w["x0"] + w["x1"]) / 2
        cols[column_index(cx, bounds)].append(w)

    results: list[tuple[int, str, str, str, float]] = []
    for col, words in sorted(cols.items()):
        col_start = bounds[col] if col < len(bounds) else 0
        col_end = bounds[col + 1] if col + 1 < len(bounds) else 800
        text = " ".join(w["text"] for w in sorted(words, key=lambda w: w["x0"])).strip()
        if not text:
            continue
        y0 = min(w["top"] for w in words)
        entity, value = _split_entity_value_in_column(words, col_start, col_end)
        text = repair_garbled(text)
        # For agency/private columns prefer regex parse on full line
        if col >= 1 or not value or value.lower().startswith("hotline"):
            ent2, val2, is_sec = parse_entity_value(text)
            if is_sec:
                entity, value = ent2, val2
            elif val2:
                entity, value = ent2, val2
            elif not entity:
                entity = ent2
        else:
            entity, value = repair_garbled(entity), repair_garbled(value)
        results.append((col, text, entity, value, y0))
    return results


def repair_garbled(text: str) -> str:
    for pattern, replacement in _GARBLED_REPAIRS:
        text = pattern.sub(replacement, text)
    return text


def parse_entity_value(text: str) -> tuple[str, str, bool]:
    """Split a column line into entity name and phone/contact value."""
    text = repair_garbled(text)
    lower = text.lower().strip()
    if lower in _SECTION_HEADERS:
        return text, "", True
    if lower.rstrip("number").strip() in {"emergency rescue", "national agencies", "private sector"}:
        return text.rsplit(" ", 1)[0].strip() if lower.endswith("number") else text, "", True

    if lower in {"confidential", "#", "confidential #"}:
        return text, "", True

    email = _EMAIL.search(text)
    if email:
        before = text[: email.start()].strip().rstrip(":").strip()
        if before.lower().startswith(("email", "cc", "cc:")):
            label = before.split(":")[0].strip() if ":" in before else before
            return label, email.group(0), False
        if "@" in text and not before:
            return "Contact", email.group(0), False

    for prefix in ("Viber:", "Mobile", "Email:", "cc:"):
        if text.startswith(prefix):
            rest = text[len(prefix) :].strip()
            return prefix.rstrip(":"), rest, False

    match = _PHONE.search(text)
    if match:
        entity = text[: match.start()].strip()
        value = text[match.start() :].strip()
        return entity, value, False

    return text, "", False


def extract_column_lines(pdf_path: str, page_index: int) -> tuple[list[ColumnLine], ColumnBounds]:
    """Extract per-column lines from a PDF page."""
    import pdfplumber

    lines: list[ColumnLine] = []
    with pdfplumber.open(pdf_path) as pdf:
        if page_index >= len(pdf.pages):
            return lines, ColumnBounds(page=page_index)
        page = pdf.pages[page_index]
        words = page.extract_words(x_tolerance=2, y_tolerance=2, keep_blank_chars=False) or []
        bounds = detect_column_bounds(words, float(page.width))
        cb = ColumnBounds(page=page_index, bounds=bounds, column_count=max(1, len(bounds) - 1))

        for line_words in cluster_lines(words):
            y0 = min(w["top"] for w in line_words)
            # Skip footer confidential block
            if y0 > 370 and any("confidential" in w["text"].lower() for w in line_words):
                continue

            for col, text, entity, value, line_y0 in split_line_by_columns(line_words, bounds):
                _, _, is_section = parse_entity_value(text)
                if entity.lower() in _SECTION_HEADERS:
                    is_section = True
                if "confidential" in text.lower() and len(text) > 40:
                    continue
                lines.append(
                    ColumnLine(
                        page=page_index,
                        column=col,
                        y0=line_y0,
                        text=text,
                        entity=entity,
                        value=value,
                        is_section=is_section,
                        is_header=text.strip() in {"Confidential", "#", "Confidential #"},
                    )
                )
    return lines, cb
