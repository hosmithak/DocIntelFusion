"""Figure / architecture diagram detection tests."""

from __future__ import annotations

from pathlib import Path

from docintel_fusion.models.layout.figure_detect import detect_embedded_figures
from docintel_fusion.pipelines.main_pipeline import FusionPipeline

SFTP_PDF = Path("/home/hosmitha.kummari/Downloads/test files/SFTP Approach Biometric.pdf")


def test_sftp_architecture_diagram_detected() -> None:
    if not SFTP_PDF.is_file():
        return
    regions = detect_embedded_figures(str(SFTP_PDF), 1)
    assert regions, "expected embedded diagram on page 2"
    assert "Architecture" in regions[0].text

    ctx = FusionPipeline.default().run(str(SFTP_PDF), output_dir="/tmp/dif_sftp_fig")
    figures = ctx.artifacts.get("figures", [])
    assert len(figures) == 1
    fig = figures[0]
    assert fig["figure_type"] == "architecture_diagram"
    assert fig.get("image_base64")
    assert "Sample" in fig["caption"] or "Architecture" in fig["caption"]
    flow = fig.get("flow") or {}
    labels = [n["label"] for n in flow.get("nodes", [])]
    assert any("Source" in l for l in labels), f"expected Source node, got {labels}"
    assert any("SFTP" in l for l in labels), f"expected SFTP node, got {labels}"
    assert any("Darwinbox" in l for l in labels), f"expected Darwinbox node, got {labels}"
    assert len(labels) <= 4, f"too many duplicate nodes: {labels}"
    edges = flow.get("edges", [])
    assert edges, "expected flow edges"
    assert any("pushed" in e.get("label", "").lower() for e in edges)
