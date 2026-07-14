#!/usr/bin/env python3
"""Example: convert a PDF through DocIntel Fusion."""

from pathlib import Path

from docintel_fusion.pipelines.main_pipeline import FusionPipeline

PDF = Path(__file__).resolve().parents[2] / ".." / "reports" / "benchmark" / "emergency_hotlines.pdf"
OUT = Path(__file__).resolve().parent / "output"


def main() -> None:
    pipeline = FusionPipeline.default()
    paths = pipeline.convert(str(PDF.resolve()), output_dir=OUT)
    print("Exported:")
    for path in paths:
        print(f"  {path}")


if __name__ == "__main__":
    main()
