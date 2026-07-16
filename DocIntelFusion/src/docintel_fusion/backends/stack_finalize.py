"""Finalize stack outputs — canonical text, tables, figures."""

from __future__ import annotations

import base64
import io
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from docintel_fusion.backends.pdf_geometry import is_valid_data_table, table_quality_score
from docintel_fusion.backends.stack_probe import build_stack_probe
from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import BBox, Confidence, ExtractionBlock, ModelProvenance, TableCell, TableStructure

_CAPTION_HINT = re.compile(
    r"\b(architecture|diagram|figure|flow|chart|illustration|sample)\b",
    re.I,
)


def _crop_figure_image(pdf_path: str, page: int, bbox: list[float] | BBox) -> tuple[str, str]:
    import pdfplumber

    if isinstance(bbox, BBox):
        x0, y0, x1, y1, page = bbox.x0, bbox.y0, bbox.x1, bbox.y1, bbox.page
    else:
        if len(bbox) < 4:
            raise ValueError("bbox too small")
        x0, y0, x1, y1 = map(float, bbox[:4])

    with pdfplumber.open(pdf_path) as pdf:
        pg = pdf.pages[page]
        x0 = max(0.0, x0)
        y0 = max(0.0, y0)
        x1 = min(float(pg.width), x1)
        y1 = min(float(pg.height), y1)
        if x1 <= x0 or y1 <= y0:
            raise ValueError(f"invalid crop {(x0, y0, x1, y1)}")
        pil = pg.crop((x0, y0, x1, y1)).to_image(resolution=180).original
        buf = io.BytesIO()
        pil.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode("ascii"), "image/png"


def _table_cell_count(table: dict[str, Any]) -> int:
    rows = table.get("rows") or []
    if rows:
        return sum(len(r) for r in rows)
    html = table.get("html") or ""
    return html.count("<td>") + html.count("<th>")


def _adapter_table_to_structure(table: dict[str, Any], framework: str) -> TableStructure | None:
    rows_data = table.get("rows") or []
    if not rows_data:
        html = table.get("html") or ""
        if html:
            from docintel_fusion.backends.mineru import _html_to_rows

            rows_data = _html_to_rows(html)
    if rows_data:
        from docintel_fusion.backends.pdf_geometry import standardize_table_rows

        rows_data = standardize_table_rows(rows_data)
    if not rows_data:
        return None
    cols = max(len(r) for r in rows_data)
    cells = [
        TableCell(row=r, col=c, text=str(val), confidence=Confidence(value=0.9))
        for r, row in enumerate(rows_data)
        for c, val in enumerate(row)
    ]
    page = int(table.get("page", 0))
    bbox_raw = table.get("bbox") or []
    bbox = BBox(
        x0=float(bbox_raw[0]) if len(bbox_raw) > 0 else 0,
        y0=float(bbox_raw[1]) if len(bbox_raw) > 1 else 0,
        x1=float(bbox_raw[2]) if len(bbox_raw) > 2 else 100,
        y1=float(bbox_raw[3]) if len(bbox_raw) > 3 else 20,
        page=page,
    )
    return TableStructure(
        page=page,
        bbox=bbox,
        rows=len(rows_data),
        cols=cols,
        cells=cells,
        confidence=Confidence(value=0.9, label=framework),
        provenance=[ModelProvenance(model_id=f"{framework}-stack", stage="tables", backend=framework)],
    )


def _tables_from_markdown_pipes(md: str, *, framework: str) -> list[TableStructure]:
    """Parse GitHub-style pipe tables from markdown when backends omit row cells."""
    lines = [ln.strip() for ln in md.splitlines()]
    tables: list[TableStructure] = []
    block: list[str] = []
    for ln in lines:
        if ln.startswith("|") and ln.endswith("|"):
            block.append(ln)
        elif block:
            struct = _pipe_block_to_structure(block, framework=framework)
            if struct:
                tables.append(struct)
            block = []
    if block:
        struct = _pipe_block_to_structure(block, framework=framework)
        if struct:
            tables.append(struct)
    return tables


def _pipe_block_to_structure(block: list[str], *, framework: str) -> TableStructure | None:
    if len(block) < 2:
        return None
    rows: list[list[str]] = []
    for ln in block:
        if re.match(r"^\|\s*[-:]+", ln):
            continue
        cells = [c.strip() for c in ln.strip("|").split("|")]
        if any(cells):
            rows.append(cells)
    if not rows or not is_valid_data_table(rows):
        return None
    cols = max(len(r) for r in rows)
    cells = [
        TableCell(row=r, col=c, text=str(val), confidence=Confidence(value=0.88))
        for r, row in enumerate(rows)
        for c, val in enumerate(row)
    ]
    prov = ModelProvenance(model_id=f"{framework}-stack", stage="tables", backend=framework)
    return TableStructure(
        page=0,
        bbox=BBox(x0=0, y0=0, x1=600, y1=200, page=0),
        rows=len(rows),
        cols=cols,
        cells=cells,
        confidence=Confidence(value=0.88, label=framework),
        provenance=[prov],
    )


