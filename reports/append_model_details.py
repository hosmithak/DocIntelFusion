#!/usr/bin/env python3
"""Append model/architecture appendix to the existing 9-page evaluation PDF."""

from __future__ import annotations

from datetime import date
from pathlib import Path

REPORTS = Path(__file__).resolve().parent
EXISTING_PDF = REPORTS / "OCR_Framework_Evaluation_Report.pdf"
APPENDIX_HTML = REPORTS / "model_appendix.html"
MERGED_PDF = REPORTS / "OCR_Framework_Evaluation_Report.pdf"
BACKUP_PDF = REPORTS / "OCR_Framework_Evaluation_Report_9pages.pdf"
FIRST_N_PAGES = 9


def model_table(rows: list[tuple[str, str, str, str]]) -> str:
    body = "".join(
        f"<tr><td>{task}</td><td><strong>{model}</strong></td><td>{mtype}</td><td>{status}</td></tr>"
        for task, model, mtype, status in rows
    )
    return (
        "<table class='model-table'><thead><tr>"
        "<th>Pipeline Task</th><th>Model / Architecture</th><th>Type</th><th>Local Benchmark</th>"
        f"</tr></thead><tbody>{body}</tbody></table>"
    )


FRAMEWORK_MODELS: dict[str, list[tuple[str, str, str, str]]] = {
    "MinerU 2.5 Hybrid (Medium)": [
        ("Document routing", "Hybrid engine router (digital text vs vision path)", "Heuristic + pipeline logic", "Used"),
        ("Layout detection", "PP-DocLayoutV2 (RT-DETR-style layout detector)", "Transformer + detection", "Used"),
        ("Reading order", "PP-DocLayoutV2 reading-order head (PPDocLayoutV2ReadingOrder)", "Transformer (submodule)", "Used"),
        ("OCR (text recognition)", "PP-OCRv6 via PytorchPaddleOCR", "CNN (PPLCNetV4 + DB/LightSVTR)", "Used"),
        ("Table classification", "PP-LCNet_x1_0_table_cls", "CNN classifier", "Used"),
        ("Table structure (wired)", "UnetStructure / unet.onnx (UnetTableModel)", "CNN (U-Net)", "Used"),
        ("Table structure (wireless)", "SlanetPlus / slanet-plus.onnx (SLANet+)", "CNN (SLANet+)", "Used"),
        ("Table orientation", "MineruTableOrientationClsModel", "Heuristic + OCR-assisted", "Used"),
        ("Formula recognition", "UniMERNet small (unimernet_hf_small_2503); alt: PP-FormulaNet+", "Transformer", "Used if enabled"),
        ("VLM block understanding", "MinerU2.5-Pro-2605-1.2B (opendatalab/MinerU2.5-Pro-2605-1.2B)", "VLM (1.2B)", "Used (hybrid medium)"),
        ("Full VLM backend (alt.)", "MinerU2.5-Pro-2605-1.2B", "VLM", "Optional (vlm-engine)"),
        ("Pipeline-only backend (alt.)", "PP-DocLayoutV2 + PP-OCRv6 + table models (no VLM)", "CNN/Transformer mix", "Optional"),
    ],
    "IBM Docling (local CLI — standard preset)": [
        ("Layout detection", "docling-layout-heron (RT-DETR layout-heron, ResNet50 backbone)", "Transformer (RT-DETR)", "Used"),
        ("OCR", "RapidOCR (auto-selected by OcrAutoOptions; ONNX/torch)", "CNN (RapidOCR / PP-OCRv4 family)", "Used"),
        ("Table structure", "TableFormer V1 accurate (docling-project/docling-models)", "Transformer (TableFormer)", "Used"),
        ("Reading order", "ReadingOrderPredictor (reading_order_rb)", "Heuristic / rule-based", "Used"),
        ("Heading hierarchy", "HeadingHierarchyModel (bookmarks + font heuristics)", "Heuristic", "Used"),
        ("Code enrichment", "CodeFormulaV2 (docling-project/CodeFormulaV2)", "VLM", "Optional (off by default)"),
        ("Formula enrichment", "CodeFormulaV2 preset codeformulav2", "VLM", "Optional (off by default)"),
        ("Picture classification", "DocumentFigureClassifier-v2.5 (EfficientNet)", "CNN", "Optional (off by default)"),
        ("Picture description", "SmolDocling-256M / Granite-Docling", "VLM", "Optional (off by default)"),
        ("Alt. layout models", "docling-layout-egret-{medium,large,xlarge}, layout-heron-101", "Transformer (RT-DETR)", "Optional"),
        ("Alt. table models", "TableFormerV2; granite_vision_table", "Transformer / VLM", "Optional"),
        ("Full VLM pipeline (alt.)", "granite_docling, smoldocling, deepseek_ocr, chandra_ocr2", "VLM", "Optional (--pipeline vlm)"),
    ],
    "Marker (local CPU — default, no LLM)": [
        ("PDF text extraction", "pdftext (native PDF text layer)", "Heuristic", "Used first when available"),
        ("Layout detection", "Surya LayoutPredictor — checkpoint layout/2025_09_23", "Transformer (surya-multimodal-foundation)", "Used"),
        ("Reading order", "Layout position ordering from Surya layout model", "Transformer-derived", "Used"),
        ("Text line detection", "text_detection/2025_05_07 (EfficientViT semantic segmentation)", "CNN (EfficientViT)", "Used"),
        ("OCR / text recognition", "Surya RecognitionPredictor — text_recognition/2025_09_23", "Transformer", "Used"),
        ("OCR quality gate", "ocr_error_detection/2025_02_18 (DistilBERT classifier)", "Transformer (classifier)", "Used"),
        ("Table recognition", "table_recognition/2025_02_18 (Donut-Swin)", "Transformer (Donut-Swin)", "Used"),
        ("Formula / equation blocks", "Surya RecognitionPredictor (EquationProcessor, ocr_with_boxes)", "Transformer", "Used"),
        ("Block ordering (sliced pages)", "OrderProcessor", "Heuristic", "Used when needed"),
        ("LLM post-processing", "gemini-2.0-flash (GoogleGeminiService default)", "LLM", "Optional (--use_llm; not used)"),
        ("Hosted VLM (alt.)", "Chandra (datalab managed platform)", "VLM", "Optional (hosted)"),
    ],
    "PaddleOCR PP-StructureV3 (local webapp)": [
        ("Layout detection", "PP-DocLayout_plus-L (RT-DETR-L)", "Transformer (RT-DETR)", "Used"),
        ("Region / sub-layout", "PP-DocBlockLayout", "Transformer (RT-DETR-L)", "Optional"),
        ("OCR detection", "PP-OCRv5_server_det", "CNN", "Used"),
        ("OCR recognition", "PP-OCRv5_server_rec", "CNN/Transformer hybrid", "Used"),
        ("Reading order", "PP-StructureV3 layout-order recovery", "Heuristic / pipeline logic", "Used"),
        ("Table classification", "PP-StructureV3 table-classification submodule", "CNN", "Used"),
        ("Table structure (wired)", "SLANeXt_wired (also supports SLANet_plus)", "CNN/Transformer", "Used"),
        ("Table structure (wireless)", "SLANeXt_wireless", "CNN/Transformer", "Used"),
        ("Table cell detection", "RT-DETR-L_wired_table_cell_det / RT-DETR-L_wireless_table_cell_det", "Transformer (RT-DETR)", "Used"),
        ("Formula recognition", "UniMERNet / PP-FormulaNet-S/L / PP-FormulaNet_plus-S/M/L", "Transformer", "Used (enabled in run)"),
        ("Chart recognition", "PP-StructureV3 chart submodule", "VLM/CNN", "Optional (off in benchmark)"),
        ("Doc preprocessor", "PP-LCNet orientation/unwarping models", "CNN", "Disabled in local webapp"),
        ("Standalone PP-OCR (alt.)", "PP-OCRv5_server_det + PP-OCRv5_server_rec", "CNN", "Optional (separate tab)"),
    ],
    "Surya Document OCR 2 (dococr VLM)": [
        ("Core VLM engine", "datalab-to/surya-ocr-2 (~650M, Qwen3.5-style VLM)", "VLM", "Used"),
        ("Full-page OCR", "surya-ocr-2 + HIGH_ACCURACY_BBOX_PROMPT", "VLM", "Used"),
        ("Layout analysis", "surya-ocr-2 + PROMPT_TYPE_LAYOUT", "VLM", "Used"),
        ("Table recognition", "surya-ocr-2 + PROMPT_TYPE_TABLE_REC", "VLM", "Used when table workflow invoked"),
        ("Block OCR", "surya-ocr-2 + PROMPT_TYPE_BLOCK", "VLM", "Optional"),
        ("Reading order", "VLM layout output (reading_order / position fields)", "VLM-derived", "Used"),
        ("Math / formula", "surya-ocr-2 VLM with math prompt tags", "VLM", "Used"),
        ("Text line detection (alt.)", "text_detection/2025_05_07 (EfficientViT segformer)", "CNN", "Optional (doc_detect)"),
        ("OCR error detection (alt.)", "ocr_error_detection/2025_02_18 (DistilBERT)", "Transformer", "Optional"),
        ("Column-split mode", "DOCOCR_OCR_MODE=columns (4-column heuristic + VLM)", "Heuristic + VLM", "Configurable"),
        ("GGUF deployment (alt.)", "datalab-to/surya-ocr-2-gguf", "VLM (quantized)", "Optional"),
    ],
}


