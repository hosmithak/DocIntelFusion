# OCR Framework Evaluation Reports

## Latest PDF (updated with local Docling & Marker runs)

**File:** [`OCR_Framework_Evaluation_Report.pdf`](./OCR_Framework_Evaluation_Report.pdf)  
**HTML source:** [`evaluation_report.html`](./evaluation_report.html)  
**Model appendix:** [`model_appendix.html`](./model_appendix.html) (appended after page 9)

Includes:
- Executive summary in plain language
- Updated local benchmark on `emergency_hotlines.pdf` (43 rows)
- SVG architecture diagrams for all 5 frameworks
- Side-by-side comparison tables
- **Clear Pros and Cons** per framework
- Final ranking and use-case recommendations
- **Appendix (pages 10+):** exact DL/VLM/LLM model name per task per framework
- **Synthesis (final section):** DocIntel Fusion — best-of-all-frameworks proposed model

## Benchmark Results Summary

| Framework | Strict Pairing | Phone Accuracy | Local Run |
|---|---:|---:|---|
| MinerU 2.5 Hybrid (Medium) | **90.7%** | **100%** | Completed |
| Marker (local CPU) | 60.5% | 100% | Completed |
| IBM Docling (local CLI) | 16.3% | 100% | Completed |
| PaddleOCR PP-StructureV3 | 11.6% | 97.7% | Completed |
| Surya Document OCR 2 | 14.0% | 48.8% | Completed |

Full machine-readable results: [`benchmark/results.json`](./benchmark/results.json)

## Regenerate everything

```bash
# 1. Re-run Docling (from docling project)
cd /home/hosmitha.kummari/Downloads/OCR/docling
uv run docling convert ../reports/benchmark/emergency_hotlines.pdf \
  --to md --to json --to html \
  --output ../reports/benchmark/docling

# 2. Re-run Marker (use python -m because venv shebang may be stale)
cd /home/hosmitha.kummari/Downloads/OCR/marker
TORCH_DEVICE=cpu .venv/bin/python3.12 -c "
import sys
sys.argv = ['convert_single', '../reports/benchmark/emergency_hotlines.pdf',
  '--output_dir', '../reports/benchmark/marker', '--output_format', 'markdown']
from marker.scripts.convert_single import convert_single_cli
convert_single_cli()
"

# 3. Evaluate all frameworks against ground truth
python3 /home/hosmitha.kummari/Downloads/OCR/reports/benchmark/evaluate_all.py

# 4. Generate HTML + PDF report
python3 /home/hosmitha.kummari/Downloads/OCR/reports/generate_evaluation_report.py

# 5. Append model/architecture details (keeps first 9 pages unchanged)
python3 /home/hosmitha.kummari/Downloads/OCR/reports/append_model_details.py

# 6. Append synthesized DocIntel Fusion model proposal
python3 /home/hosmitha.kummari/Downloads/OCR/reports/append_synthesized_model.py
```

## Artifacts

```
reports/
├── OCR_Framework_Evaluation_Report.pdf   # Final report
├── evaluation_report.html              # HTML source
├── generate_evaluation_report.py       # PDF generator (Playwright)
├── benchmark/
│   ├── emergency_hotlines.pdf          # Test document
│   ├── results.json                    # Combined scores
│   ├── docling/                        # Docling local output
│   └── marker/emergency_hotlines/      # Marker local output
```
