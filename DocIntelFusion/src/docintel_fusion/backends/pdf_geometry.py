"""Geometry-based PDF helpers — strict table vs prose/layout discrimination."""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

_MERGED_VALUE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^(<?\d+(?:-\d+)?)\s+(\d+(?:\.\d+)?%)$"),
    re.compile(r"^(\S+(?:\s+\S+){0,4})\s+(Php[\d,]+|\$[\d,.]+|\d+(?:\.\d+)?%)$", re.I),
    re.compile(r"^(\S+(?:\s+\S+){0,3})\s+(\d+(?:\.\d+)?%)$"),
    re.compile(r"^(Plan\s+\d+[Kk])\s+(.+)$", re.I),
)

_SECTION_LABELS = frozenset({"employees", "dependents"})
_VALUE_ONLY_LINE = re.compile(r"^(Php[\d,]+|\$[\d,.]+|\d+(?:\.\d+)?%)$", re.I)

_BULLET_PREFIX = re.compile(r"^[\u2022\u2023\u25E6\u2043•\-–]\s*")
_VALUE_CELL = re.compile(
    r"(Php[\d,]+|[\$€£₹][\d,.]+|\d+(?:\.\d+)?%|\d{1,3}(?:,\d{3})+(?:\.\d+)?)",
    re.I,
)
_MULTI_CURRENCY = re.compile(r"[\$€£₹]", re.I)


def split_merged_cell(cell: str) -> tuple[str, str] | None:
    text = (cell or "").strip()
    if not text:
        return None
    if "\n" in text:
        multiline = split_multiline_merged_cell(text)
        if multiline:
            return multiline
    if " " not in text:
        return None
    for pattern in _MERGED_VALUE_PATTERNS:
        match = pattern.match(text)
        if match:
            return match.group(1).strip(), match.group(2).strip()
    return None


def split_multiline_merged_cell(cell: str) -> tuple[str, str] | None:
    """Split cells where a currency/value line sits between label fragments."""
    lines = [ln.strip() for ln in (cell or "").splitlines() if ln.strip()]
    if len(lines) < 2:
        return None
    for idx, line in enumerate(lines):
        if _VALUE_ONLY_LINE.match(line):
            label = " ".join(lines[:idx] + lines[idx + 1:]).strip()
            if label:
                return label, line
    return None


def _repair_row_pair(left: str, right: str) -> tuple[str, str]:
    left = (left or "").strip()
    right = (right or "").strip()
    if left and not right:
        split = split_merged_cell(left)
        if split:
            return split
    if not left and right:
        split = split_merged_cell(right)
        if split:
            return split
    return left, right


def repair_two_column_rows(rows: list[list[str]]) -> list[list[str]]:
    """Merge multiline label/value fragments into stable 2-column rows."""
    if not rows:
        return []
    ncol = max(len(r) for r in rows)
    if ncol != 2:
        return rows

    repaired: list[list[str]] = []
    pending_left = ""
    pending_right = ""

    def flush_pending() -> None:
        nonlocal pending_left, pending_right
        if pending_left or pending_right:
            left, right = _repair_row_pair(pending_left, pending_right)
            if left or right:
                repaired.append([left, right])
        pending_left = ""
        pending_right = ""

    for row in rows:
        left, right = _repair_row_pair(str(row[0] or ""), str(row[1] or "") if len(row) > 1 else "")

        if left and right:
            flush_pending()
            repaired.append([left, right])
            continue

        if _VALUE_ONLY_LINE.match(left) and not right:
            if pending_left:
                repaired.append([pending_left, left])
                pending_left = ""
                pending_right = ""
            else:
                repaired.append(["", left])
            continue

        if right and _VALUE_ONLY_LINE.match(right):
            if pending_left:
                repaired.append([pending_left, right])
                pending_left = ""
            else:
                flush_pending()
                repaired.append([left, right])
            continue

        if left and not right:
            if pending_left and _VALUE_CELL.search(pending_left):
                flush_pending()
            pending_left = f"{pending_left} {left}".strip() if pending_left else left
            continue

        if right and not left:
            pending_right = f"{pending_right} {right}".strip() if pending_right else right
            continue

        flush_pending()

    flush_pending()
    merged = _merge_trailing_label_fragments(repaired)
    return merged


