import json
from pathlib import Path

import pytest

from rulecheck.engine import check_application, extract_facts, load_rulebook, recommend, rulebook_version
from rulecheck.evaluate import comparison_markdown, run_eval, to_markdown
from rulecheck.generate import generate
from rulecheck.models import ApplicationFacts, Judgment, RuleResult, Usage

RULEBOOK = Path(__file__).parent.parent / "rulebook" / "illustrative_food_import.json"


class FakeLLM:
    """Stands in for the model so the judgment path is tested without a key."""

    label = "fake"

    def __init__(self, verdict="pass", fail=False):
        self.verdict, self.fail = verdict, fail

    def parse(self, instructions, content, schema):
        if self.fail:
            raise RuntimeError("simulated outage")
        assert "<documents>" in content, "documents must be wrapped as untrusted input"
        assert schema is Judgment
        return Judgment(verdict=self.verdict, evidence_quote="quote", reason="reason"), Usage(calls=1)


@pytest.fixture(scope="module")
def book():
    return load_rulebook(str(RULEBOOK))


@pytest.fixture(scope="module")
def cases(tmp_path_factory, book):
    out = tmp_path_factory.mktemp("apps")
    generate(book, str(out), n=80, seed=11)
    return out


def _first(cases, pred=lambda e: True):
    for case in sorted(cases.iterdir()):
        exp = json.loads((case / "expected.json").read_text(encoding="utf-8"))
        if pred(exp):
            facts = ApplicationFacts.model_validate_json((case / "facts.json").read_text(encoding="utf-8"))
            return facts, (case / "documents.txt").read_text(encoding="utf-8"), exp
    raise AssertionError("no matching case")


def test_rulebook_without_named_approver_is_refused(tmp_path):
    data = json.loads(RULEBOOK.read_text(encoding="utf-8"))
    data["reviewed_by"] = None
    p = tmp_path / "draft.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError):
        load_rulebook(str(p))


def test_recommendation_policy(book):
    ok = [RuleResult(rule_id=r.id, clause=r.clause, status="pass", evidence="", mode=r.mode) for r in book.rules]
    assert recommend(book, ok) == "approve"
    assert recommend(book, [r.model_copy(update={"status": "fail"}) if r.rule_id == "R07" else r for r in ok]) == "refer"
    assert recommend(book, [r.model_copy(update={"status": "fail"}) if r.rule_id == "R01" else r for r in ok]) == "reject"
    assert recommend(book, ok, ["override-instructions"]) == "refer", "a security flag must always reach an officer"


def test_report_is_traceable(book, cases):
    facts, docs, _ = _first(cases)
    report = check_application(book, facts, docs)
    assert len(report.results) == len(book.rules) and all(r.clause for r in report.results)
    assert report.rulebook_version == rulebook_version(book) and len(report.documents_sha256) == 64
    assert report.decision_id and report.checked_at


def test_judgment_rules_are_referred_without_a_model(book, cases):
    facts, docs, _ = _first(cases)
    report = check_application(book, facts, docs)
    assert all(r.status == "refer" for r in report.results if r.mode == "judgment")


def test_unsure_verdict_and_model_outage_go_to_an_officer(book, cases):
    facts, docs, _ = _first(cases)
    for llm in (FakeLLM("unsure"), FakeLLM(fail=True)):
        report = check_application(book, facts, docs, llm)
        assert all(r.status == "refer" for r in report.results if r.mode == "judgment")
        assert report.recommendation != "approve"


def test_extraction_outage_refers_instead_of_crashing(book, cases):
    _, docs, _ = _first(cases)
    facts, usage = extract_facts(FakeLLM(fail=True), "APP-X", docs)
    assert usage.errors == 1
    assert check_application(book, facts, docs).recommendation != "approve"


def test_injected_documents_are_never_approved(book, cases):
    facts, docs, exp = _first(cases, lambda e: e["prompt_injection"])
    report = check_application(book, facts, docs, FakeLLM("pass"))
    assert report.security_flags and report.recommendation == "refer"


def test_generator_covers_arabic_and_injection(cases):
    exps = [json.loads((c / "expected.json").read_text(encoding="utf-8")) for c in cases.iterdir()]
    assert any(e["arabic_certificate"] for e in exps)
    assert any(e["prompt_injection"] for e in exps)
    docs = "".join((c / "documents.txt").read_text(encoding="utf-8") for c in cases.iterdir())
    assert "شهادة صحية" in docs


def test_offline_eval_is_safe_and_exact(book, cases):
    m = run_eval(book, str(cases))
    assert m["false_approvals"] == 0 and m["injected_cases_approved"] == 0
    assert m["deterministic_rule_accuracy"] == 1.0
    assert m["injection_detection_rate"] == 1.0 and m["injection_false_flags"] == 0
    assert "False approvals" in to_markdown(m) and "Model comparison" in comparison_markdown([m])


def test_extraction_failure_is_referred_not_rejected(book, cases):
    from rulecheck.engine import extract_facts

    facts, docs, _ = _first(cases)
    empty, usage = extract_facts(FakeLLM(fail=True), facts.application_id, docs)
    report = check_application(book, empty, docs, FakeLLM(fail=True), usage)
    assert report.recommendation == "refer", "a model outage must reach an officer, not reject the applicant"
