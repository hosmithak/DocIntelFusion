"""Layout type detection tests."""

from __future__ import annotations

from pathlib import Path

from docintel_fusion.models.layout.layout_analyzer import analyze_pdf

BENCHMARK_PDF = Path(__file__).resolve().parents[2] / ".." / "reports" / "benchmark" / "emergency_hotlines.pdf"


def test_hotlines_detected_as_tabular() -> None:
    pdf = BENCHMARK_PDF.resolve()
    if not pdf.is_file():
        return
    result = analyze_pdf(str(pdf))
    assert result["layout_type"] == "tabular"
    assert result["use_column_split"] is True


def test_prose_document_not_tabular() -> None:
    """Synthetic prose-like words should not trigger tabular mode."""
    from docintel_fusion.models.layout.layout_analyzer import analyze_page_words

    words = []
    y = 100
    for para in [
        "Control and Prevention of Conflict of Interest Policy",
        "To ensure equitable treatment of all shareholders, the Company will conduct its business with honesty and transparency.",
        "The Company will not permit any of its directors or shareholders to engage in any business that competes with the Company.",
    ]:
        x = 72
        for w in para.split():
            words.append({"text": w, "x0": x, "x1": x + 40, "top": y, "bottom": y + 10})
            x += 45
        y += 20

    analysis = analyze_page_words(words, 0, 612.0)
    assert analysis.layout_type == "prose"
    assert analysis.use_column_split is False
