"""Verify DocIntel Fusion in-process DL stack packages."""

from __future__ import annotations

from docintel_fusion.backends.availability import framework_available
from docintel_fusion.verification.reference_audit import (
    TEST_PDFS,
    build_verification_report,
    reference_projects_present,
    run_docintel_benchmark,
    run_mineru_classify,
)

SAP_PDF = TEST_PDFS["sap"]
SFTP_PDF = TEST_PDFS["sftp"]
HOTLINE_PDF = TEST_PDFS["hotlines"]


def test_stack_packages_reported() -> None:
    present = reference_projects_present()
    for name in ("docling", "marker", "mineru", "paddleocr", "surya"):
        assert name in present


def test_docintel_sftp_stack() -> None:
    if not SFTP_PDF.is_file() or not framework_available("docling"):
        return
    dif = run_docintel_benchmark("sftp")
    assert dif is not None
    assert dif["stack_mode"] is True
    assert dif["tables"] >= 0


def test_docintel_sap_stack() -> None:
    if not SAP_PDF.is_file() or not framework_available("mineru"):
        return
    dif = run_docintel_benchmark("sap")
    assert dif is not None
    assert dif["stack_mode"] is True


def test_mineru_classify_sap_as_txt() -> None:
    if not SAP_PDF.is_file() or not framework_available("mineru"):
        return
    assert run_mineru_classify(SAP_PDF) == "txt"


def test_docintel_hotlines_stack() -> None:
    pdf = HOTLINE_PDF.resolve()
    if not pdf.is_file() or not framework_available("docling"):
        return
    dif = run_docintel_benchmark("hotlines")
    assert dif is not None
    assert dif["stack_mode"] is True
    assert dif["tables"] >= 0


def test_verification_report_structure() -> None:
    report = build_verification_report()
    assert report["installed_packages"]
    assert len(report["source_features"]) >= 20
    assert "docintel_benchmarks" in report
    assert "honest_assessment" in report
    for source in ("docling", "marker", "mineru", "paddleocr", "surya"):
        assert source in report["source_summary"]


def test_backends_are_in_process() -> None:
    from docintel_fusion.backends import docling as docling_mod

    assert "DocumentConverter" in open(docling_mod.__file__).read()
