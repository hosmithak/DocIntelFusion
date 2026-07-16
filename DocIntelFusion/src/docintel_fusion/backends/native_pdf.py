"""Fast native PDF text extraction — bypasses Marker OCR when a text layer exists."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from docintel_fusion.backends.base import AdapterResult
from docintel_fusion.backends.pdf_geometry import (
    build_table_from_bbox_words,
    extract_presentation_prose,
    is_likely_footer_line,
    is_valid_data_table,
    pick_best_table_extraction,
    standardize_table_rows,
    table_quality_score,
    words_to_reading_lines,
)


def _page_has_meaningful_text(text: str, *, min_chars: int = 80) -> bool:
    return len((text or "").strip()) >= min_chars


def _extract_page_text(page: Any) -> str:
    words = page.extract_words() or []
    page_height = float(getattr(page, "height", 792) or 792)
    if words:
        lines = words_to_reading_lines(words, page_height=page_height)
        if lines:
            return "\n".join(lines)
    text = page.extract_text() or ""
    if _page_has_meaningful_text(text, min_chars=40):
        return text.strip()
    return (page.extract_text(layout=True) or "").strip()


def _dedupe_page_tables(tables: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep distinct validated tables per page (header signature + row content)."""
    if len(tables) <= 1:
        return tables
    scored = sorted(
        tables,
        key=lambda t: table_quality_score(t.get("rows") or []),
        reverse=True,
    )
    kept: list[dict[str, Any]] = []
    for tbl in scored:
        rows = tbl.get("rows") or []
        if not rows:
            continue
        header_sig = tuple(str(c).strip().lower() for c in rows[0])
        if any(
            tuple(str(c).strip().lower() for c in (t.get("rows") or [{}])[0])
            == header_sig
            for t in kept
        ):
            continue
        if any((t.get("rows") or []) == rows for t in kept):
            continue
        kept.append(tbl)
    return kept


def _table_header_signature(rows: list[list[str]]) -> tuple[str, ...]:
    if not rows:
        return ()
    return tuple(str(c).strip().lower() for c in rows[0])


def _table_bboxes(page: Any) -> list[tuple[float, float, float, float]]:
    bboxes: list[tuple[float, float, float, float]] = []
    try:
        for found in page.find_tables(
            table_settings={"vertical_strategy": "lines", "horizontal_strategy": "lines"},
        ) or []:
            if found.bbox:
                bboxes.append(tuple(found.bbox))
    except Exception:
        pass
    return bboxes


def _word_inside_bbox(word: dict[str, Any], bbox: tuple[float, float, float, float]) -> bool:
    cx = (float(word["x0"]) + float(word["x1"])) / 2.0
    cy = (float(word["top"]) + float(word["bottom"])) / 2.0
    x0, top, x1, bottom = bbox
    return x0 <= cx <= x1 and top <= cy <= bottom


def _words_outside_tables(words: list[dict[str, Any]], bboxes: list[tuple[float, float, float, float]]) -> list[dict[str, Any]]:
    if not bboxes:
        return words
    return [
        w for w in words
        if not any(_word_inside_bbox(w, b) for b in bboxes)
    ]


def _extracted_table_bboxes(page_tables: list[dict[str, Any]]) -> list[tuple[float, float, float, float]]:
    """Use only validated extracted table regions — ignore full-page layout false positives."""
    bboxes: list[tuple[float, float, float, float]] = []
    for table in page_tables:
        raw = table.get("bbox") or []
        if len(raw) >= 4:
            bboxes.append((float(raw[0]), float(raw[1]), float(raw[2]), float(raw[3])))
    return bboxes


def _prose_blocks_from_page(
    page: Any,
    *,
    page_idx: int,
    page_height: float,
    page_width: float,
    table_bboxes: list[tuple[float, float, float, float]],
) -> tuple[str, list[dict[str, Any]]]:
    words = page.extract_words() or []
    presentation = extract_presentation_prose(
        words,
        page_height=page_height,
        page_width=page_width,
        table_bboxes=table_bboxes or None,
    )
    if presentation:
        text, page_blocks = presentation
        for block in page_blocks:
            block["page"] = page_idx
            block["confidence"] = 1.0
        return text, page_blocks

    scoped = _words_outside_tables(words, table_bboxes)
    if scoped:
        lines = words_to_reading_lines(scoped, page_height=page_height)
        if lines:
            text = "\n".join(lines)
            return text, [{
                "text": text,
                "label": "text",
                "block_type": "text",
                "page": page_idx,
                "confidence": 1.0,
            }]

    text = _extract_page_text(page).strip()
    if not text:
        return "", []
    return text, [{
        "text": text,
        "label": "text",
        "block_type": "text",
        "page": page_idx,
        "confidence": 1.0,
    }]