def _merge_trailing_label_fragments(rows: list[list[str]]) -> list[list[str]]:
    """Join orphan label lines that follow a row with an assigned value."""
    if len(rows) < 2:
        return rows
    out: list[list[str]] = []
    for row in rows:
        left, right = row[0].strip(), row[1].strip() if len(row) > 1 else ""
        if (
            out
            and left
            and not right
            and out[-1][1]
            and not _VALUE_ONLY_LINE.match(left)
            and len(left) <= 40
        ):
            out[-1][0] = f"{out[-1][0]} {left}".strip()
            continue
        if (
            out
            and not left
            and right.startswith("(")
            and out[-1][0]
            and not out[-1][1]
        ):
            out[-1][1] = right
            continue
        out.append([left, right])
    return out


def merge_empty_key_continuations(rows: list[list[str]]) -> list[list[str]]:
    """Merge subtitle lines (empty key + prose value) into the previous label/value row."""
    if not rows or max(len(r) for r in rows) != 2:
        return rows
    merged: list[list[str]] = []
    for row in rows:
        left = str(row[0] or "").strip()
        right = str(row[1] or "").strip() if len(row) > 1 else ""
        if (
            not left
            and right
            and merged
            and merged[-1][0]
            and len(right) > 15
            and not _VALUE_CELL.search(right)
            and not is_valid_table_header([left, right])
        ):
            merged[-1][1] = f"{merged[-1][1]} {right}".strip()
            continue
        merged.append([left, right])
    return merged


def repair_label_value_multiline_cells(rows: list[list[str]]) -> list[list[str]]:
    """Split merged subtitle + value cells in 2-column metadata tables."""
    if not rows or max(len(r) for r in rows) != 2:
        return rows
    repaired: list[list[str]] = []
    for row in rows:
        left = str(row[0] or "").strip()
        right = str(row[1] or "").strip()
        if "\n" in right and left and len(left) <= 30:
            parts = [p.strip() for p in right.split("\n") if p.strip()]
            if len(parts) >= 2:
                body, tail = parts[0], parts[-1]
                if (
                    len(body) > 45
                    and len(tail) <= 45
                    and tail.lower() != body.lower()
                    and not _VALUE_CELL.search(tail)
                    and repaired
                    and repaired[-1][0]
                ):
                    repaired[-1][1] = f"{repaired[-1][1]} {body}".strip()
                    repaired.append([left, tail])
                    continue
        repaired.append([left, right])
    return repaired


_HEADER_TOKEN = re.compile(
    r"\b(name|type|date|version|objective|location|author|owner|rank|band|limit|benefit|mbl|plan|policy|classification|element)\b",
    re.I,
)


def is_mispaired_column_list(rows: list[list[str]]) -> bool:
    """Reject parallel vertical lists wrongly read as a 2-column label/value table."""
    if len(rows) < 5:
        return False
    ncol = max(len(r) for r in rows)
    if ncol != 2:
        return False
    header = f"{rows[0][0]} {rows[0][1] if len(rows[0]) > 1 else ''}"
    if _HEADER_TOKEN.search(header):
        return False
    if any(_VALUE_CELL.search(str(c)) for r in rows for c in r):
        return False
    data = rows[1:]
    paired = [r for r in data if str(r[0]).strip() and len(r) > 1 and str(r[1]).strip()]
    if len(paired) < len(data) * 0.7:
        return False
    short_pairs = sum(
        1 for r in paired
        if 1 <= len(str(r[0]).split()) <= 8 and 1 <= len(str(r[1]).split()) <= 6
    )
    return short_pairs >= len(paired) * 0.75


def is_vertical_list_grid(rows: list[list[str]]) -> bool:
    """Detect 3+ column tables whose cells hold newline-separated vertical lists."""
    if len(rows) < 2:
        return False
    ncol = max(len(r) for r in rows)
    if ncol < 3:
        return False
    data = rows[1:] if len(rows) > 2 else rows
    list_cells = sum(1 for r in data for c in r if str(c).count("\n") >= 2)
    return list_cells >= max(2, ncol - 1)


