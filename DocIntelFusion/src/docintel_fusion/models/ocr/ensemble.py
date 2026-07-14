"""OCR engines — native text primary, RapidOCR optional fallback."""

from __future__ import annotations

import re

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import BBox, Confidence, ExtractionBlock, LayoutRegion, ModelProvenance, PageAsset
from docintel_fusion.interfaces.base import StageResult

_PHONE = re.compile(r"(?:\+?\d[\d\s\-\(\)\./]{4,}\d)|(?:\b\d{3,5}\b)")


def _block_sort_key(block: ExtractionBlock) -> tuple[int, float, float]:
    page = block.bbox.page if block.bbox else 0
    y0 = block.bbox.y0 if block.bbox else 0.0
    x0 = block.bbox.x0 if block.bbox else 0.0
    return (page, y0, x0)


class NativeTextOCREngine:
    """Extract text from PDF native layer or pre-loaded page text."""

    stage_id = "ocr"
    model_id = "native-text-ocr-v1"

    def confidence_threshold(self) -> float:
        return 0.75

    def recognize_region(self, page: PageAsset, region: LayoutRegion) -> ExtractionBlock:
        text = (region.text or "").strip()
        if not text:
            text = self._crop_text(page, region)
        conf = 0.95 if text.strip() else 0.1
        return ExtractionBlock(
            region_id=region.id,
            text=text,
            bbox=region.bbox,
            block_type=region.label,
            confidence=Confidence(value=conf, label="native_text"),
            provenance=ModelProvenance(model_id=self.model_id, stage=self.stage_id),
        )

    def recognize_page(self, page: PageAsset) -> list[ExtractionBlock]:
        if not page.native_text:
            return []
        return [
            ExtractionBlock(
                text=page.native_text,
                bbox=BBox(x0=0, y0=0, x1=page.width or 612, y1=page.height or 792, page=page.page_index),
                block_type="text",
                confidence=Confidence(value=0.93, label="native_page"),
                provenance=ModelProvenance(model_id=self.model_id, stage=self.stage_id),
            )
        ]

    def blocks_from_regions(
        self, page: PageAsset, regions: list[LayoutRegion]
    ) -> list[ExtractionBlock]:
        blocks: list[ExtractionBlock] = []
        for region in sorted(regions, key=lambda r: r.reading_order or 0):
            if region.label in {"table", "figure", "image"}:
                continue
            text = (region.text or "").strip()
            if not text and region.label not in {"text", "title", "header", "footer"}:
                continue
            if not text:
                continue
            blocks.append(self.recognize_region(page, region))
        return blocks

    def _crop_text(self, page: PageAsset, region: LayoutRegion) -> str:
        if page.native_text and region.label != "table":
            lines = page.native_text.splitlines()
            matched = [line for line in lines if line.strip()]
            return "\n".join(matched[:3]) if matched else page.native_text[:200]
        return page.native_text or ""

    def process(self, context: PipelineContext) -> StageResult:
        if context.blocks:
            return StageResult(
                success=True,
                message=f"OCR skipped — preserved {len(context.blocks)} layout blocks",
            )

        blocks: list[ExtractionBlock] = []
        for page in context.pages:
            page_regions = [
                r for r in context.layout_regions if r.bbox.page == page.page_index
            ]
            if page_regions:
                blocks.extend(self.blocks_from_regions(page, page_regions))
            elif page.native_text:
                blocks.extend(self.recognize_page(page))
        context.blocks = blocks
        return StageResult(success=True, message=f"OCR produced {len(blocks)} blocks")

    def supported_formats(self) -> list[str]:
        return ["*"]


class RapidOCRFallbackEngine:
    """Optional RapidOCR backend for scanned pages and images."""

    stage_id = "ocr"
    model_id = "rapidocr-fallback-v1"

    def confidence_threshold(self) -> float:
        return 0.70

    def _engine(self):
        from rapidocr_onnxruntime import RapidOCR

        return RapidOCR()

    def recognize_page(self, page: PageAsset) -> list[ExtractionBlock]:
        if not page.image_path:
            return []
        ocr = self._engine()
        result, _ = ocr(page.image_path)
        blocks: list[ExtractionBlock] = []
        if not result:
            return blocks
        for item in result:
            box, text, score = item[0], item[1], float(item[2])
            xs = [p[0] for p in box]
            ys = [p[1] for p in box]
            blocks.append(
                ExtractionBlock(
                    text=str(text),
                    bbox=BBox(x0=min(xs), y0=min(ys), x1=max(xs), y1=max(ys), page=page.page_index),
                    block_type="text",
                    confidence=Confidence(value=score, label="rapidocr"),
                    provenance=ModelProvenance(model_id=self.model_id, stage=self.stage_id),
                )
            )
        return blocks

    def recognize_region(self, page: PageAsset, region: LayoutRegion) -> ExtractionBlock:
        blocks = self.recognize_page(page)
        for block in blocks:
            if block.text:
                return block
        return ExtractionBlock(
            region_id=region.id,
            text="",
            bbox=region.bbox,
            confidence=Confidence(value=0.0),
            provenance=ModelProvenance(model_id=self.model_id, stage=self.stage_id),
        )

    def process(self, context: PipelineContext) -> StageResult:
        blocks: list[ExtractionBlock] = []
        for page in context.pages:
            if page.image_path:
                try:
                    blocks.extend(self.recognize_page(page))
                except ImportError:
                    context.artifacts.setdefault("warnings", []).append("rapidocr not installed")
        if blocks:
            context.blocks.extend(blocks)
        return StageResult(success=True, message=f"RapidOCR added {len(blocks)} blocks")

    def supported_formats(self) -> list[str]:
        return [".png", ".jpg", ".jpeg", ".tiff", ".webp"]


