#!/usr/bin/env python3
"""Benchmark harness — compare DocIntel Fusion against ground truth."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[2]
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from docintel_fusion.pipelines.main_pipeline import FusionPipeline

GT_PATH = WORKSPACE / "MinerU" / "eval" / "emergency_hotlines" / "ground_truth.json"
PDF_PATH = WORKSPACE / "reports" / "benchmark" / "emergency_hotlines.pdf"

_PHONE = re.compile(
    r"(?:\+?\d[\d\s\-\(\)\./]{4,}\d)|(?:\b\d{3,5}\b)|(?:\b\d{3,4}-\d{3,4}\b)"
)


def normalize_phone(value: str) -> str:
    if "@" in value:
        return value.strip().lower()
    return re.sub(r"\D", "", value)


def phone_in_text(expected: str, text: str) -> bool:
    exp_digits = normalize_phone(expected)
    if not exp_digits:
        return False
    for match in _PHONE.finditer(text):
        pred_digits = normalize_phone(match.group(0))
        if exp_digits == pred_digits or exp_digits in pred_digits or pred_digits in exp_digits:
            return True
    return exp_digits in normalize_phone(text)


def run_benchmark() -> dict:
    if not GT_PATH.is_file() or not PDF_PATH.is_file():
        return {"error": "ground truth or PDF not found", "gt": str(GT_PATH), "pdf": str(PDF_PATH)}

    ground_truth = json.loads(GT_PATH.read_text(encoding="utf-8"))
    pipeline = FusionPipeline.default()
    context = pipeline.run(str(PDF_PATH), output_dir=str(ROOT / "benchmarks" / "output"))

    full_text = "\n".join(
        [b.text for b in context.blocks]
        + [cell.text for t in context.tables for cell in t.cells]
        + [p.native_text or "" for p in context.pages]
    )

    phone_hits = sum(1 for row in ground_truth if phone_in_text(row["actual"], full_text))
    total = len(ground_truth)

    result = {
        "framework": "DocIntel Fusion v0.1.0",
        "document": str(PDF_PATH),
        "total_rows": total,
        "phone_matches": phone_hits,
        "phone_accuracy_pct": round(100 * phone_hits / total, 1),
        "tables_recovered": len(context.tables),
        "blocks": len(context.blocks),
        "mode": context.route.mode.value if context.route else None,
        "validations_passed": sum(1 for v in context.validations if v.passed),
        "validations_total": len(context.validations),
    }

    out = ROOT / "benchmarks" / "results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    print(json.dumps(run_benchmark(), indent=2))
