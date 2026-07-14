"""Tests for in-process framework stack backends."""

from __future__ import annotations

from docintel_fusion.backends.availability import all_framework_status, framework_available
from docintel_fusion.backends.fusion_stack import FusionStackOrchestrator
from docintel_fusion.backends.mineru import MinerUBackend


def test_framework_packages_checked() -> None:
    status = all_framework_status()
    assert isinstance(status, dict)
    for name in ("docling", "marker", "mineru", "paddleocr", "surya"):
        assert name in status
        assert isinstance(status[name], bool)


def test_backends_use_imports_not_subprocess() -> None:
    from docintel_fusion.backends import docling, marker, mineru, paddleocr, surya

    for mod in (docling, marker, mineru, paddleocr, surya):
        source = open(mod.__file__).read()
        assert "run_venv_script" not in source
        assert "FRAMEWORK_ROOTS" not in source


def test_mineru_classify_sap() -> None:
    from pathlib import Path

    sap = Path("/home/hosmitha.kummari/Downloads/test files/SAP Integration Approach_Darwinbox.pdf")
    if not sap.is_file() or not MinerUBackend().available():
        return
    assert MinerUBackend().classify(sap) == "txt"


def test_stack_orchestrator_status() -> None:
    stack = FusionStackOrchestrator()
    status = stack.status()
    assert "mineru" in status
    assert "docling" in status