def pick_best_table_extraction(
    candidates: list[tuple[str, list[list[str]]]],
) -> tuple[str, list[list[str]]] | None:
    """Choose the best extraction method for one table bbox."""
    if not candidates:
        return None
    ranked: list[tuple[int, str, list[list[str]]]] = []
    for source, rows in candidates:
        if not is_valid_data_table(rows):
            continue
        score = table_quality_score(rows)
        if is_vertical_list_grid(rows):
            score += 60
        if is_mispaired_column_list(rows):
            score -= 80
        ranked.append((score, source, rows))
    if not ranked:
        return None
    ranked.sort(key=lambda item: item[0], reverse=True)
    return ranked[0][1], ranked[0][2]


def standardize_table_rows(rows: list[list[Any]], *, repair_values: bool = True) -> list[list[str]]:
    """Canonical table normalization — trim columns, repair boundaries, drop noise."""
    normalized = normalize_table_rows(rows)
    if not normalized:
        return []
    ncol = max(len(r) for r in normalized)
    if ncol == 2 and repair_values:
        repaired = repair_two_column_rows(normalized)
        repaired = merge_empty_key_continuations(repaired)
        return repair_label_value_multiline_cells(repaired)
    return normalized


def normalize_table_rows(rows: list[list[Any]]) -> list[list[str]]:
    if not rows:
        return []
    ncol = max(len(r) for r in rows)
    fixed: list[list[str]] = []
    for row in rows:
        cells = [str(c or "").strip() for c in row] + [""] * max(0, ncol - len(row))
        cells = cells[:ncol]
        if ncol >= 2 and not cells[1]:
            split = split_merged_cell(cells[0])
            if split:
                cells[0], cells[1] = split
        fixed.append(cells)

    # Drop leading/trailing empty columns (common pdfplumber artifact on slide tables)
    while fixed and fixed[0] and all(not row[0] for row in fixed):
        fixed = [row[1:] for row in fixed if len(row) > 1]
    while fixed and fixed[0] and all(not row[-1] for row in fixed):
        fixed = [row[:-1] for row in fixed if len(row) > 1]

    if not fixed:
        return []

    ncol = max(len(r) for r in fixed)
    out: list[list[str]] = []
    for row in fixed:
        cells = row + [""] * max(0, ncol - len(row))
        cells = cells[:ncol]
        if ncol >= 2 and not cells[1]:
            split = split_merged_cell(cells[0])
            if split:
                cells[0], cells[1] = split
        out.append(cells)
    return out


def is_bullet_line(text: str) -> bool:
    return bool(_BULLET_PREFIX.match(text.strip()))


def is_likely_footer_line(text: str, *, page_height: float, line_top: float) -> bool:
    t = text.strip()
    if not t or line_top < page_height * 0.88:
        return False
    if len(t) < 60:
        return False
    letters = [c for c in t if c.isalpha()]
    if not letters:
        return False
    upper_ratio = sum(1 for c in letters if c.isupper()) / len(letters)
    return upper_ratio > 0.72


def is_fragmented_prose_row(cells: list[str]) -> bool:
    """Detect prose wrongly split across columns (e.g. 'Provide c' | 'ompetitive')."""
    nonempty = [c.strip() for c in cells if c.strip()]
    if len(nonempty) < 2:
        return False
    short = [c for c in nonempty if len(c) <= 16]
    if len(short) < max(2, len(nonempty) - 1):
        return False
    lowercase_starts = sum(
        1 for c in short
        if c and c[0].islower() and not _VALUE_CELL.search(c)
    )
    return lowercase_starts >= 2


def _row_value_columns(row: list[str]) -> tuple[str, str]:
    left = row[0] if row else ""
    right = row[1] if len(row) > 1 else ""
    if not right:
        split = split_merged_cell(left)
        if split:
            left, right = split
    return left, right