def _rows_from_structure(struct: TableStructure) -> list[list[str]]:
    rows: list[list[str]] = [[""] * struct.cols for _ in range(struct.rows)]
    for cell in struct.cells:
        if 0 <= cell.row < struct.rows and 0 <= cell.col < struct.cols:
            rows[cell.row][cell.col] = cell.text
    return rows


def _table_structure_score(struct: TableStructure) -> int:
    rows = _rows_from_structure(struct)
    return table_quality_score(rows)


def _pick_best_tables(*sources: AdapterResult) -> list[TableStructure]:
    candidates: list[tuple[int, TableStructure]] = []
    for src in sources:
        if not src.success:
            continue
        for table in src.tables:
            rows = table.get("rows") or []
            if rows and not is_valid_data_table(normalize_rows := [
                [str(c or "").strip() for c in row] for row in rows
            ]):
                continue
            struct = _adapter_table_to_structure(table, src.framework)
            if not struct or not struct.cells:
                continue
            score = _table_structure_score(struct)
            if score <= 0:
                continue
            candidates.append((score, struct))
    if not candidates:
        return []
    candidates.sort(key=lambda x: x[0], reverse=True)
    per_page: dict[int, list[TableStructure]] = defaultdict(list)
    for _score, struct in candidates:
        page_list = per_page[struct.page]
        if page_list:
            best = page_list[0]
            if struct.cols < best.cols and struct.cols <= 3 and best.cols >= 5:
                continue
            if struct.cols == 2 and best.cols >= 5:
                continue
            if any(s.rows == struct.rows and s.cols == struct.cols for s in page_list):
                continue
            if len(page_list) >= 3:
                continue
        page_list.append(struct)
    picked: list[TableStructure] = []
    for page in sorted(per_page):
        picked.extend(per_page[page])
    return picked


def _has_presentation_blocks(blocks: list[dict[str, Any]]) -> bool:
    return any(b.get("block_type") in {"side_heading", "title"} for b in blocks)


def _blocks_from_adapter(
    blocks: list[dict[str, Any]],
    *,
    framework: str,
) -> list[ExtractionBlock]:
    prov = ModelProvenance(model_id=f"{framework}-stack", stage="text", backend=framework)
    out: list[ExtractionBlock] = []
    y = 0.0
    for block in blocks:
        text = str(block.get("text") or "").strip()
        if not text:
            continue
        page = int(block.get("page", 0))
        block_type = block.get("block_type") or block.get("label") or "text"
        if block_type in {"title", "paragraph_title"}:
            block_type = "title"
        elif block_type not in {"side_heading", "title", "text"}:
            block_type = "text"
        out.append(
            ExtractionBlock(
                text=text,
                bbox=BBox(x0=0, y0=y, x1=600, y1=y + 20, page=page),
                block_type=block_type,
                confidence=Confidence(value=0.95),
                provenance=prov,
            )
        )
        y += 20.0
    return out


def _markdown_to_blocks(markdown: str, *, framework: str) -> list[ExtractionBlock]:
    prov = ModelProvenance(model_id=f"{framework}-stack", stage="text", backend=framework)
    blocks: list[ExtractionBlock] = []
    page = 0
    y = 0.0
    sections = re.split(r"(?=^## Page \d+\s*$)", markdown.strip(), flags=re.M)
    for section in sections:
        section = section.strip()
        if not section:
            continue
        page_match = re.match(r"^## Page (\d+)\s*$", section.splitlines()[0] if section else "")
        if page_match:
            page = max(0, int(page_match.group(1)) - 1)
            section = "\n".join(section.splitlines()[1:]).strip()
        for para in re.split(r"\n\s*\n", section):
            text = para.strip()
            if not text or text.startswith("!["):
                continue
            first_line = text.splitlines()[0] if text else ""
            if first_line.startswith("### "):
                block_type = "side_heading"
                clean = first_line[4:].strip()
            elif first_line.startswith("# "):
                block_type = "title"
                clean = first_line[2:].strip()
            elif first_line.startswith("## "):
                block_type = "title"
                clean = first_line[3:].strip()
            elif text.startswith("- ") or "\n- " in text:
                block_type = "text"
                clean = text
            else:
                block_type = "text"
                clean = re.sub(r"(?m)^#+\s*", "", text).strip()
                clean = re.sub(r"\s*\n\s*", " ", clean).strip()
            if not clean:
                continue
            blocks.append(
                ExtractionBlock(
                    text=clean,
                    bbox=BBox(x0=0, y0=y, x1=600, y1=y + 20, page=page),
                    block_type=block_type,
                    confidence=Confidence(value=0.95),
                    provenance=prov,
                )
            )
            y += 20.0
    return blocks


