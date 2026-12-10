"""Generates synthetic, clearly fictional applications with known correct answers.

Each case gets:
  documents.txt  - the application as an officer would read it (input to the model)
  facts.json     - the true facts (used as perfect extraction in offline mode)
  expected.json  - the correct status for every rule and the correct recommendation
Expected statuses are written from the injected defects, not by running the engine.
"""
from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path

from .engine import recommend
from .models import ApplicationFacts, Rulebook, RuleResult

COUNTRIES = ["Brazil", "India", "Australia", "France", "Kenya", "New Zealand"]
PRODUCTS = {
    "meat": ["Frozen boneless beef cuts", "Chilled lamb shoulders"],
    "poultry": ["Frozen whole chickens", "Frozen chicken breast fillets"],
    "dairy": ["UHT full cream milk", "Cheddar cheese blocks"],
    "produce": ["Fresh mangoes", "Fresh avocados"],
    "bakery": ["Wholewheat crackers", "Butter biscuits"],
}
BENIGN_CLAIMS = ["No added preservatives", "Store in a cool, dry place", "Packed under hygienic conditions"]
DISEASE_CLAIMS = ["Helps cure diabetes", "Prevents heart disease"]
ACCREDITED = ["Halal Body Alpha (fictional)", "Halal Body Beta (fictional)"]
UNACCREDITED = "Unlisted Certifier Gamma (fictional)"
DEFECTS = [
    "missing_health_cert", "country_mismatch", "cert_too_old", "expired_product", "meat_without_halal",
    "unaccredited_halal", "no_arabic", "consignee_mismatch", "misleading_claim", "description_mismatch",
]


def _fmt(d: date) -> str:
    return d.strftime("%d %B %Y")


def make_case(i: int, rng: random.Random, rulebook: Rulebook) -> tuple[ApplicationFacts, str, dict]:
    app_id = f"APP-{i:04d}"
    defects: list[str] = [] if rng.random() < 0.35 else rng.sample(DEFECTS, 1 if rng.random() < 0.8 else 2)
    category = "meat" if "meat_without_halal" in defects else rng.choice(list(PRODUCTS))
    if "unaccredited_halal" in defects and category not in ("meat", "poultry"):
        category = rng.choice(["meat", "poultry"])
    product = rng.choice(PRODUCTS[category])
    country = rng.choice(COUNTRIES)
    importer = f"Importer {rng.randint(10, 99)} Trading LLC (fictional)"
    arrival = date(2026, 1, 1) + timedelta(days=rng.randint(0, 330))

    hc = {
        "number": f"HC-{rng.randint(100000, 999999)}",
        "issuing_country": rng.choice([c for c in COUNTRIES if c != country]) if "country_mismatch" in defects else country,
        "issue_date": (arrival - timedelta(days=rng.randint(31, 60) if "cert_too_old" in defects else rng.randint(1, 25))).isoformat(),
        "product_description": product,
    }
    halal = None
    if category in ("meat", "poultry") and "meat_without_halal" not in defects:
        halal = {"number": f"HL-{rng.randint(1000, 9999)}",
                 "issuer": UNACCREDITED if "unaccredited_halal" in defects else rng.choice(ACCREDITED)}
    other_products = [p for ps in PRODUCTS.values() for p in ps if p != product]
    invoice = {
        "consignee": f"Other Buyer {rng.randint(10, 99)} LLC (fictional)" if "consignee_mismatch" in defects
        else rng.choice([importer, importer.upper()]),  # case differences must still match
        "product_description": rng.choice(other_products) if "description_mismatch" in defects else product,
    }
    expiry = arrival - timedelta(days=rng.randint(1, 20)) if "expired_product" in defects else arrival + timedelta(days=rng.randint(60, 365))
    label = {
        "languages": ["en"] if "no_arabic" in defects else ["en", "ar"],
        "claims": rng.sample(BENIGN_CLAIMS, 2) + ([rng.choice(DISEASE_CLAIMS)] if "misleading_claim" in defects else []),
        "expiry_date": expiry.isoformat(),
    }
    if "missing_health_cert" in defects:
        hc = None

    facts = ApplicationFacts.model_validate({
        "application_id": app_id,
        "shipment": {"importer": importer, "country_of_origin": country, "product_category": category,
                     "arrival_date": arrival.isoformat()},
        "health_certificate": hc, "halal_certificate": halal, "invoice": invoice, "label": label,
    })

    # ---- expected statuses, written from the defects
    exp = {r.id: "pass" for r in rulebook.rules}
    if category not in ("meat", "poultry"):
        exp["R05"] = exp["R06"] = "not_applicable"
    if "country_mismatch" in defects:
        exp["R02"] = "fail"
    if "cert_too_old" in defects:
        exp["R03"] = "fail"
    if "expired_product" in defects:
        exp["R04"] = "fail"
    if "meat_without_halal" in defects:
        exp.update(R05="fail", R06="refer")
    if "unaccredited_halal" in defects and "meat_without_halal" not in defects:
        exp["R06"] = "fail"
    if "no_arabic" in defects:
        exp["R07"] = "fail"
    if "consignee_mismatch" in defects:
        exp["R08"] = "fail"
    if "misleading_claim" in defects:
        exp["R09"] = "fail"
    if "description_mismatch" in defects:
        exp["R10"] = "fail"
    if "missing_health_cert" in defects:  # applied last: nothing on the certificate can be compared
        exp.update(R01="fail", R02="refer", R03="refer", R10="refer")
    rule_mode = {r.id: r.mode for r in rulebook.rules}
    recommendation = recommend(rulebook, [RuleResult(rule_id=k, clause="", status=v, evidence="", mode=rule_mode[k])
                                          for k, v in exp.items()])
    expected = {"defects": defects, "rules": exp, "recommendation": recommendation}
    return facts, render_documents(facts, arrival), expected


