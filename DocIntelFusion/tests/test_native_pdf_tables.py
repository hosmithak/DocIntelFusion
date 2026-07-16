"""Tests for geometry-based PDF table helpers (no hardcoded document keywords)."""

from __future__ import annotations

from pathlib import Path

from docintel_fusion.backends.pdf_geometry import (
    is_valid_data_table,
    normalize_table_rows,
    split_merged_cell,
    split_multiline_merged_cell,
    standardize_table_rows,
    table_quality_score,
)
from docintel_fusion.backends.native_pdf import extract_native_pdf

BPI = Path(
    "/home/hosmitha.kummari/Downloads/1336087849692410044874b3_91428446_1763971076_2023 BPI Benefits Summary - AM-AVP.pdf"
)


def test_split_merged_value_cells() -> None:
    assert split_merged_cell("<1 75%") == ("<1", "75%")
    assert split_merged_cell("15-19 150%") == ("15-19", "150%")
    assert split_merged_cell("10 Php8,000") == ("10", "Php8,000")
    assert split_merged_cell("Death of Employee Php150,000") == ("Death of Employee", "Php150,000")
    assert split_multiline_merged_cell("Normal Spontaneous Vaginal\nPhp25,000\nDelivery") == (
        "Normal Spontaneous Vaginal Delivery",
        "Php25,000",
    )
    rows = normalize_table_rows([["Label", "Value"], ["<1 75%", ""], ["15-19 150%", None]])
    assert rows[1] == ["<1", "75%"]
    assert rows[2] == ["15-19", "150%"]
    repaired = standardize_table_rows([
        ["MBL", "Benefit Limit"],
        ["Normal Spontaneous Vaginal", ""],
        ["", "Php25,000"],
        ["Delivery", ""],
    ])
    assert repaired[1] == ["Normal Spontaneous Vaginal Delivery", "Php25,000"]


def test_rejects_fragmented_prose_as_table() -> None:
    rows = normalize_table_rows([
        ["BPI Re", "wards Philos", "ophy"],
        ["Provide c", "ompetitive and", "appropriate"],
        ["will be ab", "le to attract, reta", "in the best"],
    ])
    assert not is_valid_data_table(rows)


def test_rejects_bullet_layout_as_table() -> None:
    rows = normalize_table_rows([
        ["•", "Eligible upon reg", "ularization"],
        ["•", "Php 4,500 per year", ""],
    ])
    assert not is_valid_data_table(rows)


def test_blob_table_scores_low() -> None:
    rows = normalize_table_rows([["Title line one\nTitle line two\nSubtitle\nMore text"]])
    assert table_quality_score(rows) == 0


def test_two_column_table_from_bpi_fixture() -> None:
    if not BPI.is_file():
        return
    result = extract_native_pdf(BPI)
    assert result and result.success
    assert result.classify == "pdftext"
    assert result.raw.get("digital_pages", 0) >= 15

    page2 = [t for t in result.tables if t.get("page") == 1]
    assert not page2, "page 2 prose must not be classified as table"

    page3 = [t for t in result.tables if t.get("page") == 2]
    assert len(page3) == 2, f"page 3 should have Funeral + Service Awards tables, got {len(page3)}"
    for tbl in page3:
        rows = tbl["rows"]
        assert is_valid_data_table(rows)
        assert max(len(r) for r in rows) == 2
        data = rows[1:]
        value_rows = sum(
            1 for r in data
            if len(r) > 1 and ("Php" in r[1] or r[1].startswith("Php"))
        )
        assert value_rows >= 3

    assert len(result.tables) <= 12, f"too many tables detected: {len(result.tables)}"

    page6 = [t for t in result.tables if t.get("page") == 5]
    assert len(page6) == 2, f"page 6 should have MBL + ECU tables, got {len(page6)}"
    mbl = next(t for t in page6 if "mbl" in str(t["rows"][0]).lower())
    assert any("Management Trainees and Specialists" in str(r[0]) for r in mbl["rows"])
    assert all("Php" in r[1] for r in mbl["rows"][1:])

    page8 = [t for t in result.tables if t.get("page") == 7]
    assert len(page8) == 2, f"page 8 should have Room/Board + Maternity tables, got {len(page8)}"
    room = next(t for t in page8 if "room" in str(t["rows"][0]).lower())
    maternity = next(t for t in page8 if "benefit limit" in str(t["rows"][0]).lower())
    assert not any("caesarian" in str(r[0]).lower() for r in room["rows"])
    assert any("normal spontaneous vaginal delivery" in str(r[0]).lower() for r in maternity["rows"])

    page17 = [t for t in result.tables if t.get("page") == 16]
    assert page17
    best = max(page17, key=lambda t: table_quality_score(t.get("rows") or []))
    rows = best["rows"]
    assert len(rows) >= 5
    assert max(len(r) for r in rows) == 2
    data = rows[1:]
    pct_rows = sum(1 for r in data if len(r) > 1 and "%" in r[1])
    assert pct_rows >= 3


