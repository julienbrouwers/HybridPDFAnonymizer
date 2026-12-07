import argparse
import glob
import json
import os
import re
import time
import pymupdf
import requests

OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
DEFAULT_MODEL = "qwen3.5:4b"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROMPT_NER_PATH = os.path.join(BASE_DIR, "prompts", "system_ner.txt")
PROMPT_TPL_PATH = os.path.join(BASE_DIR, "prompts", "learn_template.txt")
TEMPLATES_DIR = os.path.join(BASE_DIR, "gabarits")
STAGING_DIR = os.path.join(BASE_DIR, "a_valider")
DEFAULT_SAMPLE = os.path.join(BASE_DIR, "exemples", "facture_marketplace_exemple.pdf")

REGEX_PATTERNS = [
    ("INVOICE_ID", r"(?:#FA\d{6}\b|\bDS-[A-Z0-9-]{8,}\b|\bFAC-\d{4}-\d{3,}\b)"),
    ("ORDER_ID", r"(?:\bCMD\d{6}\b|\b\d{3}-\d{7}-\d{7}\b)"),
    ("VAT_ID", r"\b[A-Z]{2}\d{8,12}\b"),
    ("SIRET", r"\b\d{3}\s?\d{3}\s?\d{3}\s?\d{5}\b"),
    ("PAYMENT_REF", r"(?<=Référence de paiement\s)[A-Za-z0-9]{12,}\b"),
    ("EMAIL", r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b"),
    ("PHONE", r"(?:\+33\s?|0)\d(?:[\s.-]?\d{2}){4}\b"),
]
ALLOWED_TYPES = {"PERSON", "ORG", "ADDRESS"}


def load_input(path: str) -> str:
    if path.lower().endswith(".pdf"):
        doc = pymupdf.open(path)
        text = "\n".join(page.get_text() for page in doc).strip()
        doc.close()
        return text
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def mask_regex(text: str):
    vault, counters, masked = {}, {}, text
    for etype, pattern in REGEX_PATTERNS:
        def _rep(m, t=etype):
            val = m.group(0)
            for tok, orig in vault.items():
                if orig == val:
                    return tok
            counters[t] = counters.get(t, 0) + 1
            tok = f"[{t}_{counters[t]}]"
            vault[tok] = val
            return tok
        masked = re.sub(pattern, _rep, masked)
    return masked, vault


def call_ollama_json(user_text: str, system_prompt: str, model: str) -> str:
    resp = requests.post(
        OLLAMA_URL,
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_text},
            ],
            "stream": False,
            "format": "json",
            "think": False,
            "keep_alive": "1m",
            "options": {"temperature": 0.0, "num_ctx": 4096},
        },
        timeout=240,
    )
    resp.raise_for_status()
    return resp.json()["message"]["content"]


def apply_llm_entities(text: str, vault: dict, raw_json: str):
    v = dict(vault)
    counters, out = {}, text
    items = json.loads(raw_json).get("entities", [])
    clean = []
    for it in items:
        if not isinstance(it, dict) or not it.get("text"):
            continue
        val = it["text"].strip()
        et = it.get("type", "").upper()
        if "[" in val or "]" in val or len(val) < 3 or et not in ALLOWED_TYPES:
            continue
        clean.append({"text": val, "type": et})

    clean.sort(key=lambda x: len(x["text"]), reverse=True)
    for it in clean:
        pattern = re.compile(rf"(?<!\w){re.escape(it['text'])}(?!\w)", re.IGNORECASE)
        if not pattern.search(out):
            continue
        def _sub(m, et=it["type"]):
            orig = m.group(0)
            tok = next((k for k, val in v.items() if val == orig), None)
            if tok is None:
                counters[et] = counters.get(et, 0) + 1
                tok = f"[{et}_LLM_{counters[et]}]"
                v[tok] = orig
            return tok
        out = pattern.sub(_sub, out)
    return out, v


def find_matching_template(text: str):
    os.makedirs(TEMPLATES_DIR, exist_ok=True)
    lower = text.lower()
    for path in sorted(glob.glob(os.path.join(TEMPLATES_DIR, "*.json"))):
        with open(path, "r", encoding="utf-8-sig") as f:
            tpl = json.load(f)
        kws = tpl.get("required_keywords", [])
        if kws and all(kw.lower() in lower for kw in kws):
            return tpl
    return None


