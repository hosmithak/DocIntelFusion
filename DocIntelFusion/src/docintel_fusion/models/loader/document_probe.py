"""MinerU-style document probing — digital text vs scanned vs image vs mixed."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class ContentOrigin(str, Enum):
    """How text is obtained from the document."""

    DIGITAL_TEXT = "digital_text"      # Native PDF text layer
    SCANNED_IMAGE = "scanned_image"    # Image-only / scanned — needs OCR
    MIXED = "mixed"                    # Some pages digital, some scanned
    IMAGE_FILE = "image_file"          # Uploaded PNG/JPG/TIFF
    OFFICE_NATIVE = "office_native"    # DOCX/XLSX native text
    TEXT_FILE = "text_file"


class PageContentType(str, Enum):
    DIGITAL = "digital"
    SCANNED = "scanned"
    IMAGE_HEAVY = "image_heavy"  # Page has large images + little text
    EMPTY = "empty"


@dataclass
class PageProbe:
    page_index: int
    content_type: PageContentType
    text_chars: int
    word_count: int
    image_count: int
    needs_ocr: bool
    width: float = 0
    height: float = 0


@dataclass
class DocumentProbe:
    """Full document analysis result."""

    source_path: str
    file_format: str
    page_count: int = 1
    content_origin: ContentOrigin = ContentOrigin.DIGITAL_TEXT
    document_type: str = "digital_pdf"
    has_native_text: bool = False
    is_scanned: bool = False
    confidence: float = 0.9
    pages: list[PageProbe] = field(default_factory=list)
    signals: dict[str, Any] = field(default_factory=dict)

    def to_metadata(self) -> dict[str, Any]:
        return {
            "content_origin": self.content_origin.value,
            "document_type": self.document_type,
            "has_native_text": self.has_native_text,
            "is_scanned": self.is_scanned,
            "probe_confidence": self.confidence,
            "page_count": self.page_count,
            "pages_needing_ocr": sum(1 for p in self.pages if p.needs_ocr),
            "pages_digital": sum(1 for p in self.pages if p.content_type == PageContentType.DIGITAL),
            "pages_scanned": sum(1 for p in self.pages if p.content_type == PageContentType.SCANNED),
            "page_breakdown": [
                {
                    "page": p.page_index + 1,
                    "type": p.content_type.value,
                    "text_chars": p.text_chars,
                    "images": p.image_count,
                    "needs_ocr": p.needs_ocr,
                }
                for p in self.pages
            ],
        }


def probe_pdf(path: Path, sample_pages: int | None = None) -> DocumentProbe:
    """Probe PDF — per-page digital vs scanned detection (MinerU hybrid style)."""
    import pdfplumber

    pages: list[PageProbe] = []
    with pdfplumber.open(path) as pdf:
        page_count = len(pdf.pages)
        indices = range(page_count) if sample_pages is None else range(min(sample_pages, page_count))

        for i in indices:
            page = pdf.pages[i]
            text = page.extract_text() or ""
            words = page.extract_words() or []
            images = getattr(page, "images", None) or []
            text_chars = len(text.strip())
            word_count = len(words)
            image_count = len(images)

            content_type, needs_ocr = _classify_page(text_chars, word_count, image_count, float(page.width), float(page.height))

            pages.append(
                PageProbe(
                    page_index=i,
                    content_type=content_type,
                    text_chars=text_chars,
                    word_count=word_count,
                    image_count=image_count,
                    needs_ocr=needs_ocr,
                    width=float(page.width),
                    height=float(page.height),
                )
            )

    # Extend to full page count if sampled
    if sample_pages and page_count > sample_pages:
        for i in range(sample_pages, page_count):
            pages.append(PageProbe(page_index=i, content_type=PageContentType.DIGITAL, text_chars=0, word_count=0, image_count=0, needs_ocr=False))

    digital = sum(1 for p in pages if p.content_type == PageContentType.DIGITAL and not p.needs_ocr)
    digital += sum(1 for p in pages if p.content_type == PageContentType.IMAGE_HEAVY and not p.needs_ocr)
    scanned = sum(1 for p in pages if p.needs_ocr)
    total_text = sum(p.text_chars for p in pages)

    # MinerU-style routing: few image-only pages → digital; several → hybrid mixed
    if scanned > 0 and digital > 0 and total_text > 300:
        if scanned <= max(1, int(page_count * 0.2)):
            origin = ContentOrigin.DIGITAL_TEXT
            doc_type = "digital_pdf"
            has_text, is_scanned = True, False
            confidence = 0.88
            for p in pages:
                if p.needs_ocr and p.text_chars < 20:
                    p.needs_ocr = False
            scanned = sum(1 for p in pages if p.needs_ocr)
            digital = page_count - scanned
        elif scanned <= max(2, int(page_count * 0.4)):
            origin = ContentOrigin.MIXED
            doc_type = "mixed_pdf"
            has_text, is_scanned = True, True
            confidence = 0.87
        else:
            origin = ContentOrigin.MIXED
            doc_type = "mixed_pdf"
            has_text, is_scanned = total_text > 50, True
            confidence = 0.85
    elif scanned == 0 and total_text > 50:
        origin = ContentOrigin.DIGITAL_TEXT
        doc_type = "digital_pdf"
        has_text, is_scanned = True, False
        confidence = 0.92
    elif scanned == page_count or total_text < 20:
        origin = ContentOrigin.SCANNED_IMAGE
        doc_type = "scanned_pdf"
        has_text, is_scanned = False, True
        confidence = 0.9
    elif scanned > 0 and digital > 0:
        origin = ContentOrigin.MIXED
        doc_type = "mixed_pdf"
        has_text, is_scanned = total_text > 50, True
        confidence = 0.85
    else:
        origin = ContentOrigin.DIGITAL_TEXT
        doc_type = "digital_pdf"
        has_text, is_scanned = total_text > 30, False
        confidence = 0.8

    return DocumentProbe(
        source_path=str(path),
        file_format="pdf",
        page_count=page_count,
        content_origin=origin,
        document_type=doc_type,
        has_native_text=has_text,
        is_scanned=is_scanned,
        confidence=confidence,
        pages=pages,
        signals={
            "total_text_chars": total_text,
            "digital_pages": digital,
            "scanned_pages": scanned,
            "image_heavy_pages": sum(1 for p in pages if p.content_type == PageContentType.IMAGE_HEAVY),
        },
    )


def _classify_page(
    text_chars: int, word_count: int, image_count: int, width: float, height: float
) -> tuple[PageContentType, bool]:
    """Classify a single page and decide if OCR is needed."""
    # Truly empty / image-only scan
    if text_chars < 8 and word_count < 2:
        if image_count >= 1:
            return PageContentType.SCANNED, True
        return PageContentType.EMPTY, True

    # Native text layer present — decorative images do not require OCR
    if word_count >= 3:
        if image_count >= 1 and text_chars < 120:
            return PageContentType.IMAGE_HEAVY, False
        return PageContentType.DIGITAL, False

    if text_chars < 20 and image_count >= 1 and word_count < 3:
        return PageContentType.SCANNED, True

    if text_chars >= 40 and word_count >= 6:
        return PageContentType.DIGITAL, False

    if text_chars < 30:
        return PageContentType.SCANNED, True

    return PageContentType.DIGITAL, False


def probe_image(path: Path) -> DocumentProbe:
    """Probe image file — always needs OCR."""
    try:
        from PIL import Image

        with Image.open(path) as img:
            w, h = img.size
    except Exception:
        w, h = 0, 0

    return DocumentProbe(
        source_path=str(path),
        file_format=path.suffix.lstrip(".").lower(),
        page_count=1,
        content_origin=ContentOrigin.IMAGE_FILE,
        document_type="image",
        has_native_text=False,
        is_scanned=True,
        confidence=0.95,
        pages=[
            PageProbe(
                page_index=0,
                content_type=PageContentType.SCANNED,
                text_chars=0,
                word_count=0,
                image_count=1,
                needs_ocr=True,
                width=float(w),
                height=float(h),
            )
        ],
        signals={"image_file": True},
    )


def probe_document(path: str | Path) -> DocumentProbe:
    """Probe any supported document."""
    p = Path(path)
    ext = p.suffix.lower()

    if ext == ".pdf":
        return probe_pdf(p)
    if ext in {".png", ".jpg", ".jpeg", ".tiff", ".tif", ".webp", ".heic", ".bmp", ".gif"}:
        return probe_image(p)
    if ext in {".docx", ".pptx", ".odt", ".xlsx", ".xls", ".csv", ".txt", ".md", ".rtf"}:
        return DocumentProbe(
            source_path=str(p),
            file_format=ext.lstrip("."),
            content_origin=ContentOrigin.OFFICE_NATIVE if ext != ".txt" else ContentOrigin.TEXT_FILE,
            document_type="office" if ext in {".docx", ".pptx"} else "spreadsheet" if ext in {".xlsx", ".csv"} else "text",
            has_native_text=True,
            is_scanned=False,
            confidence=0.9,
            pages=[PageProbe(page_index=0, content_type=PageContentType.DIGITAL, text_chars=100, word_count=20, image_count=0, needs_ocr=False)],
        )
    return DocumentProbe(source_path=str(p), file_format=ext.lstrip("."))


def rasterize_pdf_page(pdf_path: str | Path, page_index: int, output_path: str | Path, *, resolution: int = 200) -> str:
    """Render a PDF page to PNG for OCR (scanned pages)."""
    import pdfplumber

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[page_index]
        img = page.to_image(resolution=resolution)
        img.save(str(out), format="PNG")
    return str(out.resolve())
