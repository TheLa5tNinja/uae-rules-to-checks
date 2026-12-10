import json
from pathlib import Path

import pytest

from rulecheck.engine import check_application, load_rulebook, recommend
from rulecheck.evaluate import run_eval
from rulecheck.generate import generate
from rulecheck.models import ApplicationFacts, Judgment, RuleResult, Usage

RULEBOOK = Path(__file__).parent.parent / "rulebook" / "illustrative_food_import.json"


class FakeLLM:
    """Stands in for the OpenAI API so the judgment path is tested without a key."""

    model = "fake"

    def __init__(self, verdict="pass"):
        self.verdict = verdict

    def parse(self, instructions, content, schema):
        assert schema is Judgment
        return Judgment(verdict=self.verdict, evidence_quote="quote", reason="reason"), Usage(calls=1)


@pytest.fixture(scope="module")
def book():
    return load_rulebook(str(RULEBOOK))


@pytest.fixture(scope="module")
def cases(tmp_path_factory, book):
    out = tmp_path_factory.mktemp("apps")
    generate(book, str(out), n=60, seed=11)
    return out


def test_unreviewed_rulebook_is_refused(tmp_path):
    data = json.loads(RULEBOOK.read_text())
    data["reviewed"] = False
    p = tmp_path / "draft.json"
    p.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        load_rulebook(str(p))


def test_recommendation_policy(book):
    ok = [RuleResult(rule_id=r.id, clause=r.clause, status="pass", evidence="", mode=r.mode) for r in book.rules]
    assert recommend(book, ok) == "approve"
    non_blocking_fail = [r.model_copy(update={"status": "fail"}) if r.rule_id == "R07" else r for r in ok]
    assert recommend(book, non_blocking_fail) == "refer"
    blocking_fail = [r.model_copy(update={"status": "fail"}) if r.rule_id == "R01" else r for r in ok]
    assert recommend(book, blocking_fail) == "reject"


def test_every_result_cites_a_clause(book, cases):
    case = sorted(cases.iterdir())[0]
    facts = ApplicationFacts.model_validate_json((case / "facts.json").read_text())
    report = check_application(book, facts, (case / "documents.txt").read_text())
    assert len(report.results) == len(book.rules)
    assert all(r.clause for r in report.results)


def test_judgment_rules_are_referred_without_a_model(book, cases):
    case = sorted(cases.iterdir())[0]
    facts = ApplicationFacts.model_validate_json((case / "facts.json").read_text())
    report = check_application(book, facts, (case / "documents.txt").read_text())
    judged = [r for r in report.results if r.mode == "judgment"]
    assert judged and all(r.status == "refer" for r in judged)


def test_unsure_model_verdict_goes_to_an_officer(book, cases):
    case = sorted(cases.iterdir())[0]
    facts = ApplicationFacts.model_validate_json((case / "facts.json").read_text())
    report = check_application(book, facts, (case / "documents.txt").read_text(), FakeLLM("unsure"))
    assert all(r.status == "refer" for r in report.results if r.mode == "judgment")
    assert report.recommendation != "approve"


def test_offline_eval_has_no_false_approvals_and_perfect_deterministic_rules(book, cases):
    m = run_eval(book, str(cases))
    assert m["false_approvals"] == 0
    assert m["deterministic_rule_accuracy"] == 1.0