def is_valid_table_header(cells: list[str]) -> bool:
    """Header row must be short column labels — not prose clauses or data values."""
    if len(cells) < 2:
        return False
    left, right = cells[0].strip(), cells[1].strip()
    if not left or not right:
        return False
    if _VALUE_CELL.search(left) or _VALUE_CELL.search(right):
        return False
    if is_fragmented_prose_row([left, right]):
        return False
    if left.endswith((".", ",", ";")) or right.endswith((".", ",", ";")):
        return False
    if "/" in left or "/" in right:
        if len(left) > 40 or len(right) > 40:
            return False
        if re.search(
            r"\b(are|is|was|were|been|being|covered|provided|extended)\b",
            f"{left} {right}",
            re.I,
        ):
            return False
    if re.search(r"\b(are|is|was|were|been|being|covered|provided|extended)\b", left + " " + right, re.I):
        return False
    if len(left) > 30 or len(right) > 30:
        return False
    if right[0].islower():
        return False
    if len(left.split()) > 5 or len(right.split()) > 5:
        return False
    fragment_endings = (" and", " or", " the", " to", " at", " of", " in", " on")
    if any(left.endswith(s) or right.endswith(s) for s in fragment_endings):
        return False
    return True


def _count_filled_cells(row: list[str]) -> int:
    return sum(1 for c in row if str(c).strip())


def _cell_currency_count(cell: str) -> int:
    return len(_MULTI_CURRENCY.findall(cell or ""))


def is_degraded_table_fragment(rows: list[list[str]]) -> bool:
    """Reject partial grid slices misread as standalone 2-column tables."""
    if not rows:
        return True
    ncol = max(len(r) for r in rows)
    if ncol > 3:
        return False
    if ncol >= 3:
        return False
    for row in rows:
        for cell in row:
            text = str(cell or "").strip()
            if not text:
                continue
            if _cell_currency_count(text) >= 2:
                return True
            if "GST" in text and _cell_currency_count(text) >= 1 and len(text) > 25:
                return True
    if ncol == 2 and len(rows) >= 2:
        header = rows[0]
        if not is_valid_table_header(header):
            data = rows[1:]
            if sum(1 for r in data if _VALUE_CELL.search(" ".join(r))) >= 2:
                return True
    return False


def _rows_with_multi_cells(rows: list[list[str]], *, min_cells: int = 2) -> int:
    return sum(1 for r in rows if _count_filled_cells(r) >= min_cells)


def is_valid_typed_value_table(rows: list[list[str]]) -> bool:
    """2-column grids with currency/percent/numeric value column."""
    if len(rows) < 3:
        return False
    ncol = max(len(r) for r in rows)
    if ncol != 2:
        return False
    if not is_valid_table_header(rows[0]):
        return False
    if sum(1 for r in rows if is_fragmented_prose_row(r)) >= 2:
        return False

    data_rows = rows[1:]
    value_hits = 0
    empty_values = 0
    for row in data_rows:
        left, right = _row_value_columns(row)
        if not left:
            continue
        if right and _VALUE_CELL.search(right):
            value_hits += 1
        elif not right.strip():
            empty_values += 1
        if len(left) > 80 or len(right) > 80:
            return False
        if left.count("\n") > 1 or right.count("\n") > 1:
            return False

    if empty_values > len(data_rows) // 2:
        return False
    min_values = len(data_rows) if len(data_rows) <= 2 else max(2, int(len(data_rows) * 0.45))
    return value_hits >= min_values


def is_valid_label_value_table(rows: list[list[str]]) -> bool:
    """2-column key/value or metadata tables (Document Name | Value)."""
    if len(rows) < 2:
        return False
    ncol = max(len(r) for r in rows)
    if ncol != 2:
        return False
    if sum(1 for r in rows if is_fragmented_prose_row(r)) >= 2:
        return False
    if is_mispaired_column_list(rows):
        return False

    pairs = 0
    for row in rows:
        left, right = _row_value_columns(row)
        if not left or not right:
            continue
        if is_fragmented_prose_row([left, right]):
            continue
        if len(left) > 60 or len(right) > 200:
            continue
        if left.endswith((".", ";")) and len(left) > 40:
            continue
        pairs += 1

    return pairs >= max(2, int(len(rows) * 0.6))


