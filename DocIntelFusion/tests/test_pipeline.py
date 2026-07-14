"""Integration test for pipeline planning."""

from __future__ import annotations

from pathlib import Path

from docintel_fusion.pipelines.main_pipeline import FusionPipeline

BENCHMARK_PDF = Path(__file__).resolve().parents[2] / ".." / "reports" / "benchmark" / "emergency_hotlines.pdf"


def test_plan_benchmark_pdf() -> None:
    pdf = BENCHMARK_PDF.resolve()
    if not pdf.is_file():
        return  # skip if benchmark file not present

    pipeline = FusionPipeline.default()
    plan = pipeline.plan(str(pdf))

    assert plan.classification.document_type.value == "digital_pdf"
    assert plan.route.skip_ocr is True
    assert "table_structure" in plan.route.enabled_stages
    assert plan.route.enable_table_ensemble is True
