# Audit Report - HybridPDFAnonymizer QA Campaign

- **Date**: 2026-12-07
- **Commit**: `39fa2e7`
- **Environment**: Python 3.14.0, Windows-11-10.0.26300-SP0, ollama version is 0.40.18, `qwen3.5:4b` (`num_ctx=4096`, `31%/69% CPU/GPU`)

## 1. Datasets
- **Synthetic PDFs**: 30 PDFs (33 pages), 358 expected entities, `0` invalid ground-truth docs.
- **Adversarial Scenarios**: 50 edge-case PDFs (including 1 scanned image-only PDF).

## 2. Detection Quality & Roundtrip
| Suite | Mode | PASS | PARTIAL | FAIL | Recall | Precision | F1 | Roundtrip |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 30 Synthetic | Deterministic | 15 | 15 | 0 | 0.7961 | 1.0 | 0.8865 | 30/30 |
| 30 Synthetic | Hybrid (`qwen3.5:4b`) | 28 | 2 | 0 | 0.9916 | 1.0 | 0.9958 | 30/30 |
| 50 Adversarial | Deterministic | 5 | 44 | 1 | 0.5072 | 1.0 | 0.6731 | 49/50 |
| 50 Adversarial | Hybrid (`qwen3.5:4b`) | 44 | 5 | 1 | 0.9469 | 0.9899 | 0.9679 | 49/50 |

## 3. Performance Benchmarks
- **Deterministic Python (10x)**: mean `3.52 ms`, P50 `2.58 ms`, P95 `11.14 ms`
- **Qwen 3.5 (4B) Cold Start**: `24422.57 ms` (`544` tokens)
- **Qwen 3.5 (4B) Warm (10x)**: mean `12258.05 ms`, P50 `12410.41 ms`, P95 `13216.61 ms`
- **Hybrid 50/50 (10x)**: mean `9013.94 ms`, P50 `8100.4 ms`, P95 `20744.71 ms`

## 4. Automated Tests
- `pytest -m "not llm"`: `13 passed, 1 deselected in 1.51s`
- `pytest -v`: `14 passed in 48.05s`
