import os
import time
from anonymiser_facture import (
    DEFAULT_SAMPLE,
    apply_template,
    deanonymize,
    find_matching_template,
    load_input,
    mask_regex,
)

# Cas de test de non-régression sur l'exemple fictif fourni
CASES = [
    {
        "name": "Marketplace 2 pages (exemple)",
        "path": DEFAULT_SAMPLE,
        "must_hide": [
            "DUPONT MARC",
            "Dupont Marc",
            "Martin claire",
            "24, RUE VICTOR HUGO",
            "DS-ASE-INV-FR-2022-998877665",
            "403-1122334-5566778",
            "LU99887766",
            "xYzAbC1234567890EfGh",
        ],
        "must_keep": [
            "Tineco Floor One S5 Combo",
            "382,50",
            "20 %",
            "459,00",
            "76,50",
        ],
    }
]


def run_checks():
    t0 = time.perf_counter()
    failures = 0

    for case in CASES:
        original = load_input(case["path"])
        pre_masked, vault = mask_regex(original)
        tpl = find_matching_template(pre_masked)

        if tpl:
            masked, vault, matched = apply_template(pre_masked, vault, tpl)
            mode = f"gabarit:{tpl.get('template_name')} ({matched} champs)"
        else:
            masked = pre_masked
            mode = "regex_seules (aucun gabarit validé dans gabarits/)"

        lower = masked.lower()
        leaks = [w for w in case["must_hide"] if w.lower() in lower]
        lost = [w for w in case["must_keep"] if w.lower() not in lower]
        roundtrip_ok = (deanonymize(masked, vault) == original)

        status = "OK" if (not leaks and not lost and roundtrip_ok) else "A_COMPLETER"
        if status != "OK":
            failures += 1

        print(f"[{status}] {case['name']} -> mode={mode} | leaks={leaks} | lost={lost} | roundtrip={roundtrip_ok}")

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    print(f"\nTerminé en {elapsed_ms} ms ({len(CASES) - failures}/{len(CASES)} OK)")
    return failures


if __name__ == "__main__":
    raise SystemExit(run_checks())