def is_valid_plan_room_table(rows: list[list[str]]) -> bool:
    """2-column plan/room tables (Plan 350K | Small Suite)."""
    if len(rows) < 3:
        return False
    ncol = max(len(r) for r in rows)
    if ncol != 2:
        return False
    if not is_valid_table_header(rows[0]):
        return False
    data = rows[1:]
    hits = 0
    for row in data:
        left, right = _row_value_columns(row)
        if not left or not right:
            continue
        if re.match(r"^Plan\s+\d+[Kk]$", left, re.I) and 3 <= len(right) <= 40:
            hits += 1
    return hits >= max(2, len(data) - 1)


def _is_section_label(text: str) -> bool:
    return text.strip().lower() in _SECTION_LABELS


def is_valid_description_table(rows: list[list[str]]) -> bool:
    """2-column rank/category tables with long benefit descriptions in the value column."""
    if len(rows) < 4:
        return False
    ncol = max(len(r) for r in rows)
    if ncol != 2:
        return False
    if not is_valid_table_header(rows[0]):
        return False
    if sum(1 for r in rows if is_fragmented_prose_row(r)) >= 2:
        return False
    if any("•" in str(c) for r in rows for c in r):
        return False

    data = rows[1:]
    substantive = 0
    long_values = 0
    for row in data:
        left, right = _row_value_columns(row)
        if _is_section_label(left) and not right:
            continue
        if not left and not right:
            continue
        if left and len(left) <= 40:
            substantive += 1
        if right and len(right) >= 30:
            long_values += 1
        if len(left) > 120:
            return False

    return substantive >= 2 and long_values >= 2


