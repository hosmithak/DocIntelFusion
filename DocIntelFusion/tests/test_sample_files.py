"""Batch verification on all sample files in test files folder."""

from __future__ import annotations

from pathlib import Path

import pytest

from docintel_fusion.pipelines.main_pipeline import FusionPipeline

SAMPLE_DIR = Path("/home/hosmitha.kummari/Downloads/test files")
BENCHMARK_DIR = Path(__file__).resolve().parents[2] / ".." / "reports" / "benchmark"

# Files with known expected properties
KNOWN_EXPECTATIONS = {
    "SFTP Approach Biometric.pdf": {"min_tables": 1, "min_figures": 1, "layout": "prose"},
    "SAP Integration Approach_Darwinbox.pdf": {"min_tables": 1, "max_tables": 1, "layout": "prose"},
    "LMS_Deep Integration Framework.pdf": {"min_blocks": 50, "layout": "prose"},
    "emergency_hotlines.pdf": {"min_tables": 3, "layout": "tabular"},
}


def _sample_pdfs() -> list[Path]:
    pdfs = []
    if SAMPLE_DIR.is_dir():
        pdfs.extend(sorted(SAMPLE_DIR.glob("*.pdf")))
    hotline = BENCHMARK_DIR.resolve() / "emergency_hotlines.pdf"
    if hotline.is_file():
        pdfs.append(hotline)
    return pdfs


@pytest.fixture(scope="module")
def pipeline() -> FusionPipeline:
    return FusionPipeline.default()


@pytest.mark.parametrize("pdf_path", _sample_pdfs(), ids=lambda p: p.name[:40])
def test_sample_file_extracts_without_error(pipeline: FusionPipeline, pdf_path: Path) -> None:
    """Every sample PDF must complete the pipeline without crashing."""
    ctx = pipeline.run(str(pdf_path), output_dir=f"/tmp/dif_sample_{pdf_path.stem[:20]}")
    assert ctx.route is not None
    assert len(ctx.pages) >= 1
    assert ctx.blocks or ctx.tables, f"{pdf_path.name} produced no blocks or tables"
    assert ctx.artifacts.get("export_paths"), f"{pdf_path.name} produced no exports"


@pytest.mark.parametrize(
    "filename,expect",
    list(KNOWN_EXPECTATIONS.items()),
    ids=[k[:35] for k in KNOWN_EXPECTATIONS],
)
def test_known_sample_expectations(pipeline: FusionPipeline, filename: str, expect: dict) -> None:
    pdf = SAMPLE_DIR / filename
    if filename == "emergency_hotlines.pdf":
        pdf = BENCHMARK_DIR.resolve() / filename
    if not pdf.is_file():
        return

    ctx = pipeline.run(str(pdf), output_dir=f"/tmp/dif_expect_{pdf.stem[:15]}")
    if "min_tables" in expect:
        assert len(ctx.tables) >= expect["min_tables"]
    if "max_tables" in expect:
        assert len(ctx.tables) <= expect["max_tables"]
    if "min_figures" in expect:
        assert len(ctx.artifacts.get("figures", [])) >= expect["min_figures"]
    if "min_blocks" in expect:
        assert len(ctx.blocks) >= expect["min_blocks"]
    if "layout" in expect:
        assert ctx.artifacts.get("layout_type") == expect["layout"]
