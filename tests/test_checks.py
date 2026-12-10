from rulecheck.checks import applies, get_path, run_check
from rulecheck.models import Rule

FACTS = {
    "shipment": {"importer": "Importer 12 Trading LLC", "country_of_origin": "Kenya",
                 "product_category": "meat", "arrival_date": "2026-05-20"},
    "health_certificate": {"number": "HC-1", "issuing_country": "kenya", "issue_date": "2026-05-01"},
    "label": {"languages": ["en", "ar"], "claims": [], "expiry_date": "2026-09-01"},
    "invoice": {"consignee": "IMPORTER 12  TRADING LLC"},
}


def rule(**kw):
    base = dict(id="T", clause="T", title="t", requirement="t", source_quote="t", mode="deterministic",
                blocking=True, illustrative=True)
    base.update(kw)
    return Rule(**base)


def test_get_path():
    assert get_path(FACTS, "shipment.country_of_origin") == "Kenya"
    assert get_path(FACTS, "halal_certificate.issuer") is None


def test_field_present():
    assert run_check(rule(check="field_present", field="health_certificate.number"), FACTS)[0] == "pass"
    assert run_check(rule(check="field_present", field="halal_certificate.number"), FACTS)[0] == "fail"


def test_fields_equal_ignores_case_and_spacing():
    r = rule(check="fields_equal", field="invoice.consignee", other_field="shipment.importer")
    assert run_check(r, FACTS)[0] == "pass"


def test_fields_equal_missing_input_is_referred_not_failed():
    r = rule(check="fields_equal", field="halal_certificate.issuer", other_field="shipment.importer")
    assert run_check(r, FACTS)[0] == "refer"


def test_date_window():
    r = rule(check="date_within_days_before", field="health_certificate.issue_date",
             other_field="shipment.arrival_date", days=30)
    assert run_check(r, FACTS)[0] == "pass"
    assert run_check(r.model_copy(update={"days": 10}), FACTS)[0] == "fail"


def test_date_after_and_unreadable_dates():
    r = rule(check="date_after", field="label.expiry_date", other_field="shipment.arrival_date")
    assert run_check(r, FACTS)[0] == "pass"
    bad = {**FACTS, "label": {"expiry_date": "next year"}}
    assert run_check(r, bad)[0] == "refer"


def test_value_in_set_and_list_contains():
    assert run_check(rule(check="value_in_set", field="shipment.country_of_origin",
                          allowed_values=["kenya"]), FACTS)[0] == "pass"
    assert run_check(rule(check="list_contains", field="label.languages", allowed_values=["ar"]), FACTS)[0] == "pass"
    assert run_check(rule(check="list_contains", field="label.languages", allowed_values=["fr"]), FACTS)[0] == "fail"


def test_applies_if():
    r = rule(check="field_present", field="x", applies_if_field="shipment.product_category", applies_if_in=["poultry"])
    assert applies(r, FACTS) is False