def _extract_page_tables(page: Any, page_idx: int) -> list[dict[str, Any]]:
    """Extract validated line-grid tables scoped to pdfplumber table bounding boxes."""
    words = page.extract_words() or []
    page_height = float(getattr(page, "height", 792) or 792)
    found: list[dict[str, Any]] = []

    seen_headers: set[tuple[str, ...]] = set()

    try:
        table_objects = page.find_tables(
            table_settings={"vertical_strategy": "lines", "horizontal_strategy": "lines"},
        ) or []
    except Exception:
        table_objects = []

    for table_obj in table_objects:
        bbox = tuple(table_obj.bbox) if table_obj.bbox else None
        if not bbox:
            continue
        width = float(bbox[2]) - float(bbox[0])
        height = float(bbox[3]) - float(bbox[1])
        if width < 80 or height < 40:
            continue
        page_width = float(getattr(page, "width", 612) or 612)
        if width > page_width * 0.82 and height > page_height * 0.65:
            continue

        candidates: list[tuple[str, list[list[str]]]] = []

        try:
            raw = table_obj.extract() or []
        except Exception:
            raw = []
        line_rows = standardize_table_rows(raw or [])
        if line_rows and is_valid_data_table(line_rows):
            candidates.append(("pdfplumber_lines", line_rows))

        rebuilt = build_table_from_bbox_words(
            words,
            bbox=bbox,  # type: ignore[arg-type]
            page_height=page_height,
        )
        if rebuilt and is_valid_data_table(rebuilt):
            candidates.append(("bbox_geometry", rebuilt))

        picked = pick_best_table_extraction(candidates)
        if not picked:
            continue
        source, rows = picked
        header_sig = _table_header_signature(rows)
        if header_sig in seen_headers:
            continue
        seen_headers.add(header_sig)
        found.append({
            "page": page_idx,
            "rows": rows,
            "bbox": list(bbox),
            "source": source,
        })

    found.sort(key=lambda t: (t.get("bbox") or [0, 0, 0, 0])[1])
    return _dedupe_page_tables(found)


def probe_digital_pdf(
    source_path: str | Path,
    *,
    sample_pages: int = 4,
    min_chars: int = 80,
) -> bool:
    """Lightweight text-layer probe when the MinerU router classify is unavailable."""
    path = Path(source_path)
    if path.suffix.lower() != ".pdf":
        return False
    try:
        import pdfplumber
    except ImportError:
        return False
    try:
        with pdfplumber.open(path) as pdf:
            if not pdf.pages:
                return False
            sample = pdf.pages[: min(len(pdf.pages), sample_pages)]
            digital = sum(
                1
                for page in sample
                if _page_has_meaningful_text((page.extract_text() or "").strip(), min_chars=min_chars)
            )
            return digital >= max(1, len(sample) // 2)
    except Exception:
        return False


def extract_native_pdf(source_path: str | Path, *, min_chars_per_page: int = 80) -> AdapterResult | None:
    path = Path(source_path)
    if path.suffix.lower() != ".pdf":
        return None
    try:
        import pdfplumber
    except ImportError:
        return None

    blocks: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []
    md_parts: list[str] = []
    page_breakdown: list[dict[str, Any]] = []
    digital_pages = 0
    scanned_pages = 0

    try:
        with pdfplumber.open(path) as pdf:
            for page_idx, page in enumerate(pdf.pages):
                page_height = float(getattr(page, "height", 792) or 792)
                words = page.extract_words() or []
                raw_text = (page.extract_text() or "").strip()
                image_count = len(getattr(page, "images", None) or [])

                page_tables = _extract_page_tables(page, page_idx)
                tables.extend(page_tables)

                table_bboxes = _extracted_table_bboxes(page_tables)
                page_width = float(getattr(page, "width", 612) or 612)
                text, page_blocks = _prose_blocks_from_page(
                    page,
                    page_idx=page_idx,
                    page_height=page_height,
                    page_width=page_width,
                    table_bboxes=table_bboxes,
                )

                is_digital = _page_has_meaningful_text(text or raw_text, min_chars=min_chars_per_page)
                if is_digital:
                    digital_pages += 1
                elif words:
                    scanned_pages += 1

                page_breakdown.append({
                    "page": page_idx + 1,
                    "type": "digital" if is_digital else "scanned",
                    "text_chars": len(raw_text or text),
                    "images": image_count,
                    "needs_ocr": not is_digital,
                })

                if text:
                    md_parts.append(f"## Page {page_idx + 1}\n\n{text}")
                    for block in page_blocks:
                        block_text = str(block.get("text") or "").strip()
                        if not block_text:
                            continue
                        if block.get("block_type") == "text" and "\n" in block_text:
                            cleaned_lines: list[str] = []
                            for line in block_text.splitlines():
                                line = line.strip()
                                if not line:
                                    continue
                                if is_likely_footer_line(
                                    line,
                                    page_height=page_height,
                                    line_top=page_height * 0.9,
                                ):
                                    continue
                                cleaned_lines.append(line)
                            if not cleaned_lines:
                                continue
                            block = {**block, "text": "\n".join(cleaned_lines)}
                        blocks.append(block)
    except Exception:
        return None

    if digital_pages == 0 and not tables:
        return None

    classify = "pdftext" if digital_pages >= scanned_pages else "ocr"
    markdown = "\n\n".join(md_parts)
    return AdapterResult(
        framework="native_pdf",
        success=True,
        markdown=markdown,
        blocks=blocks,
        tables=tables,
        classify=classify,
        raw={
            "digital_pages": digital_pages,
            "scanned_pages": scanned_pages,
            "presentation_style": digital_pages >= 8,
            "page_breakdown": page_breakdown,
        },
    )