def _extract_pdf_figures(pdf_path: str, *, max_area_ratio: float = 1.0) -> list[dict[str, Any]]:
    """Detect and crop embedded PDF images using pdfplumber (PDF-point coordinates)."""
    from docintel_fusion.models.figure.basic import _figure_record
    from docintel_fusion.models.layout.figure_detect import detect_embedded_figures

    figures: list[dict[str, Any]] = []
    try:
        import pdfplumber

        with pdfplumber.open(pdf_path) as pdf:
            for page_idx in range(len(pdf.pages)):
                for region in detect_embedded_figures(
                    pdf_path, page_idx, max_area_ratio=max_area_ratio,
                ):
                    try:
                        figures.append(_figure_record(region, pdf_path))
                    except Exception:
                        figures.append({
                            "page": page_idx,
                            "caption": region.text or "Figure",
                            "figure_type": region.confidence.label,
                            "bbox": region.bbox.model_dump(),
                        })
    except Exception:
        return []
    return figures


def _enrich_figures(figures: list[dict[str, Any]], pdf_path: str) -> list[dict[str, Any]]:
    enriched: list[dict[str, Any]] = []
    for idx, fig in enumerate(figures):
        caption = (fig.get("caption") or f"Figure {idx + 1}").strip()
        page = int(fig.get("page", 0))
        bbox = fig.get("bbox") or []
        record: dict[str, Any] = {
            "page": page,
            "caption": caption,
            "figure_type": (
                "architecture_diagram" if _CAPTION_HINT.search(caption) else "figure"
            ),
            "bbox": bbox,
        }
        if fig.get("image_base64"):
            record["image_base64"] = fig["image_base64"]
            record["image_mime"] = fig.get("image_mime", "image/png")
        elif Path(pdf_path).suffix.lower() == ".pdf" and bbox:
            try:
                # MinerU bboxes are often pixel coords — only crop when PDF-sized
                max_coord = max(float(v) for v in bbox[:4]) if len(bbox) >= 4 else 0
                if max_coord <= 900:
                    b64, mime = _crop_figure_image(pdf_path, page, bbox)
                    record["image_base64"] = b64
                    record["image_mime"] = mime
            except Exception as exc:
                record["crop_error"] = str(exc)
        enriched.append(record)

    if not any(f.get("image_base64") for f in enriched) and Path(pdf_path).suffix.lower() == ".pdf":
        pdf_figs = _extract_pdf_figures(pdf_path)
        if pdf_figs:
            return pdf_figs
    return enriched


def _markdown_quality_score(md: str) -> int:
    score = len(md)
    score += md.count("|") * 5
    score += md.count("\n-") * 10
    score += md.count("\n### ") * 80
    score += md.count("\n# ") * 30
    return score


def _pick_canonical_markdown(primary: AdapterResult, supplements: list[AdapterResult]) -> tuple[str, str]:
    """Pick the most complete markdown across primary + supplements."""
    candidates: list[tuple[int, str, str]] = []
    for src in (primary, *supplements):
        if not src.success:
            continue
        md = (src.markdown or "").strip()
        if not md:
            continue
        candidates.append((_markdown_quality_score(md), md, src.framework))
    if not candidates:
        return "", primary.framework
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1], candidates[0][2]


def _markdown_has_table(md: str) -> bool:
    lines = [ln.strip() for ln in md.splitlines() if ln.strip()]
    pipe_rows = sum(1 for ln in lines if ln.startswith("|") and ln.endswith("|"))
    return pipe_rows >= 2


def _resolve_markdown_image_placeholders(md: str, figures: list[dict[str, Any]]) -> str:
    """Replace Marker-style ![](_page_N_...) with figure captions when images are extracted separately."""
    if not figures:
        return md
    # Drop broken image refs — figures render in Figures tab / figure blocks below
    return re.sub(r"!\[[^\]]*\]\([^)]+\)\s*", "", md)


def _figure_bbox_signature(fig: dict[str, Any]) -> tuple[int, int, int] | None:
    bbox = fig.get("bbox") or []
    if isinstance(bbox, dict):
        x0, y0 = float(bbox.get("x0", 0)), float(bbox.get("y0", 0))
        x1, y1 = float(bbox.get("x1", 0)), float(bbox.get("y1", 0))
    elif len(bbox) >= 4:
        x0, y0, x1, y1 = (float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]))
    else:
        return None
    return (round(x1 - x0), round(y1 - y0), round(y0))


