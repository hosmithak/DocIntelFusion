"""Layout detection — prose paragraphs OR tabular column-split."""

from __future__ import annotations

from pathlib import Path

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import BBox, Confidence, LayoutRegion, ModelProvenance, PageAsset
from docintel_fusion.interfaces.base import StageResult
from docintel_fusion.models.layout.column_split import extract_column_lines
from docintel_fusion.models.layout.figure_detect import detect_embedded_figures
from docintel_fusion.models.layout.layout_analyzer import analyze_pdf
from docintel_fusion.models.layout.prose_extract import extract_prose_regions


class PdfPlumberLayoutDetector:
    """Layout detector — prose paragraphs for narrative PDFs, column-split ONLY for tabular forms."""

    stage_id = "layout_detection"
    model_id = "adaptive-layout-v1"

    def detect_from_pdf(self, pdf_path: str, page_index: int, *, use_column_split: bool) -> list[LayoutRegion]:
        if not use_column_split:
            return extract_prose_regions(pdf_path, page_index)

        col_lines, col_bounds = extract_column_lines(pdf_path, page_index)
        regions: list[LayoutRegion] = []
        page_width = col_bounds.bounds[-1] if col_bounds.bounds else 792

        for order, cline in enumerate(col_lines):
            col = cline.column
            bounds = col_bounds.bounds
            x0 = bounds[col] if col < len(bounds) else 0
            x1 = bounds[col + 1] if col + 1 < len(bounds) else page_width
            label = "title" if cline.is_section else ("header" if cline.is_header else "text")
            regions.append(
                LayoutRegion(
                    label=label,
                    bbox=BBox(x0=x0, y0=cline.y0, x1=x1, y1=cline.y0 + 12, page=page_index),
                    confidence=Confidence(value=0.92, label=label),
                    reading_order=order,
                    text=cline.text,
                    column_index=col,
                    provenance=ModelProvenance(model_id=self.model_id, stage=self.stage_id),
                )
            )
        return regions

    def detect(self, page: PageAsset) -> list[LayoutRegion]:
        if page.image_path:
            return [
                LayoutRegion(
                    label="text",
                    bbox=BBox(x0=0, y0=0, x1=page.width or 1000, y1=page.height or 1400, page=page.page_index),
                    confidence=Confidence(value=0.7, label="full_page_image"),
                    provenance=ModelProvenance(model_id=self.model_id, stage=self.stage_id),
                )
            ]
        return []

    def process(self, context: PipelineContext) -> StageResult:
        pdf_path = context.input.source_path
        all_regions: list[LayoutRegion] = []
        max_columns = 1

        if Path(pdf_path).suffix.lower() == ".pdf":
            doc_analysis = analyze_pdf(pdf_path)
            layout_type = doc_analysis["layout_type"]
            context.artifacts["layout_type"] = layout_type
            context.artifacts["layout_analysis"] = doc_analysis
            use_split = doc_analysis["use_column_split"] and layout_type == "tabular"
            max_columns = doc_analysis["column_count"] if use_split else 1

            # Never carry column_lines for prose documents
            context.artifacts.pop("column_lines", None)
            context.artifacts.pop("column_bounds", None)

            for page in context.pages:
                if use_split:
                    col_lines, col_bounds = extract_column_lines(pdf_path, page.page_index)
                    context.artifacts["column_bounds"] = col_bounds.bounds
                    existing = context.artifacts.get("column_lines", [])
                    existing.extend([
                        {
                            "page": cl.page,
                            "column": cl.column,
                            "y0": cl.y0,
                            "text": cl.text,
                            "entity": cl.entity,
                            "value": cl.value,
                            "is_section": cl.is_section,
                        }
                        for cl in col_lines
                    ])
                    context.artifacts["column_lines"] = existing

                all_regions.extend(
                    self.detect_from_pdf(pdf_path, page.page_index, use_column_split=use_split)
                )
                all_regions.extend(detect_embedded_figures(pdf_path, page.page_index))
        else:
            for page in context.pages:
                all_regions.extend(self.detect(page))
            context.artifacts["layout_type"] = "prose"

        context.layout_regions = all_regions
        context.artifacts["column_count"] = max_columns if context.artifacts.get("layout_type") == "tabular" else 1
        return StageResult(
            success=True,
            message=f"Detected {len(all_regions)} regions ({context.artifacts.get('layout_type', 'prose')})",
        )

    def supported_formats(self) -> list[str]:
        return ["*"]
