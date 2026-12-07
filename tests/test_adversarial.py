import json
import os
import sys

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_DIR)
import anonymiser_facture as af

ADV_DIR = os.path.join(REPO_DIR, "tests", "fixtures", "adversarial")


def test_scanned_image_pdf_returns_empty_text():
    path = os.path.join(ADV_DIR, "adv_050_scanned_image_only.pdf")
    txt = af.load_input(path)
    assert txt.strip() == ""


def test_email_plus_and_compact_vat_siret_detected_by_regex():
    for fn in ["adv_018_email_plus_sub.pdf", "adv_019_phone_dots_dashes.pdf", "adv_020_vat_and_siret_compact.pdf"]:
        with open(os.path.join(ADV_DIR, fn.replace(".pdf", ".json")), "r", encoding="utf-8") as f:
            gt = json.load(f)
        orig = af.load_input(os.path.join(ADV_DIR, fn))
        masked, vault = af.mask_regex(orig)
        for ent in gt["expected_entities"]:
            assert ent["text"].lower() not in masked.lower(), f"Leak {ent['text']} in {fn}"
        assert af.deanonymize(masked, vault) == orig


def test_word_boundaries_prevent_partial_word_corruption():
    text = "Client Totalement Satisfait vs Total Energie"
    raw = json.dumps({"entities": [{"text": "Total", "type": "ORG"}]})
    masked, vault = af.apply_llm_entities(text, {}, raw)
    assert "Totalement" in masked
    assert af.deanonymize(masked, vault) == text
