import json
import os
import pymupdf

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PDF_DIR = os.path.join(BASE_DIR, "fixtures", "pdf")
GT_DIR = os.path.join(BASE_DIR, "fixtures", "ground_truth")
TPL_DIR = os.path.join(BASE_DIR, "fixtures", "templates")
REPORT_PATH = os.path.join(os.path.dirname(BASE_DIR), "reports", "dataset_validation_report.json")

os.makedirs(PDF_DIR, exist_ok=True)
os.makedirs(GT_DIR, exist_ok=True)
os.makedirs(TPL_DIR, exist_ok=True)

FIRST_NAMES = ["Jean", "Claire", "Marc", "Sophie", "Luc", "Nadia", "Paul", "Emma", "Thomas", "Julie"]
LAST_NAMES = ["Dupont", "Martin", "Bernard", "Petit", "Robert", "Moreau", "Laurent", "Simon", "Michel", "Lefebvre"]
COMPANIES = [
    ("Atelier Nord", "SAS"), ("Hexa Solutions", "SARL"), ("Cloud Bretagne", "S.A.S."),
    ("EuroTech Logistics", "GmbH"), ("Alpine Services", "S.à r.l."), ("BrightWare", "Ltd."),
    ("Delta Conseil", "SAS"), ("Veloce Distribution", "SARL"), ("Nordic Trade", "B.V."),
    ("Horizon Industrie", "SAS")
]
STREETS = [
    "10 Rue des Lilas", "24 Avenue Victor Hugo", "8 Boulevard Haussmann",
    "15 Place de la Gare", "42 Rue de la République", "3 Impasse Pasteur",
    "19 Avenue Jean Jaurès", "55 Rue Nationale", "7 Allée des Chênes", "31 Cours Lafayette"
]
CITIES = [
    ("59000", "Lille"), ("69003", "Lyon"), ("35000", "Rennes"), ("31000", "Toulouse"),
    ("44000", "Nantes"), ("75011", "Paris"), ("33000", "Bordeaux"), ("67000", "Strasbourg"),
    ("06000", "Nice"), ("13001", "Marseille")
]
PRODUCTS = [
    ("REF-101", "Licence Logiciel Gestion", "120.00 EUR", "20 %", "144.00 EUR", "1"),
    ("REF-204", "Module Sauvegarde Chiffree", "85.50 EUR", "20 %", "102.60 EUR", "2"),
    ("REF-309", "Audit Securite Reseau", "450.00 EUR", "20 %", "540.00 EUR", "1"),
    ("REF-412", "Maintenance Serveur Annuelle", "300.00 EUR", "5.5 %", "316.50 EUR", "1"),
    ("REF-518", "Formation Python Interne", "600.00 EUR", "20 %", "720.00 EUR", "3"),
]


def save_pdf(filename: str, pages_text: list[str]):
    path = os.path.join(PDF_DIR, filename)
    doc = pymupdf.open()
    for txt in pages_text:
        page = doc.new_page()
        page.insert_text((40, 50), txt, fontsize=10)
    doc.save(path)
    doc.close()
    return path