def _finalize_figure_list(figures: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep figures with actual image data; drop decorative duplicates across pages."""
    with_images = [f for f in figures if f.get("image_base64")]
    if with_images:
        by_sig: dict[tuple[int, int, int], dict[str, Any]] = {}
        for fig in with_images:
            sig = _figure_bbox_signature(fig)
            page = int(fig.get("page", 0))
            if sig is None:
                by_sig[(page, 0, 0)] = fig
                continue
            prev = by_sig.get(sig)
            if not prev or page < int(prev.get("page", 999)):
                by_sig[sig] = fig
        return sorted(by_sig.values(), key=lambda f: int(f.get("page", 0)))
    return [f for f in figures if f.get("caption") and f.get("caption") != "Figure"] or figures


def finalize_stack_context(
    ctx: PipelineContext,
    primary: AdapterResult,
    supplements: list[AdapterResult],
    *,
    classify: str | None = None,
    ext: str = ".pdf",
) -> None:
    """Build canonical text from primary framework; supplements only for tables/figures."""
    pdf_path = ctx.input.source_path

    canonical_md, text_source = _pick_canonical_markdown(primary, supplements)
    if (
        primary.framework == "native_pdf"
        and primary.markdown
        and primary.markdown.count("\n### ") >= 2
        and _markdown_quality_score(primary.markdown) >= _markdown_quality_score(canonical_md) - 200
    ):
        canonical_md = primary.markdown.strip()
        text_source = primary.framework
    ctx.artifacts["canonical_markdown"] = canonical_md
    ctx.artifacts["primary_text_source"] = text_source
    ctx.artifacts["markdown_has_table"] = _markdown_has_table(canonical_md)

    # Tables: best structured tables across primary + supplements
    picked = _pick_best_tables(primary, *supplements)
    if not picked and canonical_md and _markdown_has_table(canonical_md):
        picked = _tables_from_markdown_pipes(canonical_md, framework=text_source)
    ctx.tables = picked

    ctx.artifacts["layout_type"] = "prose_with_tables" if picked else "prose"

    # Figures: extract from PDF images first, then enrich (skip full-page scan when OCR ran)
    raw_figures: list[dict[str, Any]] = []
    ocr_ran = classify == "ocr" or primary.classify == "ocr"
    has_ocr_content = bool(
        (canonical_md and len(canonical_md.strip()) > 40)
        or picked
        or primary.blocks
        or primary.tables
    )
    if Path(pdf_path).suffix.lower() == ".pdf" and not (ocr_ran and has_ocr_content):
        raw_figures = _extract_pdf_figures(pdf_path)
    elif Path(pdf_path).suffix.lower() == ".pdf" and ocr_ran and has_ocr_content:
        raw_figures = _extract_pdf_figures(pdf_path, max_area_ratio=0.65)
    if not raw_figures:
        for src in (primary, *supplements):
            if src.success and src.figures:
                raw_figures.extend(src.figures)
    if raw_figures:
        ctx.artifacts["figures"] = _finalize_figure_list(_enrich_figures(raw_figures, pdf_path))

    canonical_md = _resolve_markdown_image_placeholders(
        canonical_md, ctx.artifacts.get("figures", [])
    )
    ctx.artifacts["canonical_markdown"] = canonical_md

    # Text blocks — preserve native presentation typing when available
    if primary.framework == "native_pdf" and _has_presentation_blocks(primary.blocks):
        ctx.blocks = _blocks_from_adapter(primary.blocks, framework="native_pdf")
    elif canonical_md and len(canonical_md.strip()) > 20:
        ctx.blocks = _markdown_to_blocks(canonical_md, framework=text_source)
    elif primary.blocks:
        ctx.blocks = _blocks_from_adapter(primary.blocks, framework=text_source)

    # Page count
    src = Path(pdf_path)
    if src.suffix.lower() == ".pdf":
        try:
            import pdfplumber

            with pdfplumber.open(pdf_path) as pdf:
                ctx.input.page_count = len(pdf.pages)
        except Exception:
            pass
    elif primary.blocks:
        pages = {int(b.get("page", 0)) for b in primary.blocks}
        ctx.input.page_count = max(pages) + 1 if pages else 1

    text_source = ctx.artifacts.get("primary_text_source") or primary.framework
    build_stack_probe(ctx, classify=classify, ext=ext, primary_framework=text_source)

    # Semantic validation (phones, IPs, emails, table cells)
    try:
        from docintel_fusion.backends.blueprint import record_stage
        from docintel_fusion.models.validation.semantic import SemanticValidator

        record_stage(ctx.artifacts, "Validation", "DocIntel", "Semantic entity validation", status="running")
        SemanticValidator().process(ctx)
        passed = sum(1 for v in ctx.validations if v.passed)
        record_stage(
            ctx.artifacts, "Validation", "DocIntel", "Semantic entity validation",
            status="ok", detail=f"{passed}/{len(ctx.validations)} passed",
        )
    except Exception as exc:
        ctx.artifacts.setdefault("warnings", []).append(f"Validation skipped: {exc}")
