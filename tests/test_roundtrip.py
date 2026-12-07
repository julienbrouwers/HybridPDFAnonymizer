import glob
import json
import os
import sys

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_DIR)
import anonymiser_facture as af

PDF_DIR = os.path.join(REPO_DIR, "tests", "fixtures", "pdf")
TPL_DIR = os.path.join(REPO_DIR, "tests", "fixtures", "templates")


def test_exact_roundtrip_30_synthetic_pdfs_deterministic():
    with open(os.path.join(TPL_DIR, "synthetic_standard.json"), "r", encoding="utf-8") as f:
        tpl_std = json.load(f)
    with open(os.path.join(TPL_DIR, "synthetic_multi_address.json"), "r", encoding="utf-8") as f:
        tpl_multi = json.load(f)

    for idx in range(1, 31):
        path = os.path.join(PDF_DIR, f"invoice_{idx:03d}.pdf")
        orig = af.load_input(path)
        pre, vault = af.mask_regex(orig)
        if idx <= 10:
            masked, vault, _ = af.apply_template(pre, vault, tpl_std)
        elif idx <= 15:
            masked, vault, _ = af.apply_template(pre, vault, tpl_multi)
        else:
            masked = pre
        assert af.deanonymize(masked, vault) == orig


def test_lifo_roundtrip_with_preexisting_placeholders_and_accents():
    orig = "Client [PERSON_1] : Éléonore Château-Gérard, jean@test.fr, 06 11 22 33 44."
    pre, vault = af.mask_regex(orig)
    raw = json.dumps({"entities": [{"text": "Éléonore Château-Gérard", "type": "PERSON"}]})
    masked, vault = af.apply_llm_entities(pre, vault, raw)
    assert "[PERSON_1]" in masked
    assert "Éléonore" not in masked
    assert af.deanonymize(masked, vault) == orig
