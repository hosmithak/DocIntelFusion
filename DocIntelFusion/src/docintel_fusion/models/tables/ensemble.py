"""Table detection and structure recovery with column-split ensemble."""

from __future__ import annotations

import re
from pathlib import Path

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.models.layout.column_split import repair_garbled
from docintel_fusion.models.tables.aligned_grid import extract_aligned_tables
from docintel_fusion.core.types import BBox, Confidence, LayoutRegion, ModelProvenance, TableCell, TableStructure
from docintel_fusion.interfaces.base import StageResult


class ColumnSplitTableEngine:
    """
    Build tables from column-split lines (Surya column-split + entity-value pairing).

    Produces one structured table per column with Entity | Contact columns.
    """

    model_id = "column-split-table-v1"

    def extract_from_context(self, context: PipelineContext) -> list[TableStructure]:
        if context.artifacts.get("layout_type") != "tabular":
            return []

        raw_lines = context.artifacts.get("column_lines", [])
        if not raw_lines:
            return []

        # Group by page + column (not column alone)
        groups: dict[tuple[int, int], list[dict]] = {}
        for line in raw_lines:
            key = (line["page"], line["column"])
            groups.setdefault(key, []).append(line)

        tables: list[TableStructure] = []
        for (page_idx, col_idx), col_lines in sorted(groups.items()):
            col_lines = sorted(col_lines, key=lambda l: l["y0"])
            cells: list[TableCell] = []
            row = 0
            title = f"Page {page_idx + 1} · Column {col_idx + 1}"
            cells.append(TableCell(row=0, col=0, text="Entity", confidence=Confidence(value=0.95)))
            cells.append(TableCell(row=0, col=1, text="Value", confidence=Confidence(value=0.95)))
            row = 1
            base_entity = ""
            for line in col_lines:
                text = repair_garbled(line["text"].strip())
                if not text or text in {"Confidential", "#", "Confidential #"}:
                    continue
                if line.get("is_section") or text.lower() in {
                    "emergency hotlines", "emergency rescue", "emergency rescue number",
                    "ncr lgu hotlines", "gmma hotlines", "national agencies", "private sector",
                    "central security office", "confidential #",
                }:
                    current_section = line.get("entity") or text
                    if current_section.lower() not in {"confidential #", "confidential", "#"}:
                        cells.append(TableCell(row=row, col=0, text=current_section, confidence=Confidence(value=0.9, label="section")))
                        cells.append(TableCell(row=row, col=1, text="", confidence=Confidence(value=0.9)))
                        row += 1
                    continue
                entity = repair_garbled(line.get("entity", "").strip())
                value = repair_garbled(line.get("value", "").strip())

                # Orphan phone — attach to previous entity (e.g. Coast Guard Globe/Smart)
                if not entity and value and base_entity:
                    if "[globe]" in value.lower():
                        entity = f"{base_entity} Globe"
                    elif "[smart]" in value.lower():
                        entity = f"{base_entity} Smart"
                    elif value.startswith("(02)") or value.startswith("(0"):
                        entity = f"{base_entity} (secondary)"
                    else:
                        entity = base_entity
                    value = value.replace("[Globe]", "").replace("[Smart]", "").strip()

                # NDRRMC row cleanup
                if "NDRRMC" in value or "ndrrmc" in value.lower():
                    entity = "NDRRMC"
                    value = repair_garbled(value).replace("(NDRRMC)", "").strip()

                if entity and value:
                    cells.append(TableCell(row=row, col=0, text=entity, confidence=Confidence(value=0.93)))
                    cells.append(TableCell(row=row, col=1, text=value, confidence=Confidence(value=0.93)))
                    row += 1
                    if "Globe" not in entity and "Smart" not in entity and "(secondary)" not in entity:
                        base_entity = entity.split("(")[0].strip() if "(" in entity else entity
                    prev_entity = entity
                elif entity:
                    cells.append(TableCell(row=row, col=0, text=entity, confidence=Confidence(value=0.8)))
                    cells.append(TableCell(row=row, col=1, text=value, confidence=Confidence(value=0.8)))
                    row += 1
                    prev_entity = entity.split("(")[0].strip() if "(" in entity else entity
                elif value:
                    cells.append(TableCell(row=row, col=0, text="", confidence=Confidence(value=0.75)))
                    cells.append(TableCell(row=row, col=1, text=value, confidence=Confidence(value=0.75)))
                    row += 1

            if row <= 1:
                continue
            bounds = context.artifacts.get("column_bounds", [0, 285, 505, 792])
            x0 = bounds[col_idx] if col_idx < len(bounds) else 0
            x1 = bounds[col_idx + 1] if col_idx + 1 < len(bounds) else 792
            tables.append(
                TableStructure(
                    page=page_idx,
                    bbox=BBox(x0=x0, y0=0, x1=x1, y1=600, page=page_idx),
                    rows=row,
                    cols=2,
                    cells=cells,
                    confidence=Confidence(value=0.93, label="column_split"),
                    provenance=[ModelProvenance(model_id=self.model_id, stage="table_structure")],
                )
            )
        return tables


