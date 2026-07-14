"""Column-split layout tests."""

from __future__ import annotations

from pathlib import Path

from docintel_fusion.models.layout.column_split import extract_column_lines

BENCHMARK_PDF = Path(__file__).resolve().parents[2] / ".." / "reports" / "benchmark" / "emergency_hotlines.pdf"


def test_column_split_detects_three_columns() -> None:
    pdf = BENCHMARK_PDF.resolve()
    if not pdf.is_file():
        return

    lines, bounds = extract_column_lines(str(pdf), 0)
    assert bounds.column_count == 3
    assert len(bounds.bounds) == 4

    col0_pairs = [(l.entity, l.value) for l in lines if l.column == 0 and l.value]
    assert ("Caloocan", "(02) 888 25664") in col0_pairs
    assert ("Makati", "168") in col0_pairs


def test_no_merged_column_text_in_col0() -> None:
    pdf = BENCHMARK_PDF.resolve()
    if not pdf.is_file():
        return

    lines, _ = extract_column_lines(str(pdf), 0)
    for line in lines:
        if line.column == 0:
            assert "National Agencies" not in line.text
            assert "Private Sector" not in line.text
            assert "DOST PAGASA" not in line.text
