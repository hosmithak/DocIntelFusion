"""Stack mode identification and validation tests."""

from __future__ import annotations

from pathlib import Path

from docintel_fusion.backends.fusion_stack import FusionStackOrchestrator

SFTP = Path("/home/hosmitha.kummari/Downloads/test files/SFTP Approach Biometric.pdf")
NPC = Path("/home/hosmitha.kummari/Downloads/all tests/NPC-Form2.pdf")


def test_sftp_digital_identification() -> None:
    if not SFTP.is_file():
        return
    ctx = FusionStackOrchestrator().run(str(SFTP), output_dir="/tmp/stack_id_sftp")
    probe = ctx.artifacts.get("document_probe", {})
    assert probe.get("content_origin") == "digital_text"
    assert probe.get("pages_digital", 0) == 2
    assert probe.get("pages_scanned", 0) == 0
    assert probe.get("document_type") in {"prose", "prose_with_tables"}
    assert ctx.input.page_count == 2
    assert len(ctx.validations) > 0


def test_sftp_validations_include_ips() -> None:
    if not SFTP.is_file():
        return
    ctx = FusionStackOrchestrator().run(str(SFTP), output_dir="/tmp/stack_val_sftp")
    ips = [v for v in ctx.validations if v.entity_type == "ip_address"]
    assert len(ips) >= 5


def test_scanned_pdf_classified_as_ocr() -> None:
    """Scanned forms must route to MinerU — verify classify without full hybrid run."""
    if not NPC.is_file():
        return
    from docintel_fusion.backends.mineru import MinerUBackend

    if not MinerUBackend().available():
        return
    assert MinerUBackend().classify(NPC) == "ocr"