class EnsembleOCREngine:
    """Per-page hybrid OCR — native text for digital pages, RapidOCR for scanned pages."""

    stage_id = "ocr"
    model_id = "ensemble-ocr-v1"

    def __init__(self) -> None:
        self.primary = NativeTextOCREngine()
        self.fallback = RapidOCRFallbackEngine()

    def confidence_threshold(self) -> float:
        return self.primary.confidence_threshold()

    def _page_needs_ocr(self, page: PageAsset) -> bool:
        native = (page.native_text or "").strip()
        if len(native) > 30:
            return False
        if page.needs_ocr:
            return True
        if page.image_path and not native:
            return True
        return False

    def recognize_region(self, page: PageAsset, region: LayoutRegion) -> ExtractionBlock:
        if self._page_needs_ocr(page) and page.image_path:
            fallback = self.fallback.recognize_region(page, region)
            if fallback.confidence.value > 0:
                return fallback
        block = self.primary.recognize_region(page, region)
        if block.confidence.is_low(self.confidence_threshold()) and page.image_path:
            fallback = self.fallback.recognize_region(page, region)
            if fallback.confidence.value > block.confidence.value:
                return fallback
        return block

    def recognize_page(self, page: PageAsset) -> list[ExtractionBlock]:
        if self._page_needs_ocr(page) and page.image_path:
            try:
                fb = self.fallback.recognize_page(page)
                if fb:
                    return fb
            except ImportError:
                pass
        return self.primary.recognize_page(page)

    def process(self, context: PipelineContext) -> StageResult:
        if context.route and context.route.skip_ocr:
            if not context.blocks:
                self.primary.process(context)
            return StageResult(
                success=True,
                message=f"Fast path — {len(context.blocks)} block(s) from layout",
            )

        blocks = list(context.blocks)
        covered_pages = {b.bbox.page for b in blocks if b.bbox and b.text.strip()}
        ocr_engine = "hybrid"
        warnings: list[str] = []
        scanned_pages = 0
        digital_pages = 0

        for page in context.pages:
            page_index = page.page_index
            page_regions = [
                r for r in context.layout_regions if r.bbox.page == page_index
            ]

            if self._page_needs_ocr(page):
                scanned_pages += 1
                if not page.image_path:
                    warnings.append(f"Page {page_index + 1} needs OCR but no raster image")
                    continue
                try:
                    page_blocks = self.fallback.recognize_page(page)
                    if page_blocks:
                        blocks = [b for b in blocks if not b.bbox or b.bbox.page != page_index]
                        blocks.extend(page_blocks)
                        covered_pages.add(page_index)
                        ocr_engine = "rapidocr"
                except ImportError:
                    warnings.append(
                        "rapidocr not installed — run: pip install docintel-fusion[ocr]"
                    )
                except Exception as exc:
                    warnings.append(f"OCR failed on page {page_index + 1}: {exc}")
                continue

            digital_pages += 1
            if page_index in covered_pages:
                continue

            region_blocks = self.primary.blocks_from_regions(page, page_regions)
            if region_blocks:
                blocks.extend(region_blocks)
                covered_pages.add(page_index)
            elif page.native_text:
                blocks.extend(self.primary.recognize_page(page))
                covered_pages.add(page_index)

        blocks.sort(key=_block_sort_key)
        context.blocks = blocks
        context.artifacts["ocr_engine"] = ocr_engine
        context.artifacts["ocr_page_breakdown"] = {
            "digital_pages": digital_pages,
            "scanned_pages": scanned_pages,
        }
        if warnings:
            context.artifacts.setdefault("warnings", []).extend(warnings)

        return StageResult(
            success=True,
            message=(
                f"Hybrid OCR: {len(blocks)} blocks "
                f"({digital_pages} digital, {scanned_pages} scanned) via {ocr_engine}"
            ),
        )

    def supported_formats(self) -> list[str]:
        return ["*"]
