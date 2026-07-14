"""Aligned grid table detection tests."""

from __future__ import annotations

from pathlib import Path

from docintel_fusion.models.tables.aligned_grid import extract_aligned_tables
from docintel_fusion.pipelines.main_pipeline import FusionPipeline

SFTP_PDF = Path("/home/hosmitha.kummari/Downloads/test files/SFTP Approach Biometric.pdf")
LMS_PDF = Path("/home/hosmitha.kummari/Downloads/test files/LMS_Deep Integration Framework.pdf")
HOTLINE_PDF = Path(__file__).resolve().parents[2] / ".." / "reports" / "benchmark" / "emergency_hotlines.pdf"


def test_sftp_embedded_csv_table() -> None:
    if not SFTP_PDF.is_file():
        return
    tables = extract_aligned_tables(str(SFTP_PDF), 0)
    assert tables, "expected aligned CSV table on page 1"
    table = tables[0]
    assert table.rows == 4
    assert table.cols == 4
    headers = [c.text for c in table.cells if c.row == 0]
    assert "employee_no" in headers
    assert "timestamp" in headers
    assert "direction" in headers
    assert "machineid" in headers


def test_sftp_pipeline_finds_table_lms_stays_prose() -> None:
    if not SFTP_PDF.is_file() or not LMS_PDF.is_file():
        return
    sftp = FusionPipeline.default().run(str(SFTP_PDF), output_dir="/tmp/dif_sftp_test")
    assert sftp.artifacts.get("layout_type") == "prose"
    assert len(sftp.tables) == 1
    hdr = [c.text for c in sftp.tables[0].cells if c.row == 0]
    assert "employee_no" in hdr

    lms = FusionPipeline.default().run(str(LMS_PDF), output_dir="/tmp/dif_lms_test")
    assert lms.artifacts.get("layout_type") == "prose"
    assert len(lms.tables) <= 2
    for table in lms.tables:
        hdr = [c.text for c in table.cells if c.row == 0]
        assert ">>" not in hdr


def test_hotline_still_tabular() -> None:
    pdf = HOTLINE_PDF.resolve()
    if not pdf.is_file():
        return
    ctx = FusionPipeline.default().run(str(pdf), output_dir="/tmp/dif_hot_test")
    assert ctx.artifacts.get("layout_type") == "tabular"
    assert len(ctx.tables) >= 3
