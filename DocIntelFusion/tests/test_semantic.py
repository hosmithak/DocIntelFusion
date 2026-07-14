"""Semantic validation tests — avoid false positives on IPs and IDs."""

from __future__ import annotations

from docintel_fusion.core.types import Confidence, ExtractionBlock
from docintel_fusion.models.validation.semantic import SemanticValidator


def _block(text: str) -> ExtractionBlock:
    return ExtractionBlock(text=text, confidence=Confidence(value=0.9))


def test_ipv4_not_classified_as_phone() -> None:
    block = _block("Whitelist IP 13.126.242.88 and 66.159.204.113 for SFTP access.")
    results = SemanticValidator().validate_block(block)
    types = {r.entity_type for r in results}
    assert "ip_address" in types
    assert "phone" not in types


def test_employee_id_not_classified_as_phone() -> None:
    block = _block("employee_no 66714 timestamp 06-04-2022")
    results = SemanticValidator().validate_block(block)
    assert not any(r.entity_type == "phone" for r in results)


def test_filename_timestamp_not_phone() -> None:
    block = _block("Darwinbox_Attendance-2022-10-10-09 uploaded between 9-10 am.")
    results = SemanticValidator().validate_block(block)
    assert any(r.entity_type == "filename" for r in results)
    assert not any(r.entity_type == "phone" for r in results)
