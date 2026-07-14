"""Universal document loader — PDF, Office, images, text."""

from __future__ import annotations

import csv
import mimetypes
import tempfile
from pathlib import Path
from typing import Any

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import DocumentInput, PageAsset
from docintel_fusion.interfaces.base import StageResult
from docintel_fusion.models.loader.document_probe import probe_document, probe_pdf, rasterize_pdf_page

_IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tiff", ".tif", ".webp", ".heic", ".bmp", ".gif"}
_OFFICE_EXT = {".docx", ".pptx", ".odt"}
_SHEET_EXT = {".xlsx", ".xls", ".csv"}
_TEXT_EXT = {".txt", ".md", ".rtf"}


class UniversalInputLoader:
    """Loads documents with MinerU-style scan/digital probing and page rasterization."""

    stage_id = "input_loader"
    model_id = "universal-loader-v2"

    SUPPORTED = sorted({".pdf", *_IMAGE_EXT, *_OFFICE_EXT, *_SHEET_EXT, *_TEXT_EXT})

    def load(self, source_path: str) -> DocumentInput:
        path = Path(source_path)
        if not path.is_file():
            raise FileNotFoundError(source_path)

        mime, _ = mimetypes.guess_type(path.name)
        ext = path.suffix.lower()
        probe = probe_document(path)
        meta = probe.to_metadata()
        meta["size_bytes"] = path.stat().st_size

        return DocumentInput(
            source_path=str(path.resolve()),
            mime_type=mime or "application/octet-stream",
            file_format=ext.lstrip("."),
            page_count=probe.page_count,
            has_native_text=probe.has_native_text,
            is_scanned=probe.is_scanned,
            language_hint=None,
            metadata=meta,
        )

    def extract_pages(self, source_path: str) -> list[PageAsset]:
        path = Path(source_path)
        ext = path.suffix.lower()

        if ext == ".pdf":
            return self._extract_pdf_pages(path)
        if ext in _TEXT_EXT:
            text = path.read_text(encoding="utf-8", errors="replace")
            return [PageAsset(page_index=0, native_text=text, width=612, height=792)]
        if ext == ".csv":
            return self._extract_csv_pages(path)
        if ext in _IMAGE_EXT:
            return self._extract_image_pages(path)
        if ext == ".docx":
            return self._extract_docx_pages(path)
        if ext == ".xlsx":
            return self._extract_xlsx_pages(path)
        probe = probe_document(path)
        return [PageAsset(page_index=i) for i in range(probe.page_count)]

    def _extract_image_pages(self, path: Path) -> list[PageAsset]:
        try:
            from PIL import Image

            with Image.open(path) as img:
                w, h = img.size
            return [
                PageAsset(
                    page_index=0,
                    image_path=str(path.resolve()),
                    width=float(w),
                    height=float(h),
                    needs_ocr=True,
                )
            ]
        except Exception:
            return [
                PageAsset(
                    page_index=0,
                    image_path=str(path.resolve()),
                    needs_ocr=True,
                )
            ]

    def _extract_pdf_pages(self, path: Path) -> list[PageAsset]:
        import pdfplumber

        probe = probe_pdf(path)
        pages: list[PageAsset] = []
        raster_dir = Path(tempfile.mkdtemp(prefix="docintel_pages_"))

        with pdfplumber.open(path) as pdf:
            for index, pdf_page in enumerate(pdf.pages):
                page_probe = probe.pages[index] if index < len(probe.pages) else None
                native_text = pdf_page.extract_text() or ""
                image_path: str | None = None

                if page_probe and page_probe.needs_ocr:
                    try:
                        image_path = rasterize_pdf_page(
                            path, index, raster_dir / f"page_{index}.png"
                        )
                    except Exception:
                        image_path = None

                needs_ocr = bool(page_probe and page_probe.needs_ocr)
                pages.append(
                    PageAsset(
                        page_index=index,
                        width=float(pdf_page.width),
                        height=float(pdf_page.height),
                        native_text=native_text,
                        image_path=image_path,
                        needs_ocr=needs_ocr,
                    )
                )
        return pages

    def _extract_csv_pages(self, path: Path) -> list[PageAsset]:
        rows = list(csv.reader(path.open(encoding="utf-8-sig", errors="replace")))
        if not rows:
            return [PageAsset(page_index=0, native_text="", width=800, height=600)]
        # Preserve tab-separated grid for table engine
        text = "\n".join("\t".join(row) for row in rows)
        return [PageAsset(page_index=0, native_text=text, width=1200, height=max(600, len(rows) * 20))]

    def _extract_docx_pages(self, path: Path) -> list[PageAsset]:
        from docx import Document

        document = Document(str(path))
        paragraphs = [p.text for p in document.paragraphs if p.text.strip()]
        return [PageAsset(page_index=0, native_text="\n".join(paragraphs), width=612, height=792)]

    def _extract_xlsx_pages(self, path: Path) -> list[PageAsset]:
        from openpyxl import load_workbook

        workbook = load_workbook(path, read_only=True, data_only=True)
        try:
            sheet = workbook.active
            lines: list[str] = []
            for row in sheet.iter_rows(values_only=True):
                cells = [str(c) if c is not None else "" for c in row]
                if any(cells):
                    lines.append("\t".join(cells))
            return [PageAsset(page_index=0, native_text="\n".join(lines), width=800, height=600)]
        finally:
            workbook.close()

    def process(self, context: PipelineContext) -> StageResult:
        path = Path(context.input.source_path)
        context.pages = self.extract_pages(context.input.source_path)
        context.artifacts["pdf_handle"] = context.input.source_path
        if path.is_file():
            context.artifacts["document_probe"] = probe_document(path).to_metadata()
        return StageResult(success=True, message=f"Loaded {len(context.pages)} page(s)")

    def supported_formats(self) -> list[str]:
        return self.SUPPORTED
