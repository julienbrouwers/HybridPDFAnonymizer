import glob
import json
import os
import sys

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_DIR)
import anonymiser_facture as af

PDF_DIR = os.path.join(REPO_DIR, "tests", "fixtures", "pdf")
GT_DIR = os.path.join(REPO_DIR, "tests", "fixtures", "ground_truth")
ADV_DIR = os.path.join(REPO_DIR, "tests", "fixtures", "adversarial")


def test_30_synthetic_pdfs_and_ground_truth_exist():
    pdfs = sorted(glob.glob(os.path.join(PDF_DIR, "*.pdf")))
    gts = sorted(glob.glob(os.path.join(GT_DIR, "*.json")))
    assert len(pdfs) == 30
    assert len(gts) == 30


def test_ground_truth_entities_present_in_extracted_text():
    for gt_path in sorted(glob.glob(os.path.join(GT_DIR, "*.json"))):
        with open(gt_path, "r", encoding="utf-8") as f:
            gt = json.load(f)
        txt = af.load_input(os.path.join(PDF_DIR, gt["document"]))
        for ent in gt["expected_entities"]:
            assert ent["text"] in txt, f"{ent['text']} missing in {gt['document']}"
        for term in gt["preserved_terms"]:
            assert term in txt, f"{term} missing in {gt['document']}"


def test_50_adversarial_fixtures_exist():
    pdfs = sorted(glob.glob(os.path.join(ADV_DIR, "*.pdf")))
    gts = sorted(glob.glob(os.path.join(ADV_DIR, "*.json")))
    assert len(pdfs) == 50
    assert len(gts) == 50
