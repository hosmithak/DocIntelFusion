"""Export to Markdown, JSON, HTML, CSV, and document graph."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import DocumentGraph, OutputFormat
from docintel_fusion.interfaces.base import StageResult


class MultiFormatExporter:
    stage_id = "output_export"
    model_id = "multi-format-exporter-v1"

    def export(
        self,
        context: PipelineContext,
        output_dir: Path,
        formats: list[OutputFormat] | None = None,
    ) -> StageResult:
        output_dir.mkdir(parents=True, exist_ok=True)
        formats = formats or [OutputFormat.MARKDOWN, OutputFormat.JSON, OutputFormat.HTML]
        stem = Path(context.input.source_path).stem
        written: list[str] = []

        if OutputFormat.JSON in formats:
            path = output_dir / f"{stem}.json"
            path.write_text(self._to_json(context), encoding="utf-8")
            written.append(str(path))

        if OutputFormat.MARKDOWN in formats:
            path = output_dir / f"{stem}.md"
            path.write_text(self._to_markdown(context), encoding="utf-8")
            written.append(str(path))

        if OutputFormat.HTML in formats:
            path = output_dir / f"{stem}.html"
            path.write_text(self._to_html(context), encoding="utf-8")
            written.append(str(path))

        if OutputFormat.CSV in formats and context.tables:
            path = output_dir / f"{stem}_tables.csv"
            self._to_csv(context, path)
            written.append(str(path))

        if OutputFormat.DOCUMENT_GRAPH in formats:
            context.document_graph = self._to_graph(context)
            path = output_dir / f"{stem}_graph.json"
            path.write_text(json.dumps(context.document_graph.model_dump(), indent=2), encoding="utf-8")
            written.append(str(path))

        context.artifacts["export_paths"] = written
        return StageResult(success=True, message=f"Exported {len(written)} file(s)", metadata={"paths": written})

    def _to_json(self, context: PipelineContext) -> str:
        from docintel_fusion.export.content import content_list, heading_hierarchy

        payload = {
            "source": context.input.source_path,
            "classification": context.classification.model_dump() if context.classification else None,
            "route": context.route.model_dump() if context.route else None,
            "pages": [p.model_dump() for p in context.pages],
            "blocks": [b.model_dump() for b in context.blocks],
            "tables": [t.model_dump() for t in context.tables],
            "validations": [v.model_dump() for v in context.validations],
            "content_list": content_list(context),
            "heading_hierarchy": heading_hierarchy(context),
            "document_graph": (
                context.document_graph.model_dump()
                if context.document_graph
                else self._to_graph(context).model_dump()
            ),
            "metrics": context.metrics,
        }
        return json.dumps(payload, indent=2, ensure_ascii=False)

    def _to_markdown(self, context: PipelineContext) -> str:
        if context.artifacts.get("stack_mode") and context.artifacts.get("canonical_markdown"):
            lines = [f"# {Path(context.input.source_path).name}", ""]
            lines.append(context.artifacts["canonical_markdown"].strip())
            lines.append("")
            for idx, table in enumerate(context.tables):
                title = f"Table {idx + 1} (page {table.page + 1})"
                lines.append(f"## {title}")
                lines.append("")
                lines.append(self._table_markdown(table))
                lines.append("")
            return "\n".join(lines).strip() + "\n"

        lines: list[str] = [f"# {Path(context.input.source_path).name}", ""]
        if context.classification:
            lines.append(f"> Mode: `{context.classification.processing_mode.value}`")
            layout_type = context.artifacts.get("layout_type", "prose")
            lines.append(f"> Layout: **{layout_type}**")
            if layout_type == "tabular":
                col_count = context.artifacts.get("column_count", 1)
                lines.append(f"> Columns: **{col_count}** (column-split extraction)")
            lines.append("")

        # Tabular docs: tables only; prose/mixed: paragraphs + embedded tables
        if context.tables and context.artifacts.get("layout_type") == "tabular":
            for idx, table in enumerate(context.tables):
                title = f"Table {idx + 1} (page {table.page + 1})"
                lines.append(f"## {title}")
                lines.append("")
                lines.append(self._table_markdown(table))
                lines.append("")
        else:
            for block in sorted(
                context.blocks,
                key=lambda b: (b.bbox.page if b.bbox else 0, b.bbox.y0 if b.bbox else 0),
            ):
                if block.text.strip():
                    if block.block_type in {"title", "header"}:
                        lines.append(f"## {block.text.strip()}")
                    else:
                        lines.append(block.text.strip())
                    lines.append("")
            for idx, table in enumerate(context.tables):
                title = f"Table {idx + 1} (page {table.page + 1})"
                lines.append(f"## {title}")
                lines.append("")
                lines.append(self._table_markdown(table))
                lines.append("")
        return "\n".join(lines).strip() + "\n"

    def _table_markdown(self, table) -> str:
        grid: dict[tuple[int, int], str] = {}
        for cell in table.cells:
            grid[(cell.row, cell.col)] = cell.text
        if not grid:
            return ""
        max_row = max(r for r, _ in grid)
        max_col = max(c for _, c in grid)
        lines = []
        for r in range(max_row + 1):
            row = [grid.get((r, c), "") for c in range(max_col + 1)]
            lines.append("| " + " | ".join(row) + " |")
            if r == 0:
                lines.append("| " + " | ".join("---" for _ in row) + " |")
        return "\n".join(lines)

    def _to_html(self, context: PipelineContext) -> str:
        body = [f"<h1>{Path(context.input.source_path).name}</h1>"]
        if context.tables and context.artifacts.get("layout_type") == "tabular":
            for idx, table in enumerate(context.tables):
                title = f"Table {idx + 1} (page {table.page + 1})"
                body.append(f"<h2>{_escape(title)}</h2>")
                body.append(self._table_html(table))
        else:
            for block in context.blocks:
                if block.text.strip():
                    tag = "h2" if block.block_type in {"title", "header"} else "p"
                    conf = f' data-confidence="{block.confidence.value:.2f}"' if block.confidence else ""
                    body.append(f"<{tag}{conf}>{_escape(block.text)}</{tag}>")
            for idx, table in enumerate(context.tables):
                title = f"Table {idx + 1} (page {table.page + 1})"
                body.append(f"<h2>{_escape(title)}</h2>")
                body.append(self._table_html(table))
        return (
            "<!DOCTYPE html><html><head><meta charset='utf-8'/>"
            "<title>DocIntel Fusion Export</title>"
            "<style>table{border-collapse:collapse;width:100%;margin:12px 0}"
            "th,td{border:1px solid #ccc;padding:8px;text-align:left}"
            "th{background:#f0f4f8}</style></head><body>"
            + "".join(body)
            + "</body></html>"
        )

    def _table_html(self, table) -> str:
        parts = ["<table>"]
        grid: dict[tuple[int, int], str] = {}
        for cell in table.cells:
            grid[(cell.row, cell.col)] = cell.text
        if grid:
            max_row = max(r for r, _ in grid)
            max_col = max(c for _, c in grid)
            for r in range(max_row + 1):
                parts.append("<tr>")
                for c in range(max_col + 1):
                    tag = "th" if r == 0 else "td"
                    parts.append(f"<{tag}>{_escape(grid.get((r, c), ''))}</{tag}>")
                parts.append("</tr>")
        parts.append("</table>")
        return "".join(parts)

    def _to_csv(self, context: PipelineContext, path: Path) -> None:
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            for table in context.tables:
                grid: dict[tuple[int, int], str] = {}
                for cell in table.cells:
                    grid[(cell.row, cell.col)] = cell.text
                if not grid:
                    continue
                max_row = max(r for r, _ in grid)
                max_col = max(c for _, c in grid)
                for r in range(max_row + 1):
                    writer.writerow([grid.get((r, c), "") for c in range(max_col + 1)])
                writer.writerow([])

    def _to_graph(self, context: PipelineContext) -> DocumentGraph:
        nodes = []
        edges = []
        for idx, block in enumerate(context.blocks):
            nodes.append({"id": f"block_{idx}", "type": block.block_type, "text": block.text[:200]})
        for idx, table in enumerate(context.tables):
            nodes.append({"id": f"table_{idx}", "type": "table", "rows": table.rows, "cols": table.cols})
        return DocumentGraph(nodes=nodes, edges=edges, metadata={"source": context.input.source_path})

    def process(self, context: PipelineContext) -> StageResult:
        out = context.artifacts.get("output_dir", "output")
        formats = context.artifacts.get("export_formats")
        return self.export(context, Path(out), formats)

    def supported_formats(self) -> list[str]:
        return ["*"]


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
