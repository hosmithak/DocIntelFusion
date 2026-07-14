"""End-to-end pipeline tests."""

from __future__ import annotations

from pathlib import Path

from docintel_fusion.pipelines.main_pipeline import FusionPipeline

BENCHMARK_PDF = Path(__file__).resolve().parents[2] / ".." / "reports" / "benchmark" / "emergency_hotlines.pdf"


def test_convert_benchmark_pdf(tmp_path: Path) -> None:
    pdf = BENCHMARK_PDF.resolve()
    if not pdf.is_file():
        return

    pipeline = FusionPipeline.default()
    context = pipeline.run(str(pdf), output_dir=tmp_path)

    assert context.route is not None
    assert context.route.skip_ocr is True
    assert len(context.pages) >= 1
    assert len(context.tables) >= 1 or len(context.blocks) >= 1
    exports = context.artifacts.get("export_paths", [])
    assert exports
    assert any(str(p).endswith(".json") for p in exports)