class PdfPlumberTableEngine:
    """Primary table extractor using pdfplumber grid detection."""

    model_id = "pdfplumber-table-v1"

    def extract(self, pdf_path: str, page_index: int, bbox: BBox | None = None) -> list[TableStructure]:
        import pdfplumber

        tables: list[TableStructure] = []
        strategies: list[dict | None] = [
            None,
            {"vertical_strategy": "lines", "horizontal_strategy": "lines", "intersection_tolerance": 5},
            {"vertical_strategy": "text", "horizontal_strategy": "text", "intersection_tolerance": 5},
        ]
        seen: set[tuple] = set()

        with pdfplumber.open(pdf_path) as pdf:
            if page_index >= len(pdf.pages):
                return tables
            page = pdf.pages[page_index]

            for settings in strategies:
                found = (
                    page.extract_tables(table_settings=settings)
                    if settings
                    else page.extract_tables()
                ) or []
                bboxes = page.find_tables(table_settings=settings) if settings else page.find_tables()
                bboxes = bboxes or []

                for idx, raw in enumerate(found):
                    if not raw or not any(any(cell and str(cell).strip() for cell in row) for row in raw):
                        continue
                    sig = tuple(tuple((cell or "").strip() for cell in row) for row in raw[:4])
                    if sig in seen:
                        continue
                    seen.add(sig)

                    bb = bboxes[idx].bbox if idx < len(bboxes) else (0, 0, page.width, page.height)
                    rows = len(raw)
                    cols = max(len(r) for r in raw) if raw else 0
                    cells: list[TableCell] = []
                    for r, row in enumerate(raw):
                        for c, value in enumerate(row):
                            cells.append(
                                TableCell(
                                    row=r,
                                    col=c,
                                    text=(value or "").strip(),
                                    confidence=Confidence(value=0.9, label="pdfplumber"),
                                )
                            )
                    tables.append(
                        TableStructure(
                            page=page_index,
                            bbox=BBox(x0=bb[0], y0=bb[1], x1=bb[2], y1=bb[3], page=page_index),
                            rows=rows,
                            cols=cols,
                            cells=cells,
                            confidence=Confidence(value=0.9),
                            provenance=[ModelProvenance(model_id=self.model_id, stage="table_structure")],
                        )
                    )
        return tables


class TextGridTableEngine:
    """Fallback: detect delimiter-separated grids (tab or comma) as tables."""

    model_id = "text-grid-table-v1"

    def _detect_delimiter(self, lines: list[str]) -> str | None:
        for delim in ("\t", ",", ";", "|"):
            hits = sum(1 for line in lines if delim in line)
            if hits >= 2 and hits >= len(lines) * 0.5:
                return delim
        return None

    def extract_from_text(self, text: str, page_index: int) -> list[TableStructure]:
        lines = [line for line in text.splitlines() if line.strip()]
        if len(lines) < 2:
            return []

        delim = self._detect_delimiter(lines)
        if not delim:
            return []

        rows: list[list[str]] = []
        if delim == ",":
            import csv
            import io

            reader = csv.reader(io.StringIO("\n".join(lines)))
            rows = [list(row) for row in reader if any(cell.strip() for cell in row)]
        else:
            rows = [[cell.strip() for cell in line.split(delim)] for line in lines]

        if len(rows) < 2:
            return []

        cols = max(len(r) for r in rows)
        if cols < 2:
            return []

        cells = [
            TableCell(row=r, col=c, text=row[c] if c < len(row) else "", confidence=Confidence(value=0.75))
            for r, row in enumerate(rows)
            for c in range(cols)
        ]
        return [
            TableStructure(
                page=page_index,
                bbox=BBox(x0=0, y0=0, x1=600, y1=400, page=page_index),
                rows=len(rows),
                cols=cols,
                cells=cells,
                is_borderless=True,
                confidence=Confidence(value=0.75),
                provenance=[ModelProvenance(model_id=self.model_id, stage="table_structure")],
            )
        ]


