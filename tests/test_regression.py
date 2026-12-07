import json
import os
import sys

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_DIR)
import anonymiser_facture as af


def test_allowed_types_blocks_invented_price_types():
    text = "Client Dupont Marc Total 459,00 EUR ASIN B099DBMW3H"
    raw = json.dumps({
        "entities": [
            {"text": "Dupont Marc", "type": "PERSON"},
            {"text": "459,00 EUR", "type": "PRICE"},
            {"text": "B099DBMW3H", "type": "ASIN"},
        ]
    })
    masked, vault = af.apply_llm_entities(text, {}, raw)
    assert "Dupont Marc" not in masked
    assert "459,00 EUR" in masked
    assert "B099DBMW3H" in masked
    assert af.deanonymize(masked, vault) == text


def test_nested_placeholder_rejected():
    text = "Tél. : [PHONE_2] Client Dupont Marc"
    raw = json.dumps({
        "entities": [
            {"text": "Tél. : [PHONE_2]", "type": "PHONE"},
            {"text": "Dupont Marc", "type": "PERSON"},
        ]
    })
    masked, vault = af.apply_llm_entities(text, {"[PHONE_2]": "04 56 29 56 12"}, raw)
    assert "[PHONE_2]" in masked
    assert "Dupont Marc" not in masked


def test_suspicious_residuals_detects_legal_forms_with_periods():
    assert af.has_suspicious_residuals("Amazon Services Europe S.à r.l.") is True
    assert af.has_suspicious_residuals("Atelier Nord S.A.S.") is True
    assert af.has_suspicious_residuals("75001 PARIS") is True
    assert af.has_suspicious_residuals("[ORG_1] [ADDRESS_1]") is False