def build_appendix_html() -> str:
    today = date.today().strftime("%B %d, %Y")
    sections = []
    for framework, rows in FRAMEWORK_MODELS.items():
        sections.append(
            f"""
            <section class="framework-models page-break">
              <h2>{framework}</h2>
              <p class="framework-note">Every task below lists the exact model or architecture used in the pipeline.</p>
              {model_table(rows)}
            </section>
            """
        )

    cross_rows = [
        ("Layout detection", "PP-DocLayoutV2", "docling-layout-heron", "Surya layout 2025_09_23", "PP-DocLayout_plus-L", "surya-ocr-2 VLM"),
        ("OCR / text recognition", "PP-OCRv6", "RapidOCR (auto)", "Surya rec 2025_09_23", "PP-OCRv5_server", "surya-ocr-2 VLM"),
        ("Table structure", "SLANet+ / U-Net", "TableFormer V1 Accurate", "Donut-Swin table rec", "SLANeXt wired/wireless", "surya-ocr-2 VLM"),
        ("Formula recognition", "UniMERNet small", "CodeFormulaV2 (off)", "Surya recognition", "PP-FormulaNet family", "surya-ocr-2 VLM"),
        ("Reading order", "PP-DocLayoutV2 RO head", "reading_order_rb", "Surya layout positions", "Pipeline layout-order", "VLM layout positions"),
        ("VLM / LLM layer", "MinerU2.5-Pro-1.2B", "Off (standard preset)", "Off (gemini optional)", "Off", "surya-ocr-2 VLM"),
    ]
    cross_body = "".join(
        f"<tr><td>{task}</td><td>{mineru}</td><td>{docling}</td><td>{marker}</td><td>{paddle}</td><td>{surya}</td></tr>"
        for task, mineru, docling, marker, paddle, surya in cross_rows
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <title>Model &amp; Architecture Appendix</title>
  <style>
    @page {{ size: A4; margin: 16mm; }}
    body {{
      font-family: "Segoe UI", Arial, sans-serif;
      color: #1f2937;
      line-height: 1.5;
      max-width: 920px;
      margin: 0 auto;
      padding: 24px;
      background: #fff;
    }}
    h1 {{ color: #0f2744; font-size: 28px; margin-bottom: 6px; }}
    h2 {{ color: #1a4a7a; font-size: 18px; margin-top: 0; }}
    .subtitle {{ color: #4b5563; font-size: 14px; margin-bottom: 24px; }}
    .intro {{
      background: #f0f9ff;
      border: 1px solid #bae6fd;
      border-radius: 10px;
      padding: 16px 18px;
      margin-bottom: 24px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      margin: 12px 0 20px;
      font-size: 11.5px;
    }}
    th, td {{
      border: 1px solid #d1d5db;
      padding: 8px 10px;
      text-align: left;
      vertical-align: top;
    }}
    th {{ background: #f3f4f6; font-size: 11px; }}
    .model-table td:nth-child(2) {{ min-width: 220px; }}
    .framework-models {{ margin-bottom: 24px; }}
    .framework-note {{ color: #6b7280; font-size: 12px; margin: 4px 0 10px; }}
    .page-break {{ page-break-before: always; }}
    .legend {{
      font-size: 12px;
      color: #4b5563;
      margin-top: 8px;
    }}
    footer {{ margin-top: 28px; font-size: 11px; color: #6b7280; }}
  </style>
</head>
<body>
  <h1>Appendix: Models &amp; Architectures by Task</h1>
  <p class="subtitle">Added to evaluation report &bull; {today}</p>

  <section class="intro">
    <p>
      This appendix documents the <strong>exact deep-learning models, VLMs, and LLMs</strong>
      used for each pipeline task in every framework evaluated. Models marked
      <strong>Used</strong> were active in our local benchmark run on
      <em>emergency_hotlines.pdf</em>. Models marked <strong>Optional</strong> are available
      in the framework but were not enabled during the benchmark.
    </p>
    <p class="legend">
      <strong>Model types:</strong>
      CNN = convolutional network &bull;
      Transformer = attention-based model &bull;
      VLM = vision-language model &bull;
      LLM = large language model (external API) &bull;
      Heuristic = rule-based logic without neural inference
    </p>
  </section>

  <section>
    <h2>Quick Cross-Framework Model Map (Benchmarked Runs)</h2>
    <table>
      <thead>
        <tr>
          <th>Task</th>
          <th>MinerU 2.5</th>
          <th>Docling</th>
          <th>Marker</th>
          <th>PaddleOCR</th>
          <th>Surya OCR 2</th>
        </tr>
      </thead>
      <tbody>{cross_body}</tbody>
    </table>
  </section>

  <section class="page-break">
    <h2 style="font-size:22px; color:#0f2744;">Detailed Model Inventory Per Framework</h2>
    <p>Each framework section lists every pipeline stage and the specific model checkpoint or architecture name.</p>
  </section>

  {"".join(sections)}

  <footer>
    Appendix generated {today}. Sources: MinerU enum_class/model_init, Docling pipeline_options,
    Marker models.py + Surya checkpoints, PaddleOCR PP-StructureV3 docs, Surya dococr settings.
    First 9 pages of the main report are unchanged.
  </footer>
</body>
</html>
"""


def html_to_pdf(html_path: Path, pdf_path: Path) -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.goto(html_path.resolve().as_uri(), wait_until="networkidle")
        page.pdf(
            path=str(pdf_path),
            format="A4",
            print_background=True,
            margin={"top": "14mm", "bottom": "14mm", "left": "12mm", "right": "12mm"},
        )
        browser.close()


def merge_pdfs(base_pages_pdf: Path, appendix_pdf: Path, output_pdf: Path, max_base_pages: int) -> None:
    from pypdf import PdfReader, PdfWriter

    reader_base = PdfReader(str(base_pages_pdf))
    reader_appendix = PdfReader(str(appendix_pdf))
    writer = PdfWriter()

    for index in range(min(max_base_pages, len(reader_base.pages))):
        writer.add_page(reader_base.pages[index])

    for page in reader_appendix.pages:
        writer.add_page(page)

    with output_pdf.open("wb") as handle:
        writer.write(handle)


def main() -> None:
    if not EXISTING_PDF.is_file():
        raise SystemExit(f"Missing base PDF: {EXISTING_PDF}")

    # Preserve the original 9-page report exactly.
    if not BACKUP_PDF.exists():
        BACKUP_PDF.write_bytes(EXISTING_PDF.read_bytes())

    appendix_html = build_appendix_html()
    APPENDIX_HTML.write_text(appendix_html, encoding="utf-8")

    appendix_pdf = REPORTS / "model_appendix.pdf"
    html_to_pdf(APPENDIX_HTML, appendix_pdf)

    merge_pdfs(BACKUP_PDF, appendix_pdf, MERGED_PDF, FIRST_N_PAGES)

    from pypdf import PdfReader

    total = len(PdfReader(str(MERGED_PDF)).pages)
    print(f"Preserved first {FIRST_N_PAGES} pages unchanged from: {BACKUP_PDF}")
    print(f"Appendix HTML: {APPENDIX_HTML}")
    print(f"Appendix PDF:  {appendix_pdf}")
    print(f"Merged PDF:    {MERGED_PDF} ({total} pages total)")


if __name__ == "__main__":
    main()