def build_invoices():
    specs = []
    for idx in range(1, 31):
        fn = f"invoice_{idx:03d}.pdf"
        first = FIRST_NAMES[(idx - 1) % len(FIRST_NAMES)]
        last = LAST_NAMES[(idx * 3) % len(LAST_NAMES)]
        full_name = f"{first} {last}"
        comp_base, legal = COMPANIES[(idx - 1) % len(COMPANIES)]
        company = f"{comp_base} {legal}"
        street = STREETS[(idx - 1) % len(STREETS)]
        cp, city = CITIES[(idx - 1) % len(CITIES)]
        addr = f"{street}"
        city_line = f"{cp} {city}"
        email = f"{first.lower()}.{last.lower()}{idx}@example-corp.test"
        phone = f"06 {(10 + idx):02d} {(20 + idx):02d} {(30 + idx):02d} {(40 + idx):02d}"
        inv_id = f"FAC-2026-{idx:03d}" if idx % 2 == 0 else f"#FA{100000 + idx}"
        ord_id = f"CMD{200000 + idx}" if idx % 2 == 0 else f"403-{1000000 + idx}-{2000000 + idx}"
        vat_id = f"FR{10000000 + idx * 17}" if idx % 3 != 0 else f"LU{20000000 + idx * 13}"
        siret = f"812 345 {100 + idx:03d} 000{10 + idx:02d}"
        pay_ref = f"PAYREF{idx:03d}XYZ987654"
        ref, prod, ht, vat, ttc, qty = PRODUCTS[(idx - 1) % len(PRODUCTS)]
        inv_date = f"{(idx % 28) + 1:02d}/0{(idx % 9) + 1}/2026"

        entities = [
            {"text": full_name, "type": "PERSON", "sensitive": True},
            {"text": company, "type": "ORG", "sensitive": True},
            {"text": addr, "type": "ADDRESS", "sensitive": True},
            {"text": city_line, "type": "ADDRESS", "sensitive": True},
            {"text": email, "type": "EMAIL", "sensitive": True},
            {"text": phone, "type": "PHONE", "sensitive": True},
            {"text": inv_id, "type": "INVOICE_ID", "sensitive": True},
            {"text": ord_id, "type": "ORDER_ID", "sensitive": True},
            {"text": vat_id, "type": "VAT_ID", "sensitive": True},
            {"text": siret, "type": "SIRET", "sensitive": True},
            {"text": pay_ref, "type": "PAYMENT_REF", "sensitive": True},
        ]
        preserved = [ref, prod, ht, vat, ttc, qty, inv_date]

        if 1 <= idx <= 10:
            category = "simple"
            pages = [
                f"FACTURE STANDARD\nNuméro de facture : {inv_id}\nDate : {inv_date}\n"
                f"Référence de paiement {pay_ref}\nNuméro de commande : {ord_id}\n\n"
                f"Émetteur\n{company}\nSIRET : {siret}\nTVA : {vat_id}\n{email}\n\n"
                f"Client facturé\n{full_name}\n{addr}\n{city_line}\n{phone}\n\n"
                f"Détails\n{ref} | {prod} | Qté: {qty} | HT: {ht} | TVA: {vat} | TTC: {ttc}\n"
            ]
        elif 11 <= idx <= 15:
            category = "multi_address"
            alt_first = FIRST_NAMES[(idx + 4) % len(FIRST_NAMES)]
            alt_last = LAST_NAMES[(idx + 2) % len(LAST_NAMES)]
            alt_name = f"{alt_first} {alt_last}"
            alt_street = STREETS[(idx + 3) % len(STREETS)]
            alt_cp, alt_city = CITIES[(idx + 5) % len(CITIES)]
            entities.extend([
                {"text": alt_name, "type": "PERSON", "sensitive": True},
                {"text": alt_street, "type": "ADDRESS", "sensitive": True},
                {"text": f"{alt_cp} {alt_city}", "type": "ADDRESS", "sensitive": True},
            ])
            pages = [
                f"FACTURE MULTI-ADRESSES\nFacture {inv_id} | Commande {ord_id} | Date {inv_date}\n"
                f"Référence de paiement {pay_ref}\n\n"
                f"Vendu par\n{company}\n{addr}\n{city_line}\nSIRET {siret} | TVA {vat_id}\n\n"
                f"Adresse de facturation\n{full_name}\n{addr}\n{city_line}\n{email}\n\n"
                f"Adresse de livraison\n{alt_name}\n{alt_street}\n{alt_cp} {alt_city}\n{phone}\n\n"
                f"Produit : {ref} - {prod} | Qté {qty} | HT {ht} | TVA {vat} | TTC {ttc}\n"
            ]
        elif 16 <= idx <= 20:
            category = "mixed_case"
            upper_name = full_name.upper()
            lower_addr = addr.lower()
            entities.extend([
                {"text": upper_name, "type": "PERSON", "sensitive": True},
                {"text": lower_addr, "type": "ADDRESS", "sensitive": True},
            ])
            pages = [
                f"FACTURE CLIENT\nNuméro : {inv_id} | Date : {inv_date}\n"
                f"Commande : {ord_id} | Référence de paiement {pay_ref}\n\n"
                f"{upper_name}\n{lower_addr}\n{city_line.upper()}\n\n"
                f"Adresse de facturation\n{full_name}\n{addr}\n{city_line}\n{email} | {phone}\n\n"
                f"Fournisseur\n{company}\nSIRET : {siret}\nTVA : {vat_id}\n\n"
                f"Prestation : {ref} {prod} | Qté {qty} | {ht} HT | TVA {vat} | {ttc} TTC\n"
            ]
        elif 21 <= idx <= 23:
            category = "legal_forms"
            intl_forms = ["Nordic Systems GmbH", "Global Trade Ltd.", "Benelux Cloud B.V."]
            intl_org = intl_forms[idx - 21]
            entities.append({"text": intl_org, "type": "ORG", "sensitive": True})
            pages = [
                f"FACTURE INTERNATIONALE\nDate : {inv_date} | Facture : {inv_id} | Cmd : {ord_id}\n"
                f"Référence de paiement {pay_ref}\n\n"
                f"Prestataire : {company}\nPartenaire : {intl_org}\nSIRET : {siret} | TVA : {vat_id}\n"
                f"Contact : {full_name} ({email} / {phone})\nSiège : {addr}, {city_line}\n\n"
                f"Ligne : {ref} | {prod} | Qté {qty} | HT {ht} | TVA {vat} | TTC {ttc}\n"
            ]
        elif 24 <= idx <= 26:
            category = "marketplace_multipage"
            pages = [
                f"Facture Marketplace\nDate : {inv_date}\nNuméro de la facture {inv_id}\n"
                f"Numéro de la commande {ord_id}\nRéférence de paiement {pay_ref}\n\n"
                f"Adresse de facturation\n{full_name}\n{addr}\n{city_line}\n{email}\n\n"
                f"Vendu par\n{company}\nSIRET : {siret}\nTVA : {vat_id}\n{phone}\nPage 1 de 2\n",
                f"Facture Marketplace - Suite\nNuméro de la facture {inv_id}\n"
                f"Détails : {ref} | {prod} | Qté {qty} | HT {ht} | TVA {vat} | TTC {ttc}\n"
                f"TVA déclarée par {company} ({vat_id})\nPage 2 de 2\n"
            ]
        elif 27 <= idx <= 28:
            category = "unlabelled_header"
            pages = [
                f"{full_name}\n{addr}\n{city_line}\n{phone}\n{email}\n\n"
                f"FACTURE {inv_id} DU {inv_date}\nCommande {ord_id} | Référence de paiement {pay_ref}\n"
                f"{company} - SIRET {siret} - TVA {vat_id}\n"
                f"Article {ref} : {prod} x{qty} | {ht} HT | TVA {vat} | {ttc} TTC\n"
            ]
        else:
            category = "layout_linebreaks"
            pages = [
                f"FACTURE\t{inv_id}\nDate:\t{inv_date}\nCommande:\t{ord_id}\n"
                f"Référence de paiement {pay_ref}\n\n"
                f"Client:\n  {full_name}\n  {addr}\n  {city_line}\n  {email}\n  {phone}\n\n"
                f"Fournisseur:\n  {company}\n  SIRET\n  {siret}\n  TVA\n  {vat_id}\n\n"
                f"Détail\n  {ref}\n  {prod}\n  Qté: {qty}\n  HT: {ht}\n  TVA: {vat}\n  TTC: {ttc}\n"
            ]

        pdf_path = save_pdf(fn, pages)
        # Vérifier l'extraction réelle PyMuPDF pour valider le ground truth
        doc = pymupdf.open(pdf_path)
        extracted = "\n".join(p.get_text() for p in doc).strip()
        doc.close()

        missing_in_pdf = [e["text"] for e in entities if e["text"] not in extracted]
        missing_preserved = [p for p in preserved if p not in extracted]

        gt_obj = {
            "document": fn,
            "category": category,
            "pages": len(pages),
            "expected_entities": entities,
            "preserved_terms": preserved,
            "validation": {
                "missing_entities_in_extracted_text": missing_in_pdf,
                "missing_preserved_in_extracted_text": missing_preserved,
                "valid": len(missing_in_pdf) == 0 and len(missing_preserved) == 0,
            },
        }
        with open(os.path.join(GT_DIR, fn.replace(".pdf", ".json")), "w", encoding="utf-8") as f:
            json.dump(gt_obj, f, ensure_ascii=False, indent=2)
        specs.append(gt_obj)

    # Créer aussi 2 templates de test dans tests/fixtures/templates/ (sans toucher gabarits/ de prod)
    tpl_simple = {
        "template_name": "synthetic_standard",
        "required_keywords": ["FACTURE STANDARD", "Client facturé"],
        "after_label_blocks": [
            {"label": "Émetteur", "num_lines": 1, "type": "ORG_BLOCK"},
            {"label": "Client facturé", "num_lines": 3, "type": "ADDRESS_BLOCK"},
        ],
    }
    tpl_multi = {
        "template_name": "synthetic_multi_address",
        "required_keywords": ["FACTURE MULTI-ADRESSES", "Adresse de livraison"],
        "after_label_blocks": [
            {"label": "Vendu par", "num_lines": 3, "type": "ORG_BLOCK"},
            {"label": "Adresse de facturation", "num_lines": 3, "type": "ADDRESS_BLOCK"},
            {"label": "Adresse de livraison", "num_lines": 3, "type": "ADDRESS_BLOCK"},
        ],
    }
    with open(os.path.join(TPL_DIR, "synthetic_standard.json"), "w", encoding="utf-8") as f:
        json.dump(tpl_simple, f, ensure_ascii=False, indent=2)
    with open(os.path.join(TPL_DIR, "synthetic_multi_address.json"), "w", encoding="utf-8") as f:
        json.dump(tpl_multi, f, ensure_ascii=False, indent=2)

    total_entities = sum(len(s["expected_entities"]) for s in specs)
    total_pages = sum(s["pages"] for s in specs)
    invalid = [s["document"] for s in specs if not s["validation"]["valid"]]
    summary = {
        "total_pdfs": len(specs),
        "total_pages": total_pages,
        "total_expected_entities": total_entities,
        "invalid_ground_truth_docs": invalid,
        "by_category_counts": {},
    }
    for s in specs:
        c = s["category"]
        summary["by_category_counts"][c] = summary["by_category_counts"].get(c, 0) + 1

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    build_invoices()