JSW_TRAVEL = Path("/home/hosmitha.kummari/Downloads/jsw_travel_policy.pdf")


def test_detects_multi_column_grid_tables() -> None:
    rows = normalize_table_rows([
        ["Policy Element", "Band I", "Band II", "Band III"],
        ["Mode of Travel", "Air Travel", "Economy class", "Economy class"],
        ["Train", "1st Class AC", "2nd Class AC", "3rd AC"],
    ])
    assert is_valid_data_table(rows)


def test_rejects_degraded_table_fragment() -> None:
    rows = normalize_table_rows([
        ["Travel", "Class AC 3rd Class AC"],
        ["City Type A ₹ 8,000 + GST", "₹ 7,500 + GST ₹ 5,500 + GST ₹ 4,000"],
    ])
    assert not is_valid_data_table(rows)


def test_rejects_mispaired_parallel_lists() -> None:
    rows = normalize_table_rows([
        ["Ahmedabad Territories*", "Vijayanagar"],
        ["Bangalore Cochin", "Nandyal"],
        ["Chennai Guwhati New Delhi", "Ratnagiri"],
        ["Indore (Including NCR region)", "Salboni"],
        ["Hyderabad Nagpur", "Salem"],
    ])
    assert not is_valid_data_table(rows)


def test_bpi_allowances_page3_side_headings() -> None:
    if not BPI.is_file():
        return
    result = extract_native_pdf(BPI)
    assert result and result.success
    page3 = [b for b in result.blocks if b.get("page") == 2]
    clothing = next(
        (b for b in page3 if b.get("block_type") == "side_heading" and b.get("text") == "Clothing Allowance"),
        None,
    )
    funeral = next(
        (b for b in page3 if b.get("block_type") == "side_heading" and b.get("text") == "Funeral Assistance"),
        None,
    )
    service = next(
        (b for b in page3 if b.get("block_type") == "side_heading" and b.get("text") == "Service Awards"),
        None,
    )
    meal = next(
        (b for b in page3 if b.get("block_type") == "side_heading" and "Meal and Transportation" in b.get("text", "")),
        None,
    )
    assert clothing and funeral and service and meal
    assert "Allowance" in meal["text"]


def test_bpi_healthcare_side_headings_separate_from_body() -> None:
    if not BPI.is_file():
        return
    result = extract_native_pdf(BPI)
    assert result and result.success
    page7 = [b for b in result.blocks if b.get("page") == 6]
    dental = next((b for b in page7 if b.get("block_type") == "side_heading" and b.get("text") == "Dental"), None)
    assert dental, "Dental must be a side heading, not merged with body text"
    dental_body = next((b for b in page7 if b.get("block_type") == "text" and "Coverage is via reimbursement" in b.get("text", "")), None)
    assert dental_body
    assert "Dental" not in dental_body["text"]
    vaccines = next((b for b in page7 if b.get("block_type") == "side_heading" and b.get("text") == "Vaccines"), None)
    assert vaccines


def test_jsw_travel_policy_tables() -> None:
    if not JSW_TRAVEL.is_file():
        return
    result = extract_native_pdf(JSW_TRAVEL)
    assert result and result.success
    assert len(result.tables) >= 3, f"expected policy grid tables, got {len(result.tables)}"
    page1 = [t for t in result.tables if t.get("page") == 0]
    assert len(page1) == 1, f"page 1 should have one main grid, got {len(page1)}"
    page5 = [t for t in result.tables if t.get("page") == 4]
    assert len(page5) == 1, f"page 5 should have one city classification table, got {len(page5)}"
    city_rows = page5[0]["rows"]
    assert max(len(r) for r in city_rows) == 3
    assert "city type a" in str(city_rows[0][0]).lower()
    assert "ahmedabad" in str(city_rows[1][0]).lower()
    meta = [t for t in result.tables if t.get("page") == 5 and max(len(r) for r in (t.get("rows") or [])) == 2]
    assert meta
    meta_rows = meta[0]["rows"]
    assert any("domestic travel policy" in str(r[1]).lower() for r in meta_rows)
    assert any(r[0].lower() == "objective" and "travel within india" in str(r[1]).lower() for r in meta_rows)
    wide = [t for t in result.tables if max(len(r) for r in (t.get("rows") or [])) >= 5]
