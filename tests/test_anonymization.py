import glob
import json
import os
import sys
import pytest
import requests

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_DIR)
import anonymiser_facture as af

PDF_DIR = os.path.join(REPO_DIR, "tests", "fixtures", "pdf")
GT_DIR = os.path.join(REPO_DIR, "tests", "fixtures", "ground_truth")
TPL_DIR = os.path.join(REPO_DIR, "tests", "fixtures", "templates")


def _load_tpl(name: str):
    with open(os.path.join(TPL_DIR, name), "r", encoding="utf-8") as f:
        return json.load(f)


def test_regex_structured_identifiers():
    sample = (
        "Facture #FA100001 DS-ASE-INV-FR-2022-998877665 FAC-2026-002 "
        "CMD200001 403-1122334-5566778 TVA LU99887766 "
        "SIRET 812 345 101 00011 Référence de paiement PAYREF001XYZ987654 "
        "jean.dupont@example-corp.test 06 11 21 31 41"
    )
    masked, vault = af.mask_regex(sample)
    assert "#FA100001" not in masked
    assert "DS-ASE-INV-FR-2022-998877665" not in masked
    assert "FAC-2026-002" not in masked
    assert "CMD200001" not in masked
    assert "403-1122334-5566778" not in masked
    assert "LU99887766" not in masked
    assert "812 345 101 00011" not in masked
    assert "PAYREF001XYZ987654" not in masked
    assert "jean.dupont@example-corp.test" not in masked
    assert "06 11 21 31 41" not in masked
    assert af.deanonymize(masked, vault) == sample


def test_known_synthetic_templates_zero_leaks_and_preserve_commercial():
    tpl_std = _load_tpl("synthetic_standard.json")
    tpl_multi = _load_tpl("synthetic_multi_address.json")
    for idx in range(1, 16):
        fn = f"invoice_{idx:03d}.pdf"
        with open(os.path.join(GT_DIR, fn.replace(".pdf", ".json")), "r", encoding="utf-8") as f:
            gt = json.load(f)
        orig = af.load_input(os.path.join(PDF_DIR, fn))
        pre, vault = af.mask_regex(orig)
        tpl = tpl_std if idx <= 10 else tpl_multi
        masked, vault, matched = af.apply_template(pre, vault, tpl)
        assert matched > 0
        lower = masked.lower()
        for ent in gt["expected_entities"]:
            assert ent["text"].lower() not in lower, f"Leak {ent['text']} in {fn}"
        for term in gt["preserved_terms"]:
            assert term.lower() in lower, f"Lost commercial term {term} in {fn}"


@pytest.mark.llm
def test_ollama_fallback_on_unknown_synthetic_invoice():
    try:
        requests.get("http://127.0.0.1:11434/api/tags", timeout=2).raise_for_status()
    except Exception:
        pytest.skip("Ollama local server not available")
    with open(af.PROMPT_NER_PATH, "r", encoding="utf-8") as f:
        prompt = f.read().strip()
    orig = af.load_input(os.path.join(PDF_DIR, "invoice_016.pdf"))
    pre, vault = af.mask_regex(orig)
    raw = af.call_ollama_json(pre, prompt, af.DEFAULT_MODEL)
    masked, vault = af.apply_llm_entities(pre, vault, raw)
    assert "DUPONT" not in masked
    assert af.deanonymize(masked, vault) == orig