class EnsembleTablePipeline:
    """
    Table pipeline with detection + structure + ensemble merge.

    Combines pdfplumber (primary) and text-grid (fallback) approaches.
    """

    stage_id = "table_structure"
    model_id = "ensemble-table-v1"

    def __init__(self) -> None:
        self.column_engine = ColumnSplitTableEngine()
        self.pdf_engine = PdfPlumberTableEngine()
        self.grid_engine = TextGridTableEngine()

    def merge_ensemble(self, candidates: list[TableStructure]) -> TableStructure:
        if not candidates:
            return TableStructure(page=0, bbox=BBox(x0=0, y0=0, x1=1, y1=1), rows=0, cols=0)
        if len(candidates) == 1:
            return candidates[0]
        best = max(candidates, key=lambda t: t.confidence.value * max(t.rows * t.cols, 1))
        best.provenance.extend(c.provenance[0] for c in candidates if c.provenance)
        best.confidence = Confidence(value=min(0.99, best.confidence.value + 0.05), label="ensemble")
        return best

    def _table_quality_score(self, table: TableStructure) -> float:
        """Score table candidates — prefer dense bordered mapping grids."""
        if table.rows < 2 or table.cols < 2 or not table.cells:
            return 0.0

        grid: dict[tuple[int, int], str] = {}
        for cell in table.cells:
            grid[(cell.row, cell.col)] = cell.text.strip()

        texts = [t for t in grid.values() if t]
        if len(texts) < 4:
            return 0.0

        score = table.confidence.value
        occupancy = sum(1 for r in range(table.rows) for c in range(table.cols) if grid.get((r, c), "")) / max(
            table.rows * table.cols, 1
        )
        score += occupancy * 0.25

        header = [grid.get((0, c), "") for c in range(table.cols)]
        header_text = " ".join(header).lower()
        if len(header) >= 2 and len(set(h.lower() for h in header if h)) == len([h for h in header if h]):
            score += 0.08

        data_rows = range(1, table.rows)
        filled_per_row = [
            sum(1 for c in range(table.cols) if grid.get((r, c), "")) for r in data_rows
        ]
        if filled_per_row:
            multi = sum(1 for n in filled_per_row if n >= 2) / len(filled_per_row)
            score += multi * 0.2

        if table.cols == 2 and table.rows >= 4:
            score += 0.12
        if occupancy < 0.45:
            score -= 0.35
        if table.cols >= 4 and occupancy < 0.62:
            score -= 0.25

        # Penalize diagram label grids and sentence-split headers
        from docintel_fusion.models.tables.aligned_grid import (
            _grid_occupancy,
            _leading_column_sparse,
            _sentence_fragment_headers,
        )

        rows = [[grid.get((r, c), "") for c in range(table.cols)] for r in range(table.rows)]
        if _sentence_fragment_headers(header):
            score -= 0.45
        if _leading_column_sparse(rows):
            score -= 0.35
        if _grid_occupancy(rows) < 0.5:
            score -= 0.2

        # Reward semantic header pairs (event/action mapping tables)
        if any(k in header_text for k in ("event", "action", "mapping")):
            score += 0.1

        return max(0.0, min(1.0, score))

    def _is_real_table(self, table: TableStructure) -> bool:
        """Reject prose mistaken as table — strict grid validation."""
        if table.rows < 2 or table.cols < 2 or not table.cells:
            return False

        grid: dict[tuple[int, int], str] = {}
        for cell in table.cells:
            grid[(cell.row, cell.col)] = cell.text.strip()

        texts = [t for t in grid.values() if t]
        if len(texts) < 4:
            return False

        header = [grid.get((0, c), "") for c in range(table.cols)]
        from docintel_fusion.models.tables.aligned_grid import _sentence_fragment_headers

        if _sentence_fragment_headers(header):
            return False

        substantive_headers = [h for h in header if h]
        if len(substantive_headers) < 2:
            return False
        if any("•" in h or h.strip() in {"-", "*", "·"} for h in header):
            return False
        meaningful_headers = [
            h
            for h in header
            if h and len(h) > 2 and not re.fullmatch(r"[\d.\-•]+", h)
        ]
        if len(meaningful_headers) < 2:
            return False
        if table.cols >= 5 and len(substantive_headers) < table.cols * 0.4:
            return False

        avg_len = sum(len(t) for t in texts) / len(texts)
        if avg_len > 60:
            return False
        if sum(1 for t in texts if len(t) > 100) / len(texts) > 0.15:
            return False

        # Lowercase continuation shards indicate prose lines split into columns
        data_texts = [
            grid.get((r, c), "")
            for r in range(1, table.rows)
            for c in range(table.cols)
            if grid.get((r, c), "")
        ]
        prose_shards = sum(1 for t in data_texts if len(t) < 12 and t[0].islower())
        if data_texts and prose_shards / len(data_texts) > 0.25:
            return False

        filled_per_row = [
            sum(1 for c in range(table.cols) if grid.get((r, c), "")) for r in range(table.rows)
        ]
        multi = sum(1 for n in filled_per_row if n >= 2)
        if filled_per_row and multi / len(filled_per_row) < 0.45:
            return False
        if table.rows > 15 and table.cols >= 5 and filled_per_row and multi / len(filled_per_row) < 0.55:
            return False
        return True

    def _table_signature(self, table: TableStructure) -> tuple:
        hdr = "|".join(
            c.text.strip().lower()
            for c in sorted(table.cells, key=lambda x: (x.row, x.col))
            if c.row == 0
        )[:80]
        return (table.page, table.rows, table.cols, hdr)

    def process(self, context: PipelineContext) -> StageResult:
        path = Path(context.input.source_path)
        layout_type = context.artifacts.get("layout_type", "prose")
        all_tables: list[TableStructure] = []

        if path.suffix.lower() == ".pdf":
            # Full-page tabular forms (hotline PDFs): column-split
            if layout_type == "tabular":
                col_count = int(context.artifacts.get("column_count", 1))
                if col_count >= 2 and context.artifacts.get("column_lines"):
                    all_tables = self.column_engine.extract_from_context(context)

            # Prose documents: bordered tables (pdfplumber) + compact aligned CSV grids
            if layout_type != "tabular":
                for page in context.pages:
                    page_idx = page.page_index
                    candidates: list[TableStructure] = []
                    candidates.extend(self.pdf_engine.extract(str(path), page_idx))
                    candidates.extend(extract_aligned_tables(str(path), page_idx))
                    valid = [t for t in candidates if self._is_real_table(t)]
                    if not valid:
                        continue
                    best = max(valid, key=self._table_quality_score)
                    if self._table_quality_score(best) >= 0.52:
                        all_tables.append(best)
            elif not all_tables:
                for page in context.pages:
                    candidates = self.pdf_engine.extract(str(path), page.page_index)
                    candidates = [t for t in candidates if self._is_real_table(t)]
                    for cand in candidates:
                        if not any(self._table_signature(cand) == self._table_signature(t) for t in all_tables):
                            all_tables.append(cand)
        elif path.suffix.lower() in {".xlsx", ".csv"} and context.pages:
            candidates = self.grid_engine.extract_from_text(context.pages[0].native_text or "", 0)
            all_tables.extend(candidates)

        # Deduplicate
        seen: set[tuple] = set()
        unique: list[TableStructure] = []
        for table in all_tables:
            key = self._table_signature(table)
            if key not in seen:
                seen.add(key)
                unique.append(table)

        context.tables = unique
        msg = f"Recovered {len(unique)} table(s)"
        if layout_type == "prose" and unique:
            msg += " (embedded in prose document)"
        return StageResult(success=True, message=msg)

    def supported_formats(self) -> list[str]:
        return ["*"]


class TableDetectionStage:
    """Thin wrapper stage for table_detection step."""

    stage_id = "table_detection"
    model_id = "ensemble-table-detect-v1"

    def process(self, context: PipelineContext) -> StageResult:
        tables = [r for r in context.layout_regions if r.label == "table"]
        context.artifacts["table_regions"] = len(tables)
        return StageResult(success=True, message=f"Detected {len(tables)} table region(s)")

    def supported_formats(self) -> list[str]:
        return ["*"]
