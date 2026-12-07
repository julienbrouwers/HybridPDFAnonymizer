import argparse
import glob
import json
import os
import re
import sys
import time
import pymupdf
import requests

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_DIR)

import anonymiser_facture as af

TPL_FIXTURE_DIR = os.path.join(REPO_DIR, "tests", "fixtures", "templates")
PDF_DIR = os.path.join(REPO_DIR, "tests", "fixtures", "pdf")
GT_DIR = os.path.join(REPO_DIR, "tests", "fixtures", "ground_truth")
ADV_DIR = os.path.join(REPO_DIR, "tests", "fixtures", "adversarial")
REPORTS_DIR = os.path.join(REPO_DIR, "reports")
os.makedirs(REPORTS_DIR, exist_ok=True)


def find_fixture_template(text: str):
    lower = text.lower()
    for path in sorted(glob.glob(os.path.join(TPL_FIXTURE_DIR, "*.json"))):
        with open(path, "r", encoding="utf-8-sig") as f:
            tpl = json.load(f)
        kws = tpl.get("required_keywords", [])
        if kws and all(kw.lower() in lower for kw in kws):
            return tpl
    return None


def call_ollama_keep5m(user_text: str, system_prompt: str, model: str = af.DEFAULT_MODEL) -> str:
    resp = requests.post(
        af.OLLAMA_URL,
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_text},
            ],
            "stream": False,
            "format": "json",
            "think": False,
            "keep_alive": "5m",
            "options": {"temperature": 0.0, "num_ctx": 4096},
        },
        timeout=240,
    )
    resp.raise_for_status()
    return resp.json()["message"]["content"]


