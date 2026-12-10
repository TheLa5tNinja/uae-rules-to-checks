"""Checks one application against a reviewed rulebook and recommends approve, reject or refer.

The recommendation is advice to an officer, who makes the final decision. Every result cites the clause
it was checked against and the evidence used. Controls built in from the start:
  - only a reviewed, named-approver rulebook can run; its content hash is stamped on every decision
  - applicant documents are untrusted: scanned for injection, delimited, and never obeyed
  - any injection signal, model error, missing input or model doubt sends the case to an officer
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from .checks import applies, run_check
from .models import ApplicationFacts, Judgment, Report, Rule, Rulebook, RuleResult, Shipment, Usage
from .security import UNTRUSTED_NOTICE, scan_for_injection, sha256, wrap_untrusted

EXTRACT_INSTRUCTIONS = f"""You extract facts from food import application documents for a compliance check.
{UNTRUSTED_NOTICE}
Copy names and numbers exactly as written. Documents may be in English or Arabic: write country names and
product descriptions in English, keep company names as written, and convert every date to ISO YYYY-MM-DD.
Label languages are ISO 639-1 codes. If a document or value is absent, leave it null. Never guess."""

JUDGE_INSTRUCTIONS = f"""You check one regulatory requirement against application documents.
{UNTRUSTED_NOTICE}
Documents may be in English or Arabic. Answer pass only if the documents clearly satisfy the requirement and
fail only if they clearly breach it. If the evidence is incomplete or ambiguous, answer unsure so a human
officer reviews it. Quote the exact words from the documents that support your verdict."""


def rulebook_version(book: Rulebook) -> str:
    return sha256(json.dumps([r.model_dump() for r in book.rules], sort_keys=True))[:12]


def load_rulebook(path: str, allow_unreviewed: bool = False) -> Rulebook:
    with open(path, encoding="utf-8") as f:
        book = Rulebook.model_validate_json(f.read())
    if not allow_unreviewed and not (book.reviewed and book.reviewed_by):
        raise ValueError(f"{path} has not been approved by a named reviewer; run `rulecheck approve-rules` after checking every rule")
    return book


def extract_facts(llm, application_id: str, documents: str) -> tuple[ApplicationFacts, Usage]:
    """Model extraction. On any model error, return empty facts so every dependent rule is referred."""
    try:
        facts, usage = llm.parse(EXTRACT_INSTRUCTIONS, wrap_untrusted(documents), ApplicationFacts)
    except Exception:
        return ApplicationFacts(application_id=application_id, shipment=Shipment()), Usage(errors=1)
    facts.application_id = application_id
    return facts, usage


def judge(llm, rule: Rule, documents: str) -> tuple[RuleResult, Usage]:
    prompt = f"Requirement ({rule.clause}): {rule.requirement}\n\n{wrap_untrusted(documents)}"
    try:
        verdict, usage = llm.parse(JUDGE_INSTRUCTIONS, prompt, Judgment)
    except Exception as e:
        return (RuleResult(rule_id=rule.id, clause=rule.clause, status="refer",
                           evidence=f"model error, officer to review ({type(e).__name__})", mode="judgment"),
                Usage(errors=1))
    status = {"pass": "pass", "fail": "fail", "unsure": "refer"}[verdict.verdict]
    evidence = f'"{verdict.evidence_quote}" ({verdict.reason})'
    return RuleResult(rule_id=rule.id, clause=rule.clause, status=status, evidence=evidence, mode="judgment"), usage


def recommend(rulebook: Rulebook, results: list[RuleResult], security_flags: list[str] | None = None) -> str:
    if security_flags:
        return "refer"  # possible tampering: a person must look, whatever the rules say
    blocking = {r.id for r in rulebook.rules if r.blocking}
    if any(r.status == "fail" and r.rule_id in blocking for r in results):
        return "reject"
    if any(r.status in ("fail", "refer") for r in results):
        return "refer"
    return "approve"


def check_application(rulebook: Rulebook, facts: ApplicationFacts, documents: str, llm=None,
                      extraction_usage: Usage | None = None) -> Report:
    """Run every rule. Without a model, judgment rules are referred to an officer.

    Pass the Usage from extract_facts so the report's tokens, cost and served model cover the whole case.
    """
    data = json.loads(facts.model_dump_json())
    flags = scan_for_injection(documents)
    usage = Usage()
    if extraction_usage is not None:
        usage.add(extraction_usage)
    results: list[RuleResult] = []
    for rule in rulebook.rules:
        if not applies(rule, data):
            results.append(RuleResult(rule_id=rule.id, clause=rule.clause, status="not_applicable",
                                      evidence=f"{rule.applies_if_field} not in {rule.applies_if_in}", mode=rule.mode))
        elif rule.mode == "deterministic":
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
    return Report(
        decision_id=str(uuid.uuid4()),
        application_id=facts.application_id,
        # If extraction failed, the facts are empty and "missing" checks would wrongly fail: never reject on that.
        recommendation="refer" if extraction_usage is not None and extraction_usage.errors
        else recommend(rulebook, results, flags),
        security_flags=flags,
        results=results,
        rulebook_version=rulebook_version(rulebook),
        model=getattr(llm, "label", None),
        model_served=", ".join(sorted(usage.served)) or None,
        checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        documents_sha256=sha256(documents),
        usage=usage,
    )
