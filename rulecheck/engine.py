"""Checks one application against a reviewed rulebook and recommends approve, reject or refer.

The recommendation is advice to an officer, who makes the final decision. Every result cites
the clause it was checked against and the evidence used.
"""
from __future__ import annotations

import json

from .checks import applies, run_check
from .models import ApplicationFacts, Judgment, Report, Rule, Rulebook, RuleResult, Usage

EXTRACT_INSTRUCTIONS = """You extract facts from food import application documents.
Copy values exactly as written. Convert dates to ISO YYYY-MM-DD. Languages are ISO 639-1 codes.
If a document or value is absent, leave it null. Never guess or fill gaps."""

JUDGE_INSTRUCTIONS = """You check one regulatory requirement against application documents.
Answer pass only if the documents clearly satisfy the requirement and fail only if they clearly breach it.
If the evidence is incomplete or ambiguous, answer unsure so a human officer reviews it.
Quote the exact words from the documents that support your verdict."""


def load_rulebook(path: str, allow_unreviewed: bool = False) -> Rulebook:
    with open(path, encoding="utf-8") as f:
        book = Rulebook.model_validate_json(f.read())
    if not book.reviewed and not allow_unreviewed:
        raise ValueError(f"{path} has not been reviewed by a human; set reviewed=true after checking every rule")
    return book


def extract_facts(llm, application_id: str, documents: str) -> tuple[ApplicationFacts, Usage]:
    facts, usage = llm.parse(EXTRACT_INSTRUCTIONS, documents, ApplicationFacts)
    facts.application_id = application_id
    return facts, usage


def judge(llm, rule: Rule, documents: str) -> tuple[RuleResult, Usage]:
    prompt = f"Requirement ({rule.clause}): {rule.requirement}\n\nDocuments:\n{documents}"
    verdict, usage = llm.parse(JUDGE_INSTRUCTIONS, prompt, Judgment)
    status = {"pass": "pass", "fail": "fail", "unsure": "refer"}[verdict.verdict]
    evidence = f'"{verdict.evidence_quote}" ({verdict.reason})'
    return RuleResult(rule_id=rule.id, clause=rule.clause, status=status, evidence=evidence, mode="judgment"), usage


def recommend(rulebook: Rulebook, results: list[RuleResult]) -> str:
    blocking = {r.id for r in rulebook.rules if r.blocking}
    if any(r.status == "fail" and r.rule_id in blocking for r in results):
        return "reject"
    if any(r.status in ("fail", "refer") for r in results):
        return "refer"
    return "approve"


def check_application(
    rulebook: Rulebook,
    facts: ApplicationFacts,
    documents: str,
    llm=None,
) -> Report:
    """Run every rule. Without an LLM, judgment rules are referred to an officer."""
    data = json.loads(facts.model_dump_json())
    usage = Usage()
    results: list[RuleResult] = []
    for rule in rulebook.rules:
        if not applies(rule, data):
            results.append(RuleResult(rule_id=rule.id, clause=rule.clause, status="not_applicable",
                                      evidence=f"{rule.applies_if_field} not in {rule.applies_if_in}", mode=rule.mode))
            continue
        if rule.mode == "deterministic":
            status, evidence = run_check(rule, data)
            results.append(RuleResult(rule_id=rule.id, clause=rule.clause, status=status, evidence=evidence,
                                      mode="deterministic"))
        elif llm is None:
            results.append(RuleResult(rule_id=rule.id, clause=rule.clause, status="refer",
                                      evidence="judgment rule: no model configured, officer to review", mode="judgment"))
        else:
            result, u = judge(llm, rule, documents)
            usage.add(u)
            results.append(result)
    return Report(application_id=facts.application_id, recommendation=recommend(rulebook, results),
                  results=results, usage=usage)
