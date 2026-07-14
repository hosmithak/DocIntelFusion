"""Figure and architecture diagram extraction."""

from __future__ import annotations

import base64
import io
import re
from pathlib import Path
from typing import Any

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import BBox, Confidence, ExtractionBlock, LayoutRegion, ModelProvenance
from docintel_fusion.interfaces.base import StageResult
from docintel_fusion.models.figure.flow_parser import parse_architecture_flow

_CAPTION_HINT = re.compile(
    r"\b(architecture|diagram|figure|flow|chart|illustration|sample)\b",
    re.I,
)


def _crop_figure_image(pdf_path: str, bbox: BBox) -> tuple[str, str]:
    """Return (base64_png, temp_path) for a figure bounding box."""
    import pdfplumber

    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[bbox.page]
        x0 = max(0.0, bbox.x0)
        y0 = max(0.0, bbox.y0)
        x1 = min(float(page.width), bbox.x1)
        y1 = min(float(page.height), bbox.y1)
        if x1 <= x0 or y1 <= y0:
            raise ValueError(f"Invalid figure bbox after clamp: {(x0, y0, x1, y1)}")
        crop = page.crop((x0, y0, x1, y1))
        pil = crop.to_image(resolution=180).original
        buf = io.BytesIO()
        pil.save(buf, format="PNG")
        data = base64.b64encode(buf.getvalue()).decode("ascii")
        tmp = Path("/tmp") / f"docintel_fig_{bbox.page}_{int(bbox.x0)}.png"
        pil.save(tmp)
        return data, str(tmp)


def _ocr_figure(image_path: str) -> list[tuple[list, str, float]]:
    try:
        from rapidocr_onnxruntime import RapidOCR

        ocr = RapidOCR()
        result, _ = ocr(image_path)
        if not result:
            return []
        return [(item[0], item[1], float(item[2])) for item in result]
    except Exception:
        return []


def _figure_record(
    region: LayoutRegion,
    pdf_path: str,
) -> dict[str, Any]:
    caption = region.text.strip() or "Figure"
    figure_type = (
        "architecture_diagram"
        if _CAPTION_HINT.search(caption) or region.confidence.label == "architecture_diagram"
        else "figure"
    )
    image_b64, image_path = _crop_figure_image(pdf_path, region.bbox)

    record: dict[str, Any] = {
        "page": region.bbox.page,
        "caption": caption,
        "figure_type": figure_type,
        "bbox": region.bbox.model_dump(),
        "image_base64": image_b64,
        "image_mime": "image/png",
    }

    if figure_type == "architecture_diagram":
        ocr_lines = _ocr_figure(image_path)
        flow = parse_architecture_flow(ocr_lines)
        if flow:
            record["flow"] = flow
            record["ocr_text"] = [line[1] for line in ocr_lines]

    return record


class BasicFigureExtractor:
    stage_id = "figure_extraction"
    model_id = "basic-figure-v1"

    def extract(self, region: LayoutRegion) -> ExtractionBlock:
        return ExtractionBlock(
            region_id=region.id,
            text=region.text,
            bbox=region.bbox,
            block_type="figure",
            confidence=region.confidence,
            provenance=ModelProvenance(model_id=self.model_id, stage=self.stage_id),
        )

    def process(self, context: PipelineContext) -> StageResult:
        pdf_path = context.input.source_path
        figures_meta: list[dict[str, Any]] = []
        figure_regions = [r for r in context.layout_regions if r.label == "figure"]

        for region in figure_regions:
            if Path(pdf_path).suffix.lower() == ".pdf":
                try:
                    figures_meta.append(_figure_record(region, pdf_path))
                except Exception as exc:
                    context.artifacts.setdefault("warnings", []).append(
                        f"Figure crop failed on page {region.bbox.page + 1}: {exc}"
                    )
            context.blocks.append(self.extract(region))

        context.artifacts["figures"] = figures_meta
        return StageResult(
            success=True,
            message=f"Extracted {len(figure_regions)} figure(s)",
        )

    def supported_formats(self) -> list[str]:
        return ["*"]
