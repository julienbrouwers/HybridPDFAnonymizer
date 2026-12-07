import csv
import json
import os
import platform
import statistics
import subprocess
import sys
import time
import requests

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_DIR)

import anonymiser_facture as af

REPORTS_DIR = os.path.join(REPO_DIR, "reports")
os.makedirs(REPORTS_DIR, exist_ok=True)
SAMPLE_KNOWN = os.path.join(REPO_DIR, "tests", "fixtures", "pdf", "invoice_001.pdf")
SAMPLE_UNKNOWN = os.path.join(REPO_DIR, "tests", "fixtures", "pdf", "invoice_016.pdf")
TPL_PATH = os.path.join(REPO_DIR, "tests", "fixtures", "templates", "synthetic_standard.json")


def percentiles(values: list[float]):
    s = sorted(values)
    n = len(s)
    p50 = statistics.median(s)
    idx95 = min(n - 1, int(round(0.95 * (n - 1))))
    return {
        "n": n,
        "mean_ms": round(statistics.mean(s), 2),
        "p50_ms": round(p50, 2),
        "p95_ms": round(s[idx95], 2),
        "min_ms": round(min(s), 2),
        "max_ms": round(max(s), 2),
    }


def call_qwen(text: str, prompt: str):
    t0 = time.perf_counter()
    resp = requests.post(
        af.OLLAMA_URL,
        json={
            "model": af.DEFAULT_MODEL,
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": text},
            ],
            "stream": False,
            "format": "json",
            "think": False,
            "keep_alive": "5m",
            "options": {"temperature": 0.0, "num_ctx": 4096},
        },
        timeout=240,
    )
    dt = (time.perf_counter() - t0) * 1000.0
    data = resp.json()
    return dt, data.get("prompt_eval_count", 0), data.get("eval_count", 0), data["message"]["content"]


def main():
    with open(TPL_PATH, "r", encoding="utf-8") as f:
        tpl_known = json.load(f)
    with open(af.PROMPT_NER_PATH, "r", encoding="utf-8") as f:
        ner_prompt = f.read().strip()

    # 1. Python déterministe (10 répétitions sur facture connue)
    det_totals, det_loads, det_regex, det_tpl = [], [], [], []
    for _ in range(10):
        t0 = time.perf_counter()
        txt = af.load_input(SAMPLE_KNOWN)
        t1 = time.perf_counter()
        pre, v = af.mask_regex(txt)
        t2 = time.perf_counter()
        anon, v, _ = af.apply_template(pre, v, tpl_known)
        _ = af.deanonymize(anon, v)
        t3 = time.perf_counter()
        det_loads.append((t1 - t0) * 1000.0)
        det_regex.append((t2 - t1) * 1000.0)
        det_tpl.append((t3 - t2) * 1000.0)
        det_totals.append((t3 - t0) * 1000.0)

    # 2. Cold start Qwen 3.5 4B (décharger le modèle d'abord)
    requests.post(af.OLLAMA_URL, json={"model": af.DEFAULT_MODEL, "keep_alive": 0}, timeout=10)
    time.sleep(1)
    txt_unk = af.load_input(SAMPLE_UNKNOWN)
    pre_unk, _ = af.mask_regex(txt_unk)
    cold_ms, cold_pt, cold_ot, _ = call_qwen(pre_unk, ner_prompt)

    # 3. Warm Qwen 3.5 4B (10 répétitions)
    qwen_warm_ms = []
    qwen_tokens = []
    for _ in range(10):
        dt, pt, ot, _ = call_qwen(pre_unk, ner_prompt)
        qwen_warm_ms.append(dt)
        qwen_tokens.append(pt + ot)

    # 4. Pipeline hybride (10 répétitions : 5 connues + 5 inconnues)
    hybrid_ms = []
    for i in range(10):
        path = SAMPLE_KNOWN if i % 2 == 0 else SAMPLE_UNKNOWN
        t0 = time.perf_counter()
        txt = af.load_input(path)
        pre, v = af.mask_regex(txt)
        if path == SAMPLE_KNOWN:
            anon, v, _ = af.apply_template(pre, v, tpl_known)
        else:
            _, _, _, raw = call_qwen(pre, ner_prompt)
            anon, v = af.apply_llm_entities(pre, v, raw)
        _ = af.deanonymize(anon, v)
        hybrid_ms.append((time.perf_counter() - t0) * 1000.0)

    ps_out = subprocess.run(["ollama", "ps"], capture_output=True, text=True).stdout.strip()
    ollama_ver = subprocess.run(["ollama", "--version"], capture_output=True, text=True).stdout.strip()
    requests.post(af.OLLAMA_URL, json={"model": af.DEFAULT_MODEL, "keep_alive": 0}, timeout=10)

    bench = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "python_version": platform.python_version(),
        "os": platform.platform(),
        "ollama_version": ollama_ver,
        "model": af.DEFAULT_MODEL,
        "num_ctx": 4096,
        "ollama_ps": ps_out,
        "deterministic_python_10x": percentiles(det_totals),
        "deterministic_breakdown_mean_ms": {
            "load_pdf": round(sum(det_loads) / len(det_loads), 3),
            "regex": round(sum(det_regex) / len(det_regex), 3),
            "template_plus_deanonymize": round(sum(det_tpl) / len(det_tpl), 3),
        },
        "qwen_cold_start_ms": round(cold_ms, 2),
        "qwen_cold_tokens": cold_pt + cold_ot,
        "qwen_warm_10x": percentiles(qwen_warm_ms),
        "qwen_warm_mean_tokens": round(sum(qwen_tokens) / len(qwen_tokens), 1),
        "hybrid_50_50_10x": percentiles(hybrid_ms),
    }

    with open(os.path.join(REPORTS_DIR, "benchmark_summary.json"), "w", encoding="utf-8") as f:
        json.dump(bench, f, ensure_ascii=False, indent=2)

    csv_path = os.path.join(REPORTS_DIR, "benchmark_results.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["scenario", "n", "mean_ms", "p50_ms", "p95_ms", "min_ms", "max_ms"])
        for name, key in [
            ("deterministic_python", "deterministic_python_10x"),
            ("qwen_warm", "qwen_warm_10x"),
            ("hybrid_50_50", "hybrid_50_50_10x"),
        ]:
            d = bench[key]
            w.writerow([name, d["n"], d["mean_ms"], d["p50_ms"], d["p95_ms"], d["min_ms"], d["max_ms"]])
        w.writerow(["qwen_cold_start", 1, bench["qwen_cold_start_ms"], bench["qwen_cold_start_ms"], bench["qwen_cold_start_ms"], bench["qwen_cold_start_ms"], bench["qwen_cold_start_ms"]])

    print(json.dumps(bench, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
