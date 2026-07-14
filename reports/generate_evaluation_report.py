#!/usr/bin/env python3
"""Generate a clear, visual OCR framework evaluation PDF from benchmark results."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = Path(__file__).resolve().parent
RESULTS_JSON = REPORTS / "benchmark" / "results.json"
HTML_OUT = REPORTS / "evaluation_report.html"
PDF_OUT = REPORTS / "OCR_Framework_Evaluation_Report.pdf"


def load_results() -> dict:
    return json.loads(RESULTS_JSON.read_text(encoding="utf-8"))


def framework_rows(data: dict) -> list[dict]:
    primary = [
        "MinerU 2.5 Hybrid (Medium)",
        "IBM Docling (local CLI)",
        "Marker (local CPU)",
        "PaddleOCR PP-StructureV3",
        "Surya Document OCR 2",
    ]
    rows = []
    for name in primary:
        item = data["frameworks"][name]
        summary = item["summary"]
        rows.append(
            {
                "name": name.replace(" (local CLI)", "").replace(" (local CPU)", ""),
                "strict": summary["strict_accuracy_pct"],
                "phone": summary["phone_accuracy_pct"],
                "status": item.get("run_status", "unknown"),
                "config": item.get("config", "local benchmark run"),
            }
        )
    return rows


def svg_pipeline(title: str, boxes: list[tuple[str, str]], color: str) -> str:
    width = 700
    box_h = 42
    gap = 18
    start_y = 36
    rects = []
    arrows = []
    for index, (label, detail) in enumerate(boxes):
        y = start_y + index * (box_h + gap)
        rects.append(
            f'<rect x="40" y="{y}" width="620" height="{box_h}" rx="8" fill="{color}" opacity="0.12" stroke="{color}" stroke-width="1.5"/>'
            f'<text x="60" y="{y + 18}" font-size="13" font-weight="700" fill="#1f2937">{label}</text>'
            f'<text x="60" y="{y + 33}" font-size="11" fill="#4b5563">{detail}</text>'
        )
        if index < len(boxes) - 1:
            ay = y + box_h + 4
            arrows.append(
                f'<line x1="350" y1="{ay}" x2="350" y2="{ay + gap - 8}" stroke="{color}" stroke-width="2" marker-end="url(#arrow)"/>'
            )
    height = start_y + len(boxes) * (box_h + gap) + 10
    return f"""
    <svg viewBox="0 0 {width} {height}" width="100%" role="img" aria-label="{title} architecture">
      <defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto"><path d="M0,0 L6,3 L0,6 Z" fill="{color}"/></marker></defs>
      <text x="20" y="20" font-size="14" font-weight="700" fill="#111827">{title}</text>
      {''.join(rects)}{''.join(arrows)}
    </svg>
    """


ARCHITECTURES = {
    "MinerU 2.5": svg_pipeline(
        "MinerU 2.5 Hybrid Pipeline",
        [
            ("Input Router", "Detects digital PDF vs scanned image; chooses fast text path or vision path"),
            ("Layout Analysis", "YOLO-style region detection: text, table, figure, header, footer"),
            ("Content Extraction", "OCR + table HTML + formula recognition on selected regions"),
            ("Reading Order", "Rebuilds human reading sequence across multi-column pages"),
            ("Export", "Markdown, JSON content_list, HTML with preserved structure"),
        ],
        "#2563eb",
    ),
    "IBM Docling": svg_pipeline(
        "IBM Docling Pipeline",
        [
            ("Document Ingestion", "PDF, DOCX, PPTX, images; local CLI or docling-serve API"),
            ("Layout Model", "Detects page elements and bounding regions"),
            ("TableFormer", "Dedicated table structure recovery for bordered and borderless tables"),
            ("OCR Backend", "RapidOCR locally; optional VLM OCR when GPU is available"),
            ("Export", "Markdown, HTML, JSON document graph for downstream RAG"),
        ],
        "#0f766e",
    ),
    "Marker": svg_pipeline(
        "Marker Pipeline",
        [
            ("PDF to Images", "Rasterize pages for vision models"),
            ("Layout Recognition", "Segment text blocks, tables, images, headings"),
            ("OCR + Table Recognition", "Detect boxes, run OCR, rebuild table grids"),
            ("Markdown Renderer", "Merge all regions into clean Markdown"),
            ("Optional LLM Pass", "Gemini/OpenAI correction when API key is configured"),
        ],
        "#7c3aed",
    ),
    "PaddleOCR": svg_pipeline(
        "PaddleOCR PP-StructureV3",
        [
            ("Document Parser", "PP-StructureV3 orchestrates layout + OCR + table + formula"),
            ("Layout Detection", "Region classification for text, table, figure, title"),
            ("OCR Engine", "PP-OCRv5 multilingual text recognition"),
            ("Table System", "Table structure recognition and HTML/Excel export"),
            ("Serving", "Python API, MCP server, FastDeploy, and web UI"),
        ],
        "#c2410c",
    ),
    "Surya": svg_pipeline(
        "Surya Document OCR 2",
        [
            ("Page Image", "Input image or rendered PDF page"),
            ("Layout Detector", "Finds text lines, blocks, tables, pictures"),
            ("Recognition", "Multilingual OCR on detected regions"),
            ("Reading Order", "Sorts blocks for natural top-to-bottom flow"),
            ("Output Blocks", "HTML/JSON with bbox metadata per text block"),
        ],
        "#be123c",
    ),
}


PROS_CONS = {
    "MinerU 2.5": {
        "pros": [
            "Highest overall accuracy in our local benchmark and on OmniDocBench v1.6.",
            "Strong table handling: NCR and GMMA hotline tables parsed with 100% strict pairing.",
            "Hybrid engine balances speed and quality; good default for mixed document batches.",
            "Rich outputs: JSON content_list is easy to feed into RAG or validation pipelines.",
        ],
        "cons": [
            "Heavier GPU memory footprint than lightweight OCR-only tools.",
            "National Agencies section had 4 entity-label truncation issues (phones still correct).",
            "Smaller enterprise integration ecosystem than Docling or PaddleOCR.",
            " AGPL license may require legal review for some commercial redistribution cases.",
        ],
    },
    "IBM Docling": {
        "pros": [
            "Clean local CLI run succeeded on CPU with RapidOCR fallback.",
            "Excellent at extracting footer/private-sector text blocks and contact lines.",
            "MIT license and IBM backing make it attractive for enterprise adoption.",
            "Modular pipeline, docling-serve API, MCP tools, and LangChain/LlamaIndex integrations.",
            "TableFormer is purpose-built for complex table reconstruction.",
        ],
        "cons": [
            "On this benchmark, table columns were misaligned (911 merged into header row).",
            "Only 16.3% strict pairing — numbers found, but entity-to-phone links were lost.",
            "Multi-column page collapsed into paragraphs for National Agencies.",
            "Best table accuracy preset needs extra configuration; default run is not table-optimal.",
        ],
    },
    "Marker": {
        "pros": [
            "Local CPU run completed in ~23 seconds for the benchmark PDF.",
            "Best strict pairing after MinerU: 60.5% — NCR/GMMA tables nearly perfect.",
            "Preserves multi-column layout in a single structured Markdown table.",
            "Simple CLI, active community, and optional LLM cleanup for hard documents.",
            "Good middle ground between accuracy and setup complexity.",
        ],
        "cons": [
            "National Agencies and Private Sector columns merged — 0% strict pairing there.",
            "Merged mega-table is human-readable but hard to machine-parse reliably.",
            "No native DOCX/XLSX ingestion; PDF/image focused.",
            "LLM enhancement requires external API keys and adds cost/latency.",
        ],
    },
    "PaddleOCR": {
        "pros": [
            "Very broad format and deployment support: Python, C++, mobile, MCP, services.",
            "Native PDF text mode reaches 97.7% phone accuracy without OCR errors.",
            "Strong multilingual OCR and active PaddlePaddle ecosystem.",
            "PP-StructureV3 is a full pipeline: layout, table, formula, chart, seal recognition.",
            "Apache 2.0 license is enterprise friendly.",
        ],
        "cons": [
            "PP-StructureV3 mangled column alignment on this multi-column table (11.6% strict).",
            "Recovered only 6 structured rows from a 43-row ground truth.",
            "Steep learning curve: many modules, configs, and deployment paths.",
            "Table output mixed entities and phones into wrong cells (e.g., Pasig/Pateros merge).",
        ],
    },
    "Surya": {
        "pros": [
            "Fully open OCR toolkit with layout, table, LaTeX, and reading-order models.",
            "Lightweight to deploy for OCR-centric workflows and custom pipelines.",
            "Good block-level HTML output with bounding boxes for UI overlays.",
            "Strong multilingual coverage and clean Python API.",
        ],
        "cons": [
            "Lowest phone accuracy in this benchmark: 48.8% (21 of 43 numbers missed).",
            "Reading-order failures merged left-column cities with right-column agencies.",
            "Not a full document-to-Markdown parser out of the box — more DIY assembly.",
            "Multi-column tables and dense government forms are a weak point.",
        ],
    },
}


def comparison_table(rows: list[dict]) -> str:
    body = []
    for row in sorted(rows, key=lambda item: item["strict"], reverse=True):
        body.append(
            f"<tr><td><strong>{row['name']}</strong></td>"
            f"<td>{row['strict']:.1f}%</td><td>{row['phone']:.1f}%</td>"
            f"<td>{row['status']}</td></tr>"
        )
    return (
        "<table><thead><tr><th>Framework</th><th>Strict Pairing</th><th>Phone Accuracy</th><th>Local Run</th></tr></thead>"
        f"<tbody>{''.join(body)}</tbody></table>"
    )


def pros_cons_section() -> str:
    chunks = []
    for name, content in PROS_CONS.items():
        pros = "".join(f"<li>{item}</li>" for item in content["pros"])
        cons = "".join(f"<li>{item}</li>" for item in content["cons"])
        diagram = ARCHITECTURES[name]
        chunks.append(
            f"""
            <section class="framework-card">
              <h2>{name}</h2>
              <div class="diagram">{diagram}</div>
              <div class="pros-cons">
                <div class="pros"><h3>Pros</h3><ul>{pros}</ul></div>
                <div class="cons"><h3>Cons</h3><ul>{cons}</ul></div>
              </div>
            </section>
            """
        )
    return "\n".join(chunks)


def build_html(data: dict) -> str:
    today = date.today().strftime("%B %d, %Y")
    rows = framework_rows(data)
    ranked = sorted(rows, key=lambda item: (item["strict"], item["phone"]), reverse=True)
    winner = ranked[0]
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <title>OCR Framework Evaluation Report</title>
  <style>
    @page {{ size: A4; margin: 18mm; }}
    body {{
      font-family: "Segoe UI", Arial, sans-serif;
      color: #1f2937;
      line-height: 1.55;
      max-width: 920px;
      margin: 0 auto;
      padding: 24px;
      background: #fff;
    }}
    h1, h2, h3 {{ color: #0f2744; }}
    h1 {{ font-size: 30px; margin-bottom: 8px; }}
    .subtitle {{ color: #4b5563; font-size: 15px; margin-bottom: 24px; }}
    .hero {{
      background: linear-gradient(135deg, #eff6ff, #ecfeff);
      border: 1px solid #bfdbfe;
      border-radius: 14px;
      padding: 24px;
      margin-bottom: 28px;
    }}
    .hero-grid {{
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 14px;
      margin-top: 16px;
    }}
    .metric {{
      background: #fff;
      border-radius: 10px;
      padding: 14px;
      text-align: center;
      border: 1px solid #dbeafe;
    }}
    .metric .value {{ font-size: 24px; font-weight: 800; color: #1d4ed8; }}
    .metric .label {{ font-size: 12px; color: #6b7280; }}
    table {{
      width: 100%;
      border-collapse: collapse;
      margin: 16px 0 24px;
      font-size: 13px;
    }}
    th, td {{
      border: 1px solid #d1d5db;
      padding: 10px 12px;
      text-align: left;
    }}
    th {{ background: #f3f4f6; }}
    .framework-card {{
      page-break-inside: avoid;
      margin: 28px 0;
      padding-top: 8px;
      border-top: 2px solid #e5e7eb;
    }}
    .diagram {{
      background: #f9fafb;
      border: 1px solid #e5e7eb;
      border-radius: 12px;
      padding: 12px;
      margin: 12px 0 16px;
    }}
    .pros-cons {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
    }}
    .pros, .cons {{
      border-radius: 10px;
      padding: 14px 16px;
    }}
    .pros {{ background: #ecfdf5; border: 1px solid #a7f3d0; }}
    .cons {{ background: #fef2f2; border: 1px solid #fecaca; }}
    .pros h3 {{ color: #047857; margin-top: 0; }}
    .cons h3 {{ color: #b91c1c; margin-top: 0; }}
    ul {{ margin: 8px 0 0 18px; padding: 0; }}
    li {{ margin-bottom: 6px; }}
    .callout {{
      background: #fffbeb;
      border-left: 4px solid #f59e0b;
      padding: 14px 16px;
      margin: 18px 0;
      border-radius: 0 8px 8px 0;
    }}
    .ranking {{
      display: grid;
      gap: 10px;
      margin-top: 12px;
    }}
    .rank-item {{
      display: flex;
      justify-content: space-between;
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 8px;
      padding: 10px 14px;
      font-size: 14px;
    }}
    .page-break {{ page-break-before: always; }}
    footer {{ margin-top: 36px; font-size: 11px; color: #6b7280; }}
  </style>
</head>
<body>
  <h1>Enterprise OCR &amp; Document Intelligence Evaluation</h1>
  <p class="subtitle">Updated report with live local runs for Docling and Marker &bull; {today}</p>

  <section class="hero">
    <h2 style="margin-top:0">Executive Summary</h2>
    <p>
      We tested five open-source, self-hosted document intelligence frameworks on
      <strong>emergency_hotlines.pdf</strong> — a real multi-column government document with
      <strong>43 ground-truth phone/email rows</strong> across tables, headers, and footers.
    </p>
    <p>
      <strong>Overall winner: {winner['name']}</strong> — highest strict entity+phone pairing
      ({winner['strict']:.1f}%) and {winner['phone']:.1f}% phone accuracy. Docling and Marker
      were both run locally in this update; Docling extracted all phone numbers but struggled with
      table structure, while Marker delivered the second-best pairing quality.
    </p>
    <div class="hero-grid">
      <div class="metric"><div class="value">{winner['strict']:.1f}%</div><div class="label">Best Strict Pairing</div></div>
      <div class="metric"><div class="value">{max(r['phone'] for r in rows):.1f}%</div><div class="label">Best Phone Accuracy</div></div>
      <div class="metric"><div class="value">5</div><div class="label">Frameworks Tested</div></div>
    </div>
  </section>

  <section>
    <h2>What We Measured (In Plain Language)</h2>
    <ul>
      <li><strong>Phone Accuracy</strong> — Did the framework find the correct hotline number anywhere in the output?</li>
      <li><strong>Strict Pairing</strong> — Did the correct number stay linked to the correct agency/city name? This is what matters for automated databases.</li>
      <li><strong>Structure Preservation</strong> — Were tables, columns, headers, and footers kept in logical order?</li>
    </ul>
    <div class="callout">
      <strong>Key insight:</strong> Several tools find almost all numbers but fail to keep them in the right table cell.
      That looks fine to a human reader but breaks downstream automation.
    </div>
  </section>

  <section>
    <h2>Local Benchmark Results (emergency_hotlines.pdf)</h2>
    {comparison_table(rows)}
    <p>
      Published reference — OmniDocBench v1.6 overall edit scores: MinerU2.5-Pro 95.75,
      MinerU-Pipeline 86.47, Marker 78.44. Our local test is smaller but stresses real-world
      table + multi-column alignment.
    </p>
  </section>

  <section>
    <h2>Side-by-Side Comparison</h2>
    <table>
      <thead>
        <tr>
          <th>Capability</th>
          <th>MinerU</th><th>Docling</th><th>Marker</th><th>PaddleOCR</th><th>Surya</th>
        </tr>
      </thead>
      <tbody>
        <tr><td>Digital PDF text</td><td>Excellent</td><td>Excellent</td><td>Excellent</td><td>Excellent</td><td>Good</td></tr>
        <tr><td>Scanned PDF / Image</td><td>Excellent</td><td>Good</td><td>Good</td><td>Excellent</td><td>Good</td></tr>
        <tr><td>Table structure</td><td>Excellent</td><td>Good*</td><td>Good</td><td>Fair</td><td>Fair</td></tr>
        <tr><td>Multi-column layout</td><td>Excellent</td><td>Fair</td><td>Good</td><td>Fair</td><td>Poor</td></tr>
        <tr><td>Markdown export</td><td>Yes</td><td>Yes</td><td>Yes</td><td>Yes</td><td>DIY</td></tr>
        <tr><td>JSON structure</td><td>Rich</td><td>Rich</td><td>Basic</td><td>Rich</td><td>Blocks</td></tr>
        <tr><td>Enterprise API</td><td>mineru-api</td><td>docling-serve</td><td>marker_server</td><td>MCP/FastDeploy</td><td>Python lib</td></tr>
        <tr><td>License</td><td>AGPL</td><td>MIT</td><td>GPL/Commercial</td><td>Apache 2.0</td><td>GPL/Commercial</td></tr>
        <tr><td>Local run status</td><td>Completed</td><td>Completed</td><td>Completed</td><td>Completed</td><td>Completed</td></tr>
      </tbody>
    </table>
    <p><em>*Docling table score improves with the TableFormer ACCURATE preset; default CLI was used here.</em></p>
  </section>

  <section>
    <h2>Final Ranking (This Benchmark)</h2>
    <div class="ranking">
      {"".join(f'<div class="rank-item"><span>#{i+1} {row["name"]}</span><strong>{row["strict"]:.1f}% strict / {row["phone"]:.1f}% phone</strong></div>' for i, row in enumerate(sorted(rows, key=lambda r: (r['strict'], r['phone']), reverse=True)))}
    </div>
  </section>

  <section class="page-break">
    <h2>Framework Deep Dive: Architecture, Pros &amp; Cons</h2>
    <p>Each section below shows how the tool works internally, then lists clear advantages and limitations.</p>
  </section>

  {pros_cons_section()}

  <section class="page-break">
    <h2>Recommendations</h2>
    <table>
      <thead><tr><th>Use Case</th><th>Recommended Framework</th><th>Why</th></tr></thead>
      <tbody>
        <tr><td>Best overall document parsing</td><td><strong>MinerU 2.5</strong></td><td>Highest strict pairing and phone accuracy on this test and OmniDocBench.</td></tr>
        <tr><td>Enterprise integration &amp; MIT license</td><td><strong>IBM Docling</strong></td><td>docling-serve, MCP, RAG chunkers; configure TableFormer for dense tables.</td></tr>
        <tr><td>Fast local Markdown conversion</td><td><strong>Marker</strong></td><td>23s CPU run, strong table extraction for LGU hotlines.</td></tr>
        <tr><td>Multilingual OCR at scale</td><td><strong>PaddleOCR</strong></td><td>Broad language support and deployment options; use native PDF for digital docs.</td></tr>
        <tr><td>Custom OCR pipeline building</td><td><strong>Surya</strong></td><td>Best when you need bbox-level control and will build your own assembly logic.</td></tr>
      </tbody>
    </table>
  </section>

  <footer>
    Report generated {today}. Benchmark artifacts: reports/benchmark/.
    Framework sources: opendatalab/MinerU, docling-project/docling, datalab-to/marker,
    datalab-to/surya, PaddlePaddle/PaddleOCR.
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


def main() -> None:
    data = load_results()
    html = build_html(data)
    HTML_OUT.write_text(html, encoding="utf-8")
    html_to_pdf(HTML_OUT, PDF_OUT)
    print(f"HTML report: {HTML_OUT}")
    print(f"PDF report:  {PDF_OUT}")


if __name__ == "__main__":
    main()
