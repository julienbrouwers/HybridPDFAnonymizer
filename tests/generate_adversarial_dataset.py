import json
import os
import pymupdf

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ADV_DIR = os.path.join(BASE_DIR, "fixtures", "adversarial")
os.makedirs(ADV_DIR, exist_ok=True)


def make_pdf(fn: str, pages: list[str], scanned: bool = False):
    path = os.path.join(ADV_DIR, fn)
    if not scanned:
        doc = pymupdf.open()
        for txt in pages:
            p = doc.new_page()
            p.insert_text((40, 50), txt, fontsize=10)
        doc.save(path)
        doc.close()
    else:
        # Générer un PDF image sans couche texte (scanné)
        tmp = pymupdf.open()
        p = tmp.new_page()
        p.insert_text((40, 50), pages[0], fontsize=12)
        pix = p.get_pixmap(dpi=150)
        tmp.close()

        img_doc = pymupdf.open()
        img_page = img_doc.new_page(width=pix.width, height=pix.height)
        img_page.insert_image(img_page.rect, pixmap=pix)
        img_doc.save(path)
        img_doc.close()
    return path


def build_adversarial():
    scenarios = []

    def add(idx, slug, pages, entities, preserved, scanned=False, note=""):
        fn = f"adv_{idx:03d}_{slug}.pdf"
        make_pdf(fn, pages, scanned=scanned)
        gt = {
            "id": f"adv_{idx:03d}",
            "slug": slug,
            "document": fn,
            "scanned": scanned,
            "note": note,
            "expected_entities": [{"text": t, "type": tp, "sensitive": True} for t, tp in entities],
            "preserved_terms": preserved,
        }
        with open(os.path.join(ADV_DIR, f"adv_{idx:03d}_{slug}.json"), "w", encoding="utf-8") as f:
            json.dump(gt, f, ensure_ascii=False, indent=2)
        scenarios.append(gt)

    # 1-10: Noms composés, accents, noms proches entreprises, produits ressemblant à des personnes
    add(1, "compound_name", ["FACTURE FAC-2026-901\nClient : Jean-Baptiste Moreau-Lefebvre\n12 Rue Bleue\n75009 Paris\nProduit : Serveur Pro | 250.00 EUR | TVA 20 %"], [("FAC-2026-901", "INVOICE_ID"), ("Jean-Baptiste Moreau-Lefebvre", "PERSON"), ("12 Rue Bleue", "ADDRESS"), ("75009 Paris", "ADDRESS")], ["Serveur Pro", "250.00 EUR", "20 %"])
    add(2, "name_like_company", ["FACTURE #FA900002\nClient : Marc Martin\nSociété : Martin & Fils SARL\ncontact@martin-fils.test\nAudit : 400.00 EUR"], [("#FA900002", "INVOICE_ID"), ("Marc Martin", "PERSON"), ("Martin & Fils SARL", "ORG"), ("contact@martin-fils.test", "EMAIL")], ["400.00 EUR"])
    add(3, "product_like_person", ["FACTURE FAC-2026-903\nClient : Claire Petit\nProduit : Fauteuil Ergonomique Jean-Paul\nProduit : Module Claire-Vue Pro\nTotal : 599.00 EUR"], [("FAC-2026-903", "INVOICE_ID"), ("Claire Petit", "PERSON")], ["Fauteuil Ergonomique Jean-Paul", "Module Claire-Vue Pro", "599.00 EUR"])
    add(4, "accented_chars", ["FACTURE #FA900004\nÉléonore Château-Gérard\nFrançois-Xavier Noël\nAllée des Chênes, 69003 Lyon\nFormation : 320.00 EUR"], [("#FA900004", "INVOICE_ID"), ("Éléonore Château-Gérard", "PERSON"), ("François-Xavier Noël", "PERSON"), ("Allée des Chênes", "ADDRESS"), ("69003 Lyon", "ADDRESS")], ["Formation", "320.00 EUR"])
    add(5, "special_chars_org", ["FACTURE FAC-2026-905\nFournisseur : O'Connor & Sons Ltd.\nClient : Société L'Étoile SAS\nPrestation : 150.00 EUR"], [("FAC-2026-905", "INVOICE_ID"), ("O'Connor & Sons Ltd.", "ORG"), ("Société L'Étoile SAS", "ORG")], ["150.00 EUR"])
    add(6, "ambiguous_commercial", ["FACTURE #FA900006\nClient : Total Energie Audit SAS\nFournisseur : Blanc Matériaux SARL\nTotal HT : 100.00 EUR | TVA 20 % | Total TTC : 120.00 EUR"], [("#FA900006", "INVOICE_ID"), ("Total Energie Audit SAS", "ORG"), ("Blanc Matériaux SARL", "ORG")], ["100.00 EUR", "20 %", "120.00 EUR"])
    add(7, "multiple_people_block", ["FACTURE FAC-2026-907\nContacts : Luc Bernard, Sophie Laurent, Paul Simon\n14 Rue Pasteur, 35000 Rennes\nLicence : 99.00 EUR"], [("FAC-2026-907", "INVOICE_ID"), ("Luc Bernard", "PERSON"), ("Sophie Laurent", "PERSON"), ("Paul Simon", "PERSON"), ("14 Rue Pasteur", "ADDRESS"), ("35000 Rennes", "ADDRESS")], ["99.00 EUR"])
    add(8, "repeated_mixed_case", ["FACTURE #FA900008\nNADIA MOREAU\nAdresse : 5 rue victor hugo\nFacturé à : Nadia Moreau\n5 RUE VICTOR HUGO\nService : 80.00 EUR"], [("#FA900008", "INVOICE_ID"), ("NADIA MOREAU", "PERSON"), ("Nadia Moreau", "PERSON"), ("5 rue victor hugo", "ADDRESS"), ("5 RUE VICTOR HUGO", "ADDRESS")], ["80.00 EUR"])
    add(9, "unlabelled_sensitive", ["Julie Robert\n22 Avenue Gambetta\n33000 Bordeaux\njulie.robert@domaine.test\nFACTURE FAC-2026-909\nAbonnement : 49.00 EUR"], [("Julie Robert", "PERSON"), ("22 Avenue Gambetta", "ADDRESS"), ("33000 Bordeaux", "ADDRESS"), ("julie.robert@domaine.test", "EMAIL"), ("FAC-2026-909", "INVOICE_ID")], ["49.00 EUR"])
    add(10, "common_first_last", ["FACTURE #FA900010\nClient : France Service\nAdresse : 1 Place Centrale, 44000 Nantes\nSupport : 75.00 EUR"], [("#FA900010", "INVOICE_ID"), ("France Service", "PERSON"), ("1 Place Centrale", "ADDRESS"), ("44000 Nantes", "ADDRESS")], ["75.00 EUR"])

    # 11-20: Adresses, téléphones internationaux, emails, formes juridiques
    add(11, "multiline_address", ["FACTURE FAC-2026-911\nClient : Thomas Michel\nBâtiment C\nEscalier 2\n18 Rue Carnot\n59000 Lille\nTotal : 110.00 EUR"], [("FAC-2026-911", "INVOICE_ID"), ("Thomas Michel", "PERSON"), ("18 Rue Carnot", "ADDRESS"), ("59000 Lille", "ADDRESS")], ["110.00 EUR"])
    add(12, "address_no_postal", ["FACTURE #FA900012\nClient : Emma Laurent\nChemin des Vignes, Lausanne\nSuisse\nPrestation : 210.00 EUR"], [("#FA900012", "INVOICE_ID"), ("Emma Laurent", "PERSON"), ("Chemin des Vignes, Lausanne", "ADDRESS")], ["210.00 EUR"])
    add(13, "intl_address_uk", ["INVOICE FAC-2026-913\nBuyer : Oliver Smith\n221B Baker Street\nLondon NW1 6XE, United Kingdom\nFee : 300.00 GBP"], [("FAC-2026-913", "INVOICE_ID"), ("Oliver Smith", "PERSON"), ("221B Baker Street", "ADDRESS")], ["300.00 GBP"])
    add(14, "intl_address_de", ["RECHNUNG #FA900014\nFirma : Muller GmbH\nFriedrichstrasse 101\n10117 Berlin, Germany\nVAT DE123456789\nSumme : 420.00 EUR"], [("#FA900014", "INVOICE_ID"), ("Muller GmbH", "ORG"), ("Friedrichstrasse 101", "ADDRESS"), ("DE123456789", "VAT_ID")], ["420.00 EUR"])
    add(15, "unusual_legal_forms", ["FACTURE FAC-2026-915\nSCI Les Oliviers\nEURL TechSud\nNordic Oy\nIberica S.L.\nMontant : 500.00 EUR"], [("FAC-2026-915", "INVOICE_ID"), ("SCI Les Oliviers", "ORG"), ("EURL TechSud", "ORG"), ("Nordic Oy", "ORG"), ("Iberica S.L.", "ORG")], ["500.00 EUR"])
    add(16, "intl_phone_uk", ["FACTURE #FA900016\nContact : Paul Simon\nTel : +44 20 7946 0958\nTotal : 90.00 EUR"], [("#FA900016", "INVOICE_ID"), ("Paul Simon", "PERSON"), ("+44 20 7946 0958", "PHONE")], ["90.00 EUR"])
    add(17, "intl_phone_be_de", ["FACTURE FAC-2026-917\nBelgique : +32 2 555 12 34\nAllemagne : +49 30 901820\nTotal : 130.00 EUR"], [("FAC-2026-917", "INVOICE_ID"), ("+32 2 555 12 34", "PHONE"), ("+49 30 901820", "PHONE")], ["130.00 EUR"])
    add(18, "email_plus_sub", ["FACTURE #FA900018\nContact : jean.dupont+facture2026@billing.sub-domain.co.uk\nTotal : 60.00 EUR"], [("#FA900018", "INVOICE_ID"), ("jean.dupont+facture2026@billing.sub-domain.co.uk", "EMAIL")], ["60.00 EUR"])
    add(19, "phone_dots_dashes", ["FACTURE FAC-2026-919\nTél 1 : 06.12.34.56.78\nTél 2 : 01-42-68-55-10\nTotal : 70.00 EUR"], [("FAC-2026-919", "INVOICE_ID"), ("06.12.34.56.78", "PHONE"), ("01-42-68-55-10", "PHONE")], ["70.00 EUR"])
    add(20, "vat_and_siret_compact", ["FACTURE #FA900020\nSIRET 81234567800019\nTVA BE0123456789\nTotal : 180.00 EUR"], [("#FA900020", "INVOICE_ID"), ("81234567800019", "SIRET"), ("BE0123456789", "VAT_ID")], ["180.00 EUR"])

    # 21-35: Structure, mise en page, placeholders, espaces, multi-pages
    add(21, "footer_only_pii", ["FACTURE FAC-2026-921\nPrestation : Audit Cloud | 800.00 EUR | TVA 20 %\n\n\nMentions : Alpha Conseil SAS - Contact : Marc Robert - marc@alpha.test - 06 99 88 77 66"], [("FAC-2026-921", "INVOICE_ID"), ("Alpha Conseil SAS", "ORG"), ("Marc Robert", "PERSON"), ("marc@alpha.test", "EMAIL"), ("06 99 88 77 66", "PHONE")], ["Audit Cloud", "800.00 EUR", "20 %"])
    add(22, "header_only_pii", ["Sophie Moreau - 06 11 22 33 44 - sophie@beta.test\n\nFACTURE #FA900022\nProduit : Routeur Pro | 120.00 EUR"], [("Sophie Moreau", "PERSON"), ("06 11 22 33 44", "PHONE"), ("sophie@beta.test", "EMAIL"), ("#FA900022", "INVOICE_ID")], ["Routeur Pro", "120.00 EUR"])
    add(23, "last_page_pii", ["FACTURE FAC-2026-923\nPage 1 : Prestation A | 100.00 EUR", "Page 2 : Prestation B | 200.00 EUR", "Page 3 : Client Luc Petit - 8 Rue Neuve, 31000 Toulouse - luc@test.fr"], [("FAC-2026-923", "INVOICE_ID"), ("Luc Petit", "PERSON"), ("8 Rue Neuve", "ADDRESS"), ("31000 Toulouse", "ADDRESS"), ("luc@test.fr", "EMAIL")], ["100.00 EUR", "200.00 EUR"])
    add(24, "multi_invoices_one_pdf", ["FACTURE #FA900024\nClient : Claire Bernard\nMontant : 50.00 EUR\n---\nFACTURE #FA900025\nClient : Marc Simon\nMontant : 75.00 EUR"], [("#FA900024", "INVOICE_ID"), ("Claire Bernard", "PERSON"), ("#FA900025", "INVOICE_ID"), ("Marc Simon", "PERSON")], ["50.00 EUR", "75.00 EUR"])
    add(25, "tabs_multiple_spaces", ["FACTURE\t\tFAC-2026-925\nClient\t:\t   Paul   Dupont\nAdresse\t:\t10   Rue   Royale,   69001   Lyon\nTotal\t:\t199.00 EUR"], [("FAC-2026-925", "INVOICE_ID"), ("Paul   Dupont", "PERSON"), ("69001   Lyon", "ADDRESS")], ["199.00 EUR"])
    add(26, "unexpected_linebreaks", ["FACTURE #FA900026\nDétail des\ntaxes : 20 %\nClient : Nadia\nLefebvre\n12 Rue\nVictor Hugo\nTotal : 140.00 EUR"], [("#FA900026", "INVOICE_ID"), ("Nadia", "PERSON"), ("Lefebvre", "PERSON")], ["20 %", "140.00 EUR"])
    add(27, "preexisting_placeholders", ["FACTURE FAC-2026-927\nCode interne : [REF_INTERNE]\nAncien tag : [PERSON_1]\nVrai client : Thomas Laurent\nTotal : 220.00 EUR"], [("FAC-2026-927", "INVOICE_ID"), ("Thomas Laurent", "PERSON")], ["[REF_INTERNE]", "[PERSON_1]", "220.00 EUR"])
    add(28, "partially_masked_values", ["FACTURE #FA900028\nClient partiel : J*** D*****\nCarte : ****-****-****-1234\nEmail complet : claire.moreau@test.fr\nTotal : 65.00 EUR"], [("#FA900028", "INVOICE_ID"), ("claire.moreau@test.fr", "EMAIL")], ["J*** D*****", "****-****-****-1234", "65.00 EUR"])
    add(29, "order_id_variations", ["FACTURE FAC-2026-929\nCommande : 403-9988776-1122334\nAutre ref : CMD900029\nTotal : 310.00 EUR"], [("FAC-2026-929", "INVOICE_ID"), ("403-9988776-1122334", "ORDER_ID"), ("CMD900029", "ORDER_ID")], ["310.00 EUR"])
    add(30, "payment_ref_newline", ["FACTURE #FA900030\nRéférence de paiement\nABC123456789XYZ\nClient : Emma Simon\nTotal : 88.00 EUR"], [("#FA900030", "INVOICE_ID"), ("ABC123456789XYZ", "PAYMENT_REF"), ("Emma Simon", "PERSON")], ["88.00 EUR"])

    # 31-49: Variations réalistes supplémentaires (quasi-identifiants, multi-lignes, doublons, etc.)
    for k in range(31, 50):
        slug = f"edge_case_{k}"
        fn_id = f"FAC-2026-{900 + k}"
        person = FIRST_LIST = ["Henri Lefèvre", "Camille Girard", "Antoine Mercier", "Chloé Garnier", "Nicolas Faure"][k % 5]
        org = ["Delta Sys SAS", "Nova Cloud SARL", "Orion Data Ltd.", "Vega Conseil GmbH", "Apex Tech B.V."][k % 5]
        mail = f"billing{k}@vendor-{k}.test"
        tel = f"06 {k:02d} {(k+10)%99:02d} {(k+20)%99:02d} {(k+30)%99:02d}"
        if k % 2 == 0:
            txt = f"FACTURE {fn_id}\nDate : 29/02/2024\nClient : {person}\nSociété : {org}\n{mail} | {tel}\nProduit Rare : Spectromètre X-{k} | 14,327.89 EUR | TVA 20 %"
            pres = ["29/02/2024", f"Spectromètre X-{k}", "14,327.89 EUR", "20 %"]
        else:
            txt = f"FACTURE {fn_id}\n{person.upper()}\n{org}\n{mail}\n{tel}\nPrestation : Support Niveau 2 | 450.00 EUR | TVA 20 %"
            pres = ["Support Niveau 2", "450.00 EUR", "20 %"]
        ents = [(fn_id, "INVOICE_ID"), (person if k % 2 == 0 else person.upper(), "PERSON"), (org, "ORG"), (mail, "EMAIL"), (tel, "PHONE")]
        add(k, slug, [txt], ents, pres)

    # 50: Scanned PDF (image only, no text layer)
    add(
        50,
        "scanned_image_only",
        ["FACTURE SCANNEE #FA900050\nClient : Jean-Luc Picard\n10 Rue Spatiale, 75001 Paris\nTotal : 999.00 EUR"],
        [("#FA900050", "INVOICE_ID"), ("Jean-Luc Picard", "PERSON"), ("10 Rue Spatiale", "ADDRESS"), ("75001 Paris", "ADDRESS")],
        ["999.00 EUR"],
        scanned=True,
        note="Image-only PDF without text layer; tests explicit OCR limitation.",
    )

    print(f"Generated {len(scenarios)} adversarial scenarios in {ADV_DIR}")


if __name__ == "__main__":
    build_adversarial()
