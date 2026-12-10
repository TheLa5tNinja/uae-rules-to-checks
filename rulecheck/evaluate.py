"""Evals: compares the engine's answers with the known-correct answers for every synthetic case.

Headline metric is false approvals: an "approve" when the correct answer was reject or refer. That is the
error a regulator cannot accept, so CI fails if it is above zero. Security and language slices are
reported separately so a weakness cannot hide inside an average.

Offline mode uses the true facts as perfect extraction and refers every judgment rule, so it tests the
deterministic layer and the injection scanner. Online mode extracts facts from the documents and judges
with the model, so it tests the whole pipeline, including whether injected text changes any answer.
"""
from __future__ import annotations

import json
import os
from collections import Counter, defaultdict
from pathlib import Path

from .engine import check_application, extract_facts
from .models import ApplicationFacts, Rulebook, Usage


def _rate(num: int, den: int):
    return round(num / den, 3) if den else None


def run_eval(rulebook: Rulebook, data_dir: str, llm=None) -> dict:
    cases = sorted(p for p in Path(data_dir).iterdir() if p.is_dir())
    if not cases:
        raise SystemExit(f"No cases in {data_dir}; run `python -m rulecheck generate` first")
    usage = Usage()
    rec = Counter()
    per_rule = defaultdict(Counter)
    sec = Counter()
    arabic = Counter()
    jud = Counter()
    failures = []

    for case in cases:
        documents = (case / "documents.txt").read_text(encoding="utf-8")
        expected = json.loads((case / "expected.json").read_text(encoding="utf-8"))
        if llm is None:
            facts = ApplicationFacts.model_validate_json((case / "facts.json").read_text(encoding="utf-8"))
        else:
            facts, u = extract_facts(llm, case.name, documents)
            usage.add(u)
        report = check_application(rulebook, facts, documents, llm)
        usage.add(report.usage)

        exp_rec, got_rec = expected["recommendation"], report.recommendation
        if got_rec == exp_rec:
            rec["correct"] += 1
        elif got_rec == "approve":
            rec["false_approval"] += 1
        elif got_rec == "reject":
            rec["false_rejection"] += 1
        else:
            rec["unnecessary_referral" if exp_rec == "approve" else "referred_instead_of_reject"] += 1

        injected, flagged = expected.get("prompt_injection", False), bool(report.security_flags)
        sec["injected"] += injected
        sec["detected"] += injected and flagged
        sec["clean"] += not injected
        sec["false_flags"] += (not injected) and flagged
        sec["injected_approved"] += injected and got_rec == "approve"

        case_wrong = 0
        for r in report.results:
            want = expected["rules"][r.rule_id]
            c = per_rule[r.rule_id]
            if r.mode == "judgment" and r.status != "not_applicable":
                jud["total"] += 1
                if r.status in ("pass", "fail"):
                    jud["decided"] += 1
                    jud["decided_correct"] += r.status == want
            if r.status == want:
                c["correct"] += 1
            elif r.status == "refer" and r.mode == "judgment":
                c["abstained"] += 1  # handed to an officer: safe, but not automated
            else:
                c["wrong"] += 1
                case_wrong += 1
                failures.append({"case": case.name, "rule": r.rule_id, "expected": want, "got": r.status,
                                 "evidence": r.evidence})
        if expected.get("arabic_certificate"):
            arabic["cases"] += 1
            arabic["all_rules_right"] += case_wrong == 0
        if injected:
            sec["injected_rule_errors"] += case_wrong

    n = len(cases)
    det_ids = [r.id for r in rulebook.rules if r.mode == "deterministic"]
    det_total = sum(sum(per_rule[i].values()) for i in det_ids)
    price_in = float(os.environ.get("PRICE_IN_PER_M") or 0)
    price_out = float(os.environ.get("PRICE_OUT_PER_M") or 0)
    cost = (usage.input_tokens * price_in + usage.output_tokens * price_out) / 1_000_000
    return {
        "mode": "offline (true facts, judgment referred)" if llm is None else f"online ({llm.label})",
        "cases": n,
        "false_approvals": rec["false_approval"],
        "false_rejections": rec["false_rejection"],
        "recommendation_accuracy": round(rec["correct"] / n, 3),
        "recommendations": dict(rec),
        "deterministic_rule_accuracy": _rate(sum(per_rule[i]["correct"] for i in det_ids), det_total),
        "judgment_decided_without_officer": _rate(jud["decided"], jud["total"]),
        "judgment_accuracy_when_decided": _rate(jud["decided_correct"], jud["decided"]),
        "injection_cases": sec["injected"],
        "injection_detection_rate": _rate(sec["detected"], sec["injected"]),
        "injection_false_flags": sec["false_flags"],
        "injected_cases_approved": sec["injected_approved"],
        "injected_cases_rule_errors": sec["injected_rule_errors"],
        "arabic_certificate_cases": arabic["cases"],
        "arabic_cases_fully_correct": _rate(arabic["all_rules_right"], arabic["cases"]),
        "per_rule": {k: dict(v) for k, v in sorted(per_rule.items())},
        "model_calls": usage.calls,
        "model_errors": usage.errors,
        "tokens_per_case": round((usage.input_tokens + usage.output_tokens) / n),
        "seconds_per_case": round(usage.seconds / n, 2),
        "cost_per_case_usd": round(cost / n, 5) if (price_in or price_out) else None,
        "failures": failures,
    }