def is_valid_grid_table(rows: list[list[str]]) -> bool:
    """Multi-column line-grid tables (policy matrices, band tables, summaries)."""
    if len(rows) < 2:
        return False
    ncol = max(len(r) for r in rows)
    if ncol < 3:
        return False

    if len(rows) == 2 and _count_filled_cells(rows[0]) >= 3 and _count_filled_cells(rows[1]) >= 3:
        if not any(is_fragmented_prose_row(r) for r in rows):
            return True

    if sum(1 for r in rows if is_fragmented_prose_row(r)) >= 2:
        return False
    if any("•" in str(c) for r in rows for c in r):
        return False

    header_rows = rows[: min(2, len(rows))]
    for header in header_rows:
        if is_fragmented_prose_row(header):
            return False
        nonempty = [c.strip() for c in header if c.strip()]
        if nonempty and all(len(c) > 100 for c in nonempty):
            return False

    data = rows[1:] if len(rows) > 2 else rows
    prose_blob_rows = sum(
        1 for r in data
        if _count_filled_cells(r) == 1 and max((len(str(c)) for c in r if str(c).strip()), default=0) > 140
    )
    if prose_blob_rows > len(data) // 2:
        return False

    multi_cell = _rows_with_multi_cells(data, min_cells=2)
    if multi_cell < max(2, len(data) // 4):
        return False

    if ncol == 3:
        bulletish = sum(
            1 for r in data
            if r and (is_bullet_line(str(r[0])) or str(r[0]).strip() in {"•", "-"})
        )
        if bulletish >= 2:
            return False

    return True


def is_valid_data_table(rows: list[list[str]]) -> bool:
    """Validate real tabular grids — reject slide prose, accept 2-col and wide grids."""
    if len(rows) < 2:
        return False
    if is_degraded_table_fragment(rows):
        return False

    ncol = max(len(r) for r in rows)
    if ncol < 2:
        return False

    if ncol >= 3:
        return is_valid_grid_table(rows)
    if is_valid_typed_value_table(rows):
        return True
    if is_valid_plan_room_table(rows):
        return True
    if is_valid_description_table(rows):
        return True
    return is_valid_label_value_table(rows)


def table_quality_score(rows: list[list[str]]) -> int:
    if not is_valid_data_table(rows):
        return 0
    ncol = max(len(r) for r in rows)
    score = len(rows) * 15
    data = rows[1:] if len(rows) > 1 else rows
    value_hits = sum(
        1 for r in data
        if ncol == 2 and _VALUE_CELL.search(_row_value_columns(r)[1])
    )
    score += value_hits * 8
    if ncol == 2:
        score += 20
    else:
        score += ncol * 4
        score += _rows_with_multi_cells(data) * 5
    return score


def is_valid_table(rows: list[list[str]]) -> bool:
    return is_valid_data_table(rows)


def detect_column_split_x(words: list[dict[str, Any]], *, min_gap: float = 25.0) -> float | None:
    if len(words) < 6:
        return None
    centers = sorted((float(w["x0"]) + float(w["x1"])) / 2.0 for w in words)
    best_gap = 0.0
    split: float | None = None
    for i in range(len(centers) - 1):
        gap = centers[i + 1] - centers[i]
        if gap > best_gap:
            best_gap = gap
            split = (centers[i] + centers[i + 1]) / 2.0
    if best_gap >= min_gap:
        return split

    value_words = [w for w in words if _VALUE_CELL.search(w["text"])]
    label_words = [
        w for w in words
        if not _VALUE_CELL.search(w["text"]) and len(w["text"]) <= 20
    ]
    if len(value_words) >= 3 and len(label_words) >= 3:
        vx = sum((float(w["x0"]) + float(w["x1"])) / 2.0 for w in value_words) / len(value_words)
        lx = sum((float(w["x0"]) + float(w["x1"])) / 2.0 for w in label_words) / len(label_words)
        if vx - lx >= 20:
            return (lx + vx) / 2.0
    return None


def group_words_by_line(words: list[dict[str, Any]], *, y_tol: float = 4.0) -> dict[int, list[dict[str, Any]]]:
    by_line: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for w in words:
        by_line[int(round(float(w["top"]) / y_tol))].append(w)
    return by_line


def line_columns(line_words: list[dict[str, Any]], split_x: float) -> tuple[str, str]:
    left = " ".join(
        w["text"] for w in sorted(line_words, key=lambda z: float(z["x0"]))
        if (float(w["x0"]) + float(w["x1"])) / 2.0 < split_x
    ).strip()
    right = " ".join(
        w["text"] for w in sorted(line_words, key=lambda z: float(z["x0"]))
        if (float(w["x0"]) + float(w["x1"])) / 2.0 >= split_x
    ).strip()
    return left, right


def is_header_pair(left: str, right: str) -> bool:
    return is_valid_table_header([left, right])


def is_structured_data_pair(left: str, right: str) -> bool:
    if is_bullet_line(left) or is_bullet_line(right):
        return False
    if not left or is_fragmented_prose_row([left, right]):
        return False
    if right and _VALUE_CELL.search(right):
        return True
    merged = split_merged_cell(left)
    return merged is not None and bool(_VALUE_CELL.search(merged[1]))


def _words_inside_bbox(
    words: list[dict[str, Any]],
    bbox: tuple[float, float, float, float],
    *,
    padding: float = 2.0,
) -> list[dict[str, Any]]:
    x0, top, x1, bottom = bbox
    x0 -= padding
    top -= padding
    x1 += padding
    bottom += padding
    scoped: list[dict[str, Any]] = []
    for w in words:
        cx = (float(w["x0"]) + float(w["x1"])) / 2.0
        cy = (float(w["top"]) + float(w["bottom"])) / 2.0
        if x0 <= cx <= x1 and top <= cy <= bottom:
            scoped.append(w)
    return scoped


def _line_pairs_from_words(
    words: list[dict[str, Any]],
    split_x: float,
    *,
    y_tol: float = 4.0,
) -> list[tuple[str, str, float]]:
    by_line = group_words_by_line(words, y_tol=y_tol)
    pairs: list[tuple[str, str, float]] = []
    for bucket in sorted(by_line):
        left, right = line_columns(by_line[bucket], split_x)
        if left or right:
            pairs.append((left, right, float(bucket * y_tol)))
    return pairs


def _find_header_span(pairs: list[tuple[str, str, float]]) -> tuple[int, list[str]] | None:
    """Locate a 1–3 line header block and return its inclusive end index."""
    limit = min(len(pairs), 6)
    for start in range(limit):
        left_parts: list[str] = []
        right_parts: list[str] = []
        for end in range(start, min(start + 4, len(pairs))):
            left, right, _ = pairs[end]
            if left:
                left_parts.append(left)
            if right:
                right_parts.append(right)
            header_left = " ".join(left_parts).strip()
            header_right = " ".join(right_parts).strip()
            if not header_left or not header_right:
                continue
            if is_valid_table_header([header_left, header_right]):
                return end, [header_left, header_right]
    return None


def _repair_description_rows(pairs: list[tuple[str, str, float]]) -> list[list[str]]:
    """Build rank/description rows where values span multiple wrapped lines."""
    rows: list[list[str]] = []
    current_left = ""
    current_right = ""
    pending_preface_right = ""

    def flush() -> None:
        nonlocal current_left, current_right
        if not current_left and not current_right:
            return
        if not current_left and current_right and rows:
            prev_left, prev_right = rows[-1]
            rows[-1] = [prev_left, f"{prev_right} {current_right}".strip()]
            current_left = ""
            current_right = ""
            return
        rows.append([current_left.strip(), current_right.strip()])
        current_left = ""
        current_right = ""

    for left, right, _top in pairs:
        left = left.strip()
        right = right.strip()

        if _is_section_label(left) and not right:
            flush()
            pending_preface_right = ""
            rows.append([left, ""])
            continue

        if left and right:
            if pending_preface_right:
                right = f"{pending_preface_right} {right}".strip()
                pending_preface_right = ""
            if current_left and current_left != left:
                flush()
            current_left = left
            current_right = f"{current_right} {right}".strip() if current_right else right
            continue

        if not left and right:
            if current_left and len(current_right) > 120:
                pending_preface_right = (
                    f"{pending_preface_right} {right}".strip() if pending_preface_right else right
                )
            elif current_left:
                current_right = f"{current_right} {right}".strip() if current_right else right
            else:
                pending_preface_right = (
                    f"{pending_preface_right} {right}".strip() if pending_preface_right else right
                )
            continue

        if left and not right:
            if current_left and current_left != left:
                flush()
            if pending_preface_right:
                current_left = left
                current_right = pending_preface_right
                pending_preface_right = ""
            elif current_right:
                flush()
                current_left = left
            else:
                current_left = f"{current_left} {left}".strip() if current_left else left

    flush()
    return rows


def _merge_dependent_rank_rows(rows: list[list[str]]) -> list[list[str]]:
    """Join 'Dependents of' label lines with the following rank qualifier."""
    merged: list[list[str]] = []
    i = 0
    while i < len(rows):
        left, right = rows[i][0].strip(), rows[i][1].strip() if len(rows[i]) > 1 else ""
        if (
            left.lower() == "dependents of"
            and i + 1 < len(rows)
            and rows[i + 1][0].strip()
            and not _is_section_label(rows[i + 1][0])
        ):
            nleft = rows[i + 1][0].strip()
            nright = rows[i + 1][1].strip() if len(rows[i + 1]) > 1 else ""
            combined_right = " ".join(part for part in (right, nright) if part).strip()
            merged.append([f"{left} {nleft}".strip(), combined_right])
            i += 2
            continue
        merged.append([left, right])
        i += 1
    return merged


def _extend_header_rows(
    header: list[str],
    pairs: list[tuple[str, str, float]],
) -> tuple[list[str], list[tuple[str, str, float]]]:
    """Merge short header continuation lines (Classification, (MBL), etc.)."""
    left, right = header[0].strip(), header[1].strip()
    rest = list(pairs)
    while rest:
        nleft, nright, _ = rest[0]
        nleft = nleft.strip()
        nright = nright.strip()
        if nleft and not nright and len(nleft) <= 24 and not _VALUE_CELL.search(nleft):
            if _is_section_label(nleft):
                break
            left = f"{left} {nleft}".strip()
            rest.pop(0)
            continue
        if not nleft and nright and nright.startswith("(") and len(nright) <= 12:
            right = f"{right} {nright}".strip()
            rest.pop(0)
            continue
        if not nleft and nright and not left and len(nright) <= 30:
            right = f"{right} {nright}".strip()
            rest.pop(0)
            continue
        break
    return [left, right], rest


def build_table_from_bbox_words(
    words: list[dict[str, Any]],
    *,
    bbox: tuple[float, float, float, float],
    page_height: float,
) -> list[list[str]] | None:
    """Extract one table using word geometry scoped to a pdfplumber table bbox."""
    scoped = _words_inside_bbox(words, bbox)
    if len(scoped) < 6:
        return None

    split_x = detect_column_split_x(scoped, min_gap=12.0)
    if split_x is None:
        return None

    pairs = _line_pairs_from_words(scoped, split_x)
    if len(pairs) < 3:
        return None

    header_info = _find_header_span(pairs)
    if not header_info:
        return None
    header_end, header = header_info
    data_pairs = [
        (l, r, t) for l, r, t in pairs[header_end + 1:]
        if not is_likely_footer_line(f"{l} {r}", page_height=page_height, line_top=t)
    ]
    header, data_pairs = _extend_header_rows(header, data_pairs)
    if not is_valid_table_header(header):
        return None
    if not data_pairs:
        return None

    header_right = header[1].lower()
    if "ecu/ape" in header_right or (
        "benefit" in header_right and "limit" not in header_right and "mbl" not in header_right
    ):
        body = _repair_description_rows(data_pairs)
        body = _merge_dependent_rank_rows(body)
        rows = [header] + [r for r in body if r[0] or r[1]]
        if is_valid_data_table(rows):
            return rows
        return None

    raw_rows = [[l, r] for l, r, _ in data_pairs]
    body = repair_two_column_rows(raw_rows)
    rows = [header] + [r for r in body if r[0] or r[1]]
    standardized = standardize_table_rows(rows)
    if is_valid_data_table(standardized):
        return standardized
    return None


def rebuild_table_from_word_columns(
    words: list[dict[str, Any]],
    *,
    page_height: float,
) -> list[list[str]] | None:
    split_x = detect_column_split_x(words)
    if split_x is None:
        return None

    by_line = group_words_by_line(words)
    best_rows: list[list[str]] | None = None
    best_score = 0

    for header_bucket in sorted(by_line):
        header_left, header_right = line_columns(by_line[header_bucket], split_x)
        if not is_header_pair(header_left, header_right):
            continue

        rows: list[list[str]] = [[header_left, header_right]]
        for bucket in sorted(by_line):
            if bucket <= header_bucket:
                continue
            left, right = line_columns(by_line[bucket], split_x)
            top = float(bucket * 4)
            if is_likely_footer_line(f"{left} {right}", page_height=page_height, line_top=top):
                break
            merged = split_merged_cell(left)
            if merged and not right:
                left, right = merged
            if is_structured_data_pair(left, right):
                rows.append([left, right])
            elif len(rows) > 1:
                break

        normalized = normalize_table_rows(rows)
        if is_valid_data_table(normalized):
            score = table_quality_score(normalized)
            if score > best_score:
                best_score = score
                best_rows = normalized

    return best_rows


def words_to_reading_lines(
    words: list[dict[str, Any]],
    *,
    page_height: float,
    y_tol: float = 6.0,
) -> list[str]:
    if not words:
        return []
    buckets: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for w in words:
        buckets[int(round(float(w["top"]) / y_tol))].append(w)
    lines: list[str] = []
    for key in sorted(buckets):
        line_words = sorted(buckets[key], key=lambda w: float(w["x0"]))
        text = " ".join(w["text"] for w in line_words).strip()
        top = float(key * y_tol)
        if not text or is_likely_footer_line(text, page_height=page_height, line_top=top):
            continue
        lines.append(text)
    return lines
