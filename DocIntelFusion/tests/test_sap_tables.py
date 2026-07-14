"""SAP integration deck — single bordered mapping table, no diagram false positives."""

from __future__ import annotations

from pathlib import Path

from docintel_fusion.pipelines.main_pipeline import FusionPipeline

SAP_PDF = Path("/home/hosmitha.kummari/Downloads/test files/SAP Integration Approach_Darwinbox.pdf")


def test_sap_deck_single_mapping_table() -> None:
    if not SAP_PDF.is_file():
        return

    ctx = FusionPipeline.default().run(str(SAP_PDF), output_dir="/tmp/dif_sap_test")
    assert ctx.artifacts.get("layout_type") == "prose"
    assert len(ctx.tables) == 1, f"expected 1 table, got {len(ctx.tables)}"

    table = ctx.tables[0]
    assert table.page == 3, f"expected page 4 (index 3), got page {table.page + 1}"
    assert table.cols == 2
    assert table.rows >= 8

    headers = [c.text for c in table.cells if c.row == 0]
    joined = " ".join(headers).lower()
    assert "darwinbox" in joined
    assert "sap" in joined

    row_texts = [
        " ".join(c.text for c in sorted(table.cells, key=lambda x: (x.row, x.col)) if c.row == r).lower()
        for r in range(1, table.rows)
    ]
    assert any("employee addition" in t for t in row_texts)
    assert any("confirmation" in t for t in row_texts)
    assert any("deactivation" in t for t in row_texts)