def apply_template(text: str, vault: dict, tpl: dict):
    """Applique un gabarit déterministe en Python (0 appel LLM)."""
    v = dict(vault)
    counters = {}
    lines = text.splitlines()
    blocks = tpl.get("after_label_blocks", [])
    all_labels = {b["label"].strip().lower() for b in blocks if b.get("label")}

    i = 0
    matched_fields = 0
    while i < len(lines):
        stripped = lines[i].strip()
        matched_rule = next((b for b in blocks if b.get("label", "").strip().lower() == stripped.lower()), None)
        if matched_rule:
            n = int(matched_rule.get("num_lines", 3))
            etype = matched_rule.get("type", "TPL_BLOCK").upper()
            for offset in range(1, n + 1):
                if i + offset >= len(lines):
                    break
                val = lines[i + offset].strip()
                if not val or val.lower() in all_labels:
                    break
                if "[" in val and val.endswith("]"):
                    continue
                tok = next((k for k, orig in v.items() if orig == val), None)
                if tok is None:
                    counters[etype] = counters.get(etype, 0) + 1
                    tok = f"[{etype}_{counters[etype]}]"
                    v[tok] = val
                lines[i + offset] = lines[i + offset].replace(val, tok)
                matched_fields += 1
            i += n + 1
        else:
            i += 1

    # Propager les valeurs capturées (ex. en-tête sans libellé) dans tout le document
    result_text = "\n".join(lines)
    captured_items = sorted(
        [(tok, orig) for tok, orig in v.items() if "_BLOCK_" in tok and len(orig) >= 3],
        key=lambda x: len(x[1]),
        reverse=True,
    )
    for tok, orig in captured_items:
        etype = tok.rsplit("_", 1)[0].strip("[")
        def _prop_sub(m, base_tok=tok, et=etype):
            matched_str = m.group(0)
            existing = next((k for k, val in v.items() if val == matched_str), None)
            if existing:
                return existing
            counters[et] = counters.get(et, 0) + 1
            new_tok = f"[{et}_{counters[et]}]"
            v[new_tok] = matched_str
            return new_tok
        result_text = re.sub(rf"(?<!\w){re.escape(orig)}(?!\w)", _prop_sub, result_text, flags=re.IGNORECASE)

    return result_text, v, matched_fields


SUSPICIOUS_RESIDUAL_PATTERNS = [
    r"\b(?:SARL|SAS|LIMITED)\b|\bS\.(?:A\.S\.|à r\.l\.)(?!\w)",
    r"\b\d{5}\s+[A-ZÀ-ÖØ-Ý]{2,}\b",
]


def has_suspicious_residuals(text: str) -> bool:
    """Contrôle 3 : détecte des indices non masqués (forme juridique ou code postal + ville en majuscules)."""
    return any(re.search(pat, text) for pat in SUSPICIOUS_RESIDUAL_PATTERNS)


def learn_template_from_anonymized(anonymized_text: str, model: str) -> str:
    """Demande au LLM local d'extraire un gabarit réutilisable dans a_valider/ (jamais directement en prod)."""
    with open(PROMPT_TPL_PATH, "r", encoding="utf-8") as f:
        tpl_prompt = f.read().strip()
    raw = call_ollama_json(anonymized_text, tpl_prompt, model)
    tpl = json.loads(raw)
    name = re.sub(r"[^a-z0-9_]+", "_", tpl.get("template_name", "nouveau_gabarit").lower()).strip("_") or "gabarit"
    os.makedirs(STAGING_DIR, exist_ok=True)
    out_path = os.path.join(STAGING_DIR, f"{name}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(tpl, f, ensure_ascii=False, indent=2)
    return out_path


def deanonymize(text: str, vault: dict) -> str:
    out = text
    for tok, orig in reversed(list(vault.items())):
        out = out.replace(tok, orig)
    return out


def main():
    parser = argparse.ArgumentParser(description="Anonymisation locale hybride avec apprentissage de gabarits.")
    parser.add_argument("fichier", nargs="?", default=DEFAULT_SAMPLE, help="Chemin vers un fichier .pdf ou .txt")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"Modèle Ollama local (défaut: {DEFAULT_MODEL})")
    parser.add_argument("--learn", action="store_true", help="Enregistrer le gabarit si le format est inconnu")
    args = parser.parse_args()

    t0 = time.perf_counter()
    original = load_input(args.fichier)
    pre_masked, pre_vault = mask_regex(original)
    vault = dict(pre_vault)

    tpl = find_matching_template(pre_masked)
    mode_used = "deterministe"
    if tpl:
        anonymized, vault, matched = apply_template(pre_masked, vault, tpl)
        if matched == 0 or has_suspicious_residuals(anonymized):
            # Bascule vers le LLM local si champ vide ou motif résiduel suspect
            vault = dict(pre_vault)
            tpl = None
        else:
            mode_used = f"gabarit:{tpl.get('template_name')}"

    if not tpl:
        with open(PROMPT_NER_PATH, "r", encoding="utf-8") as f:
            ner_prompt = f.read().strip()
        raw_json = call_ollama_json(pre_masked, ner_prompt, args.model)
        anonymized, vault = apply_llm_entities(pre_masked, vault, raw_json)
        mode_used = f"llm:{args.model}"
        if args.learn:
            saved_tpl = learn_template_from_anonymized(anonymized, args.model)
            mode_used += f" (gabarit appris: {os.path.basename(saved_tpl)})"

    elapsed = round(time.perf_counter() - t0, 3)
    roundtrip_ok = (deanonymize(anonymized, vault) == original)

    print(f"=== Résultat [{mode_used}] ({elapsed}s, roundtrip={roundtrip_ok}) ===\n")
    print(anonymized)
    print(f"\n=== Coffre local ({len(vault)} entrées, reste sur le PC) ===")
    for k, val in vault.items():
        print(f"  {k} -> {val}")


if __name__ == "__main__":
    main()
