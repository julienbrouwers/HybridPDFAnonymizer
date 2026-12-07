# Experimental Log - HybridPDFAnonymizer

## 2026-12-07 - Campaign 1: Initial 5-Invoice Experiment
- Tested 4 anonymized PDFs (`FA000101`..`FA000104`) + 1 two-page marketplace invoice.
- Result: 62/62 expected entities masked, 100% roundtrip, `ollama ps` `31%/69% CPU/GPU`.

## 2026-12-07 - Campaign 2: Full QA Suite (30 Synthetic PDFs + 50 Adversarial + 10x Benchmarks)
- Generated 30 synthetic PDFs (33 pages, 358 expected entities) and 50 adversarial scenarios.
- Synthetic Hybrid: Recall 0.9916, Precision 1.0, F1 0.9958, Roundtrip 30/30.
- Adversarial Hybrid: Recall 0.9469, Precision 0.9899, F1 0.9679, Roundtrip 49/50 (scanned PDF failed as expected without OCR).
- Uncovered 4 concrete gaps: scanned PDFs (no OCR), international phone regexes (+44/+32/+49), whitespace/linebreak normalization before substring match, and person-like product names causing 2 false positives.
