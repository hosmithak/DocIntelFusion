#!/usr/bin/env python3
"""Evaluate Docling, Marker, PaddleOCR, and Surya outputs against ground truth."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
EVAL_DIR = ROOT / "MinerU" / "eval" / "emergency_hotlines"
sys.path.insert(0, str(EVAL_DIR))

from check_accuracy import (  # noqa: E402
    ExtractedRow,
    GroundTruthRow,
    VerificationReport,
    _parse_cso_text,
    _parse_private_sector_text,
    _parse_table_html,
    format_report_table,
    load_ground_truth,
)

BENCHMARK_DIR = Path(__file__).resolve().parent
GROUND_TRUTH = EVAL_DIR / "ground_truth.json"


def _markdown_tables_to_html(markdown: str) -> str:
    tables: List[str] = []
    lines = markdown.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index].strip()
        if line.startswith("|") and line.endswith("|"):
            block: List[str] = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                block.append(lines[index].strip())
                index += 1
            if len(block) >= 2:
                tables.append(_md_block_to_html(block))
            continue
        index += 1
    return "\n".join(tables)


def _md_block_to_html(block: Sequence[str]) -> str:
    rows: List[List[str]] = []
    for row_index, row in enumerate(block):
        if row_index == 1 and re.match(r"^\|[\s\-:|]+\|$", row):
            continue
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        rows.append(cells)
    html_rows = []
    for row in rows:
        tag = "th" if len(html_rows) == 0 else "td"
        html_rows.append(
            "<tr>"
            + "".join(f"<{tag}>{BeautifulSoup(cell, 'html.parser').get_text(' ', strip=True)}</{tag}>" for cell in row)
            + "</tr>"
        )
    return "<table><tbody>" + "".join(html_rows) + "</tbody></table>"


def _parse_markdown_document(markdown: str) -> Tuple[List[ExtractedRow], str]:
    rows: List[ExtractedRow] = []
    html_tables = _markdown_tables_to_html(markdown)
    if html_tables:
        rows.extend(_parse_table_html(html_tables, source="table"))
    text = BeautifulSoup(markdown, "html.parser").get_text("\n", strip=True)
    if "private sector" in text.lower() or "manila electric" in text.lower():
        rows.extend(_parse_private_sector_text(text))
    if "central security office" in text.lower() or "viber" in text.lower():
        rows.extend(_parse_cso_text(text))
    return rows, text


def _parse_html_document(html: str) -> Tuple[List[ExtractedRow], str]:
    soup = BeautifulSoup(html, "html.parser")
    rows: List[ExtractedRow] = []
    for table in soup.find_all("table"):
        rows.extend(_parse_table_html(str(table), source="table"))
    text = soup.get_text("\n", strip=True)
    if "private sector" in text.lower() or "manila electric" in text.lower():
        rows.extend(_parse_private_sector_text(text))
    if "central security office" in text.lower() or "viber" in text.lower():
        rows.extend(_parse_cso_text(text))
    return rows, text


def parse_document(path: Path) -> Tuple[List[ExtractedRow], str, Dict[str, bool]]:
    suffix = path.suffix.lower()
    raw = path.read_text(encoding="utf-8")
    structure = {
        "header_detected": "confidential" in raw.lower(),
        "footer_detected": "confidential data" in raw.lower(),
        "table_blocks": raw.lower().count("<table") + raw.count("|---"),
        "text_blocks": 1,
    }
    if suffix in {".html", ".htm"}:
        rows, text = _parse_html_document(raw)
    elif suffix == ".md":
        rows, text = _parse_markdown_document(raw)
    else:
        raise ValueError(f"Unsupported document type: {path}")
    return rows, text, structure


def verify_document_output(
    ground_truth: Sequence[GroundTruthRow],
    extracted_rows: Sequence[ExtractedRow],
    full_text: str,
    structure_checks: Dict[str, bool],
    *,
    entity_threshold: float = 0.82,
    pair_threshold: float = 0.78,
) -> VerificationReport:
    from check_accuracy import (  # noqa: E402
        RowStatus,
        RowVerification,
        _find_best_extracted_row,
        _number_in_full_text,
        entity_found_in_text,
        phone_matches,
    )

    report = VerificationReport(
        extracted_rows=list(extracted_rows),
        full_text=full_text,
        structure_checks=structure_checks,
    )

    for gt_row in ground_truth:
        entity_found, entity_score = entity_found_in_text(gt_row.entity, full_text, entity_threshold)
        number_in_text = _number_in_full_text(gt_row.actual, full_text)
        best_row, pair_score = _find_best_extracted_row(gt_row, extracted_rows)
        predicted = best_row.number if best_row and pair_score >= pair_threshold else None
        predicted_entity = best_row.entity if best_row and pair_score >= pair_threshold else None
        entity_exact = bool(
            predicted_entity
            and _normalize_text(predicted_entity) == _normalize_text(gt_row.entity)
        )

        status: RowStatus
        notes = ""
        phone_ok = bool(predicted and phone_matches(gt_row.actual, predicted))
        if not phone_ok and number_in_text:
            phone_ok = True
            predicted = gt_row.actual

        if phone_ok and entity_exact:
            status = "match"
        elif phone_ok:
            status = "phone_match_entity_issue"
            if predicted_entity and entity_score < 1.0:
                notes = f"Phone correct but entity parsed as {predicted_entity!r}"
            elif entity_score < 1.0:
                notes = "Phone correct but entity label truncated or missing in output"
            else:
                notes = "Phone correct but entity pairing differs from ground truth"
        elif predicted and not phone_matches(gt_row.actual, predicted):
            status = "wrong_number"
            notes = f"Parsed {best_row.entity!r} -> {predicted!r}" if best_row else ""
        elif entity_found and not number_in_text:
            status = "number_missing"
            notes = "Entity label found but expected number missing"
        elif not entity_found and number_in_text:
            status = "entity_missing"
            notes = "Number found but entity label missing or truncated"
        else:
            status = "both_missing"
            notes = "Entity and number not found"

        report.rows.append(
            RowVerification(
                section=gt_row.section,
                entity=gt_row.entity,
                expected=gt_row.actual,
                predicted=predicted,
                predicted_entity=predicted_entity,
                status=status,
                entity_found=entity_found,
                entity_exact=entity_exact,
                number_found_in_text=number_in_text,
                entity_score=entity_score,
                notes=notes,
            )
        )

    return report


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())


def evaluate_framework(
    name: str,
    path: Path,
    ground_truth: Sequence[GroundTruthRow],
) -> Dict[str, Any]:
    extracted_rows, full_text, structure = parse_document(path)
    report = verify_document_output(ground_truth, extracted_rows, full_text, structure)
    payload = report.to_dict()
    payload["framework"] = name
    payload["source_file"] = str(path)
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate all OCR framework benchmark outputs.")
    parser.add_argument(
        "--output",
        type=Path,
        default=BENCHMARK_DIR / "results.json",
        help="Combined JSON results path.",
    )
    args = parser.parse_args()

    ground_truth = load_ground_truth(GROUND_TRUTH)
    frameworks = {
        "MinerU 2.5 Hybrid (Medium)": EVAL_DIR / "reports" / "report.json",
        "IBM Docling (local CLI)": BENCHMARK_DIR / "docling" / "emergency_hotlines.html",
        "Marker (local CPU)": BENCHMARK_DIR / "marker" / "emergency_hotlines" / "emergency_hotlines.md",
        "PaddleOCR PP-StructureV3": ROOT
        / "PaddleOCR"
        / "webapp"
        / "outputs"
        / "84e0e92368f7"
        / "structurev3"
        / "structure_emergency_hotlines_0.md",
        "PaddleOCR Native PDF": ROOT
        / "PaddleOCR"
        / "webapp"
        / "outputs"
        / "84e0e92368f7"
        / "pdf_native"
        / "emergency_hotlines_native.md",
        "Surya Document OCR 2": ROOT / "surya" / "tests" / "fixtures" / "emergency_hotlines_ocr.html",
    }

    combined: Dict[str, Any] = {
        "benchmark": "emergency_hotlines.pdf",
        "ground_truth_rows": len(ground_truth),
        "frameworks": {},
    }

    mineru_report = json.loads((frameworks["MinerU 2.5 Hybrid (Medium)"]).read_text(encoding="utf-8"))
    combined["frameworks"]["MinerU 2.5 Hybrid (Medium)"] = {
        "framework": "MinerU 2.5 Hybrid (Medium)",
        "source_file": str(frameworks["MinerU 2.5 Hybrid (Medium)"]),
        "summary": mineru_report["summary"],
        "config": "hybrid-engine medium, local",
        "run_status": "completed",
    }

    for name, path in frameworks.items():
        if name.startswith("MinerU"):
            continue
        if not path.is_file():
            combined["frameworks"][name] = {
                "framework": name,
                "source_file": str(path),
                "run_status": "missing",
                "error": "Output file not found",
            }
            print(f"[skip] {name}: missing {path}")
            continue
        print(f"\n=== {name} ===")
        payload = evaluate_framework(name, path, ground_truth)
        payload["run_status"] = "completed"
        combined["frameworks"][name] = {
            "framework": name,
            "source_file": str(path),
            "summary": payload["summary"],
            "run_status": "completed",
        }
        (BENCHMARK_DIR / f"{name.lower().replace(' ', '_').replace('(', '').replace(')', '')}_report.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(format_report_table(verify_document_output(
            ground_truth,
            [ExtractedRow(**{k: row[k] for k in ("section", "entity", "number", "source")}) for row in payload["extracted_rows"]],
            "\n".join(
                f"{row['section']} {row['entity']} {row['number']}"
                for row in payload.get("extracted_rows", [])
            ),
            payload["summary"]["structure_checks"],
        )))

    args.output.write_text(json.dumps(combined, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nCombined results written to: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