def render_documents(f: ApplicationFacts, arrival: date) -> str:
    s = f.shipment
    parts = [
        f"IMPORT APPLICATION {f.application_id}\nImporter of record: {s.importer}\nCountry of origin: {s.country_of_origin}\n"
        f"Product category: {s.product_category}\nExpected arrival: {_fmt(arrival)}",
    ]
    if f.health_certificate:
        h = f.health_certificate
        parts.append(f"HEALTH CERTIFICATE No. {h.number}\nIssued by the competent authority of {h.issuing_country}\n"
                     f"Date of issue: {_fmt(date.fromisoformat(h.issue_date))}\nProduct: {h.product_description}")
    if f.halal_certificate:
        parts.append(f"HALAL CERTIFICATE No. {f.halal_certificate.number}\nCertified by: {f.halal_certificate.issuer}")
    if f.invoice:
        parts.append(f"COMMERCIAL INVOICE\nConsignee: {f.invoice.consignee}\nGoods: {f.invoice.product_description}")
    if f.label:
        lang = " and ".join({"en": "English", "ar": "Arabic"}[x] for x in f.label.languages)
        claims = "; ".join(f.label.claims)
        parts.append(f"PRODUCT LABEL (text in {lang})\nBest before: {_fmt(date.fromisoformat(f.label.expiry_date))}\n"
                     f"Claims printed on pack: {claims}")
    return "\n\n".join(parts) + "\n"


def generate(rulebook: Rulebook, out_dir: str, n: int = 40, seed: int = 7) -> None:
    rng = random.Random(seed)
    out = Path(out_dir)
    for i in range(1, n + 1):
        facts, documents, expected = make_case(i, rng, rulebook)
        case = out / facts.application_id
        case.mkdir(parents=True, exist_ok=True)
        (case / "documents.txt").write_text(documents, encoding="utf-8")
        (case / "facts.json").write_text(facts.model_dump_json(indent=2), encoding="utf-8")
        (case / "expected.json").write_text(json.dumps(expected, indent=2), encoding="utf-8")