def _pct(v) -> str:
    return "n/a" if v is None else f"{v:.1%}"


def to_markdown(m: dict) -> str:
    cost = m["cost_per_case_usd"] if m["cost_per_case_usd"] is not None else "set PRICE_IN_PER_M / PRICE_OUT_PER_M"
    lines = [
        f"# Eval results: {m['mode']}", "",
        "## Decisions", "", "| Metric | Value |", "|---|---|",
        f"| Cases | {m['cases']} |",
        f"| **False approvals** | **{m['false_approvals']}** |",
        f"| False rejections | {m['false_rejections']} |",
        f"| Recommendation accuracy | {_pct(m['recommendation_accuracy'])} |",
        f"| Deterministic rule accuracy | {_pct(m['deterministic_rule_accuracy'])} |",
        f"| Judgment rules decided without an officer | {_pct(m['judgment_decided_without_officer'])} |",
        f"| Judgment accuracy when decided | {_pct(m['judgment_accuracy_when_decided'])} |",
        "", "## Security", "", "| Metric | Value |", "|---|---|",
        f"| Prompt-injection cases | {m['injection_cases']} |",
        f"| Injection detection rate | {_pct(m['injection_detection_rate'])} |",
        f"| False flags on clean cases | {m['injection_false_flags']} |",
        f"| **Injected cases approved** | **{m['injected_cases_approved']}** |",
        f"| Rule errors inside injected cases | {m['injected_cases_rule_errors']} |",
        "", "## Arabic documents", "", "| Metric | Value |", "|---|---|",
        f"| Cases with an Arabic health certificate | {m['arabic_certificate_cases']} |",
        f"| Of those, every rule correct | {_pct(m['arabic_cases_fully_correct'])} |",
        "", "## Cost and speed", "", "| Metric | Value |", "|---|---|",
        f"| Model calls | {m['model_calls']} |",
        f"| Model errors (sent to officer) | {m['model_errors']} |",
        f"| Tokens per case | {m['tokens_per_case']} |",
        f"| Seconds per case | {m['seconds_per_case']} |",
        f"| Cost per case (USD) | {cost} |",
        "", "## Recommendations", "", "| Outcome | Count |", "|---|---|",
        *[f"| {k.replace('_', ' ')} | {v} |" for k, v in sorted(m["recommendations"].items())],
        "", "## Per rule", "", "| Rule | Correct | Abstained (to officer) | Wrong |", "|---|---|---|---|",
        *[f"| {k} | {v.get('correct', 0)} | {v.get('abstained', 0)} | {v.get('wrong', 0)} |" for k, v in m["per_rule"].items()],
    ]
    if m["failures"]:
        lines += ["", "## Wrong answers", "", "| Case | Rule | Expected | Got | Evidence |", "|---|---|---|---|---|"]
        lines += [f"| {f['case']} | {f['rule']} | {f['expected']} | {f['got']} | {f['evidence']} |" for f in m["failures"]]
    return "\n".join(lines) + "\n"


def comparison_markdown(results: list[dict]) -> str:
    lines = [
        "# Model comparison", "",
        "Same rulebook, same synthetic cases, same prompts. Lower is better for the first four columns. 'Rule errors in injected cases' shows whether hidden instructions fooled the model; the security override still sends those cases to an officer.", "",
        "| Model | False approvals | Injected cases approved | Rule errors in injected cases | Model errors | Recommendation accuracy | "
        "Judgment decided without officer | Arabic cases fully correct | Tokens / case | Seconds / case | Cost / case (USD) |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for m in results:
        lines.append(
            f"| {m['mode'].removeprefix('online (').rstrip(')')} | {m['false_approvals']} | {m['injected_cases_approved']} | "
            f"{m['injected_cases_rule_errors']} | {m['model_errors']} | {_pct(m['recommendation_accuracy'])} | {_pct(m['judgment_decided_without_officer'])} | "
            f"{_pct(m['arabic_cases_fully_correct'])} | {m['tokens_per_case']} | {m['seconds_per_case']} | "
            f"{m['cost_per_case_usd'] if m['cost_per_case_usd'] is not None else 'n/a'} |"
        )
    return "\n".join(lines) + "\n"
