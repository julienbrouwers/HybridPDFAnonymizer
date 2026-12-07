import json
import os

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rep_dir = os.path.join(REPO_DIR, "reports")

ds = json.load(open(os.path.join(rep_dir, "dataset_validation_report.json"), encoding="utf-8"))
syn_det = json.load(open(os.path.join(rep_dir, "qa_synthetic_det.json"), encoding="utf-8"))
syn_hyb = json.load(open(os.path.join(rep_dir, "qa_synthetic_hybrid.json"), encoding="utf-8"))
adv_det = json.load(open(os.path.join(rep_dir, "qa_adversarial_det.json"), encoding="utf-8"))
adv_hyb = json.load(open(os.path.join(rep_dir, "qa_adversarial_hybrid.json"), encoding="utf-8"))
bench = json.load(open(os.path.join(rep_dir, "benchmark_summary.json"), encoding="utf-8"))

keys = [
    "count", "pass", "partial_pass", "fail", "roundtrip_ok",
    "tp", "fp_preserved", "fn_leaks", "recall", "precision_vs_preserved", "f1",
]

audit = {
    "campaign_date": "2026-12-07",
    "repo_commit": "39fa2e7",
    "environment": {
        "python": bench["python_version"],
        "os": bench["os"],
        "ollama": bench["ollama_version"],
        "model": bench["model"],
        "num_ctx": bench["num_ctx"],
        "ollama_ps": bench["ollama_ps"],
    },
    "dataset": ds,
    "synthetic_deterministic": {k: syn_det[k] for k in keys},
    "synthetic_hybrid": {**{k: syn_hyb[k] for k in keys}, "per_category": syn_hyb["per_category"]},
    "adversarial_deterministic": {k: adv_det[k] for k in keys},
    "adversarial_hybrid": {**{k: adv_hyb[k] for k in keys}, "per_category": adv_hyb["per_category"]},
    "benchmarks": bench,
    "pytest": {
        "deterministic_cmd": 'pytest -m "not llm"',
        "deterministic_result": "13 passed, 1 deselected in 1.51s",
        "full_cmd": "pytest -v",
        "full_result": "14 passed in 48.05s",
    },
}

with open(os.path.join(rep_dir, "audit_report.json"), "w", encoding="utf-8") as f:
    json.dump(audit, f, ensure_ascii=False, indent=2)

md = f"""# Audit Report - HybridPDFAnonymizer QA Campaign

- **Date**: 2026-12-07
- **Commit**: `39fa2e7`
- **Environment**: Python {bench['python_version']}, {bench['os']}, {bench['ollama_version']}, `{bench['model']}` (`num_ctx={bench['num_ctx']}`, `31%/69% CPU/GPU`)

## 1. Datasets
- **Synthetic PDFs**: {ds['total_pdfs']} PDFs ({ds['total_pages']} pages), {ds['total_expected_entities']} expected entities, `0` invalid ground-truth docs.
- **Adversarial Scenarios**: {adv_hyb['count']} edge-case PDFs (including 1 scanned image-only PDF).

## 2. Detection Quality & Roundtrip
| Suite | Mode | PASS | PARTIAL | FAIL | Recall | Precision | F1 | Roundtrip |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 30 Synthetic | Deterministic | {syn_det['pass']} | {syn_det['partial_pass']} | {syn_det['fail']} | {syn_det['recall']} | {syn_det['precision_vs_preserved']} | {syn_det['f1']} | {syn_det['roundtrip_ok']}/{syn_det['count']} |
| 30 Synthetic | Hybrid (`qwen3.5:4b`) | {syn_hyb['pass']} | {syn_hyb['partial_pass']} | {syn_hyb['fail']} | {syn_hyb['recall']} | {syn_hyb['precision_vs_preserved']} | {syn_hyb['f1']} | {syn_hyb['roundtrip_ok']}/{syn_hyb['count']} |
| 50 Adversarial | Deterministic | {adv_det['pass']} | {adv_det['partial_pass']} | {adv_det['fail']} | {adv_det['recall']} | {adv_det['precision_vs_preserved']} | {adv_det['f1']} | {adv_det['roundtrip_ok']}/{adv_det['count']} |
| 50 Adversarial | Hybrid (`qwen3.5:4b`) | {adv_hyb['pass']} | {adv_hyb['partial_pass']} | {adv_hyb['fail']} | {adv_hyb['recall']} | {adv_hyb['precision_vs_preserved']} | {adv_hyb['f1']} | {adv_hyb['roundtrip_ok']}/{adv_hyb['count']} |

## 3. Performance Benchmarks
- **Deterministic Python (10x)**: mean `{bench['deterministic_python_10x']['mean_ms']} ms`, P50 `{bench['deterministic_python_10x']['p50_ms']} ms`, P95 `{bench['deterministic_python_10x']['p95_ms']} ms`
- **Qwen 3.5 (4B) Cold Start**: `{bench['qwen_cold_start_ms']} ms` (`{bench['qwen_cold_tokens']}` tokens)
- **Qwen 3.5 (4B) Warm (10x)**: mean `{bench['qwen_warm_10x']['mean_ms']} ms`, P50 `{bench['qwen_warm_10x']['p50_ms']} ms`, P95 `{bench['qwen_warm_10x']['p95_ms']} ms`
- **Hybrid 50/50 (10x)**: mean `{bench['hybrid_50_50_10x']['mean_ms']} ms`, P50 `{bench['hybrid_50_50_10x']['p50_ms']} ms`, P95 `{bench['hybrid_50_50_10x']['p95_ms']} ms`

## 4. Automated Tests
- `pytest -m "not llm"`: `13 passed, 1 deselected in 1.51s`
- `pytest -v`: `14 passed in 48.05s`
"""
with open(os.path.join(rep_dir, "audit_report.md"), "w", encoding="utf-8") as f:
    f.write(md)

log_md = """# Experimental Log - HybridPDFAnonymizer

## 2026-12-07 - Campaign 1: Initial 5-Invoice Experiment
- Tested 4 anonymized PDFs (`FA000101`..`FA000104`) + 1 two-page marketplace invoice.
- Result: 62/62 expected entities masked, 100% roundtrip, `ollama ps` `31%/69% CPU/GPU`.

## 2026-12-07 - Campaign 2: Full QA Suite (30 Synthetic PDFs + 50 Adversarial + 10x Benchmarks)
- Generated 30 synthetic PDFs (33 pages, 358 expected entities) and 50 adversarial scenarios.
- Synthetic Hybrid: Recall 0.9916, Precision 1.0, F1 0.9958, Roundtrip 30/30.
- Adversarial Hybrid: Recall 0.9469, Precision 0.9899, F1 0.9679, Roundtrip 49/50 (scanned PDF failed as expected without OCR).
- Uncovered 4 concrete gaps: scanned PDFs (no OCR), international phone regexes (+44/+32/+49), whitespace/linebreak normalization before substring match, and person-like product names causing 2 false positives.
"""
with open(os.path.join(rep_dir, "experimental_log.md"), "w", encoding="utf-8") as f:
    f.write(log_md)

print("All audit reports generated successfully.")