def run_single_doc(pdf_path: str, gt: dict, use_llm: bool, ner_prompt: str):
    t_load0 = time.perf_counter()
    original = af.load_input(pdf_path)
    t_load = (time.perf_counter() - t_load0) * 1000.0

    # Cas PDF scanné sans couche texte
    if not original.strip():
        expected = gt["expected_entities"]
        return {
            "document": gt["document"],
            "scanned": True,
            "mode": "empty_text_no_ocr",
            "status": "FAIL",
            "roundtrip": False,
            "tp": 0,
            "fp": 0,
            "fn": len(expected),
            "leaks": expected,
            "lost_preserved": [],
            "per_category": {e["type"]: {"tp": 0, "fp": 0, "fn": 1} for e in expected},
            "timings_ms": {"load": round(t_load, 3), "regex": 0.0, "tpl": 0.0, "llm": 0.0, "total": round(t_load, 3)},
        }

    t_rx0 = time.perf_counter()
    pre_masked, pre_vault = af.mask_regex(original)
    t_rx = (time.perf_counter() - t_rx0) * 1000.0

    vault = dict(pre_vault)
    t_tpl0 = time.perf_counter()
    tpl = find_fixture_template(pre_masked)
    t_tpl_match = (time.perf_counter() - t_tpl0) * 1000.0

    t_tpl_mask = 0.0
    t_llm = 0.0
    mode = "regex_only"
    anonymized = pre_masked
    llm_json_valid = None

    if tpl:
        t_m0 = time.perf_counter()
        anonymized, vault, matched = af.apply_template(pre_masked, vault, tpl)
        t_tpl_mask = (time.perf_counter() - t_m0) * 1000.0
        if matched == 0 or af.has_suspicious_residuals(anonymized):
            vault = dict(pre_vault)
            anonymized = pre_masked
            tpl = None
        else:
            mode = f"gabarit:{tpl['template_name']}"

    if not tpl and use_llm:
        t_l0 = time.perf_counter()
        try:
            raw_json = call_ollama_keep5m(pre_masked, ner_prompt)
            json.loads(raw_json)
            llm_json_valid = True
            anonymized, vault = af.apply_llm_entities(pre_masked, vault, raw_json)
            mode = f"llm:{af.DEFAULT_MODEL}"
        except Exception:
            llm_json_valid = False
            mode = "llm_error"
        t_llm = (time.perf_counter() - t_l0) * 1000.0

    roundtrip_ok = (af.deanonymize(anonymized, vault) == original)

    # Évaluation contre le ground truth
    anon_lower = anonymized.lower()
    tp = 0
    fn = 0
    leaks = []
    per_cat = {}

    for ent in gt["expected_entities"]:
        cat = ent["type"]
        per_cat.setdefault(cat, {"tp": 0, "fp": 0, "fn": 0})
        if ent["text"].lower() in anon_lower:
            fn += 1
            per_cat[cat]["fn"] += 1
            leaks.append(ent)
        else:
            tp += 1
            per_cat[cat]["tp"] += 1

    # Faux positifs sur les termes commerciaux à préserver
    lost_preserved = [p for p in gt["preserved_terms"] if p.lower() not in anon_lower]
    fp = len(lost_preserved)

    if fn == 0 and fp == 0 and roundtrip_ok:
        status = "PASS"
    elif tp > 0 and (fn > 0 or fp > 0):
        status = "PARTIAL PASS"
    else:
        status = "FAIL"

    total_ms = t_load + t_rx + t_tpl_match + t_tpl_mask + t_llm
    return {
        "document": gt["document"],
        "scanned": gt.get("scanned", False),
        "mode": mode,
        "llm_json_valid": llm_json_valid,
        "status": status,
        "roundtrip": roundtrip_ok,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "leaks": leaks,
        "lost_preserved": lost_preserved,
        "per_category": per_cat,
        "timings_ms": {
            "load": round(t_load, 3),
            "regex": round(t_rx, 3),
            "tpl_match": round(t_tpl_match, 3),
            "tpl_mask": round(t_tpl_mask, 3),
            "llm": round(t_llm, 3),
            "total": round(total_ms, 3),
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", choices=["synthetic", "adversarial"], required=True)
    parser.add_argument("--no-llm", action="store_true")
    args = parser.parse_args()

    with open(af.PROMPT_NER_PATH, "r", encoding="utf-8") as f:
        ner_prompt = f.read().strip()

    items = []
    if args.suite == "synthetic":
        for gt_path in sorted(glob.glob(os.path.join(GT_DIR, "*.json"))):
            with open(gt_path, "r", encoding="utf-8") as f:
                gt = json.load(f)
            items.append((os.path.join(PDF_DIR, gt["document"]), gt))
    else:
        for gt_path in sorted(glob.glob(os.path.join(ADV_DIR, "*.json"))):
            with open(gt_path, "r", encoding="utf-8") as f:
                gt = json.load(f)
            items.append((os.path.join(ADV_DIR, gt["document"]), gt))

    results = []
    for idx, (pdf_path, gt) in enumerate(items, 1):
        res = run_single_doc(pdf_path, gt, use_llm=not args.no_llm, ner_prompt=ner_prompt)
        results.append(res)
        print(f"[{idx}/{len(items)}] {res['document']} -> {res['status']} ({res['mode']}) TP={res['tp']} FN={res['fn']} FP={res['fp']} rt={res['roundtrip']} {res['timings_ms']['total']}ms")

    # Agrégats
    tot_tp = sum(r["tp"] for r in results)
    tot_fp = sum(r["fp"] for r in results)
    tot_fn = sum(r["fn"] for r in results)
    recall = tot_tp / (tot_tp + tot_fn) if (tot_tp + tot_fn) else 0.0
    precision = tot_tp / (tot_tp + tot_fp) if (tot_tp + tot_fp) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0

    cat_agg = {}
    for r in results:
        for cat, vals in r["per_category"].items():
            c = cat_agg.setdefault(cat, {"tp": 0, "fn": 0})
            c["tp"] += vals["tp"]
            c["fn"] += vals["fn"]
    for cat, c in cat_agg.items():
        c["recall"] = round(c["tp"] / (c["tp"] + c["fn"]), 4) if (c["tp"] + c["fn"]) else 0.0

    summary = {
        "suite": args.suite,
        "use_llm": not args.no_llm,
        "count": len(results),
        "pass": sum(1 for r in results if r["status"] == "PASS"),
        "partial_pass": sum(1 for r in results if r["status"] == "PARTIAL PASS"),
        "fail": sum(1 for r in results if r["status"] == "FAIL"),
        "roundtrip_ok": sum(1 for r in results if r["roundtrip"]),
        "tp": tot_tp,
        "fp_preserved": tot_fp,
        "fn_leaks": tot_fn,
        "recall": round(recall, 4),
        "precision_vs_preserved": round(precision, 4),
        "f1": round(f1, 4),
        "per_category": cat_agg,
        "results": results,
    }
    out_file = os.path.join(REPORTS_DIR, f"qa_{args.suite}_{'det' if args.no_llm else 'hybrid'}.json")
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"\nSaved {out_file} | PASS={summary['pass']} PARTIAL={summary['partial_pass']} FAIL={summary['fail']} Recall={summary['recall']} Precision={summary['precision_vs_preserved']} F1={summary['f1']}")


if __name__ == "__main__":
    main()
