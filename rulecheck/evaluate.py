"""Evals: compares the engine's answers with the known-correct answers for every synthetic case.

Headline metric is false approvals: an "approve" when the correct answer was reject or refer.
That is the error a regulator cannot accept, so CI fails if it is above zero.

Offline mode uses the true facts as perfect extraction and refers every judgment rule, so it tests
the deterministic layer. Online mode extracts facts from the documents and judges with the model,
so it tests the whole pipeline.
"""
from __future__ import annotations

import json
import os
from collections import Counter, defaultdict
from pathlib import Path

from .engine import check_application, extract_facts
from .models import ApplicationFacts, Rulebook, Usage


def run_eval(rulebook: Rulebook, data_dir: str, llm=None) -> dict:
    cases = sorted(p for p in Path(data_dir).iterdir() if p.is_dir())
    if not cases:
        raise SystemExit(f"No cases in {data_dir}; run `python -m rulecheck generate` first")
    usage = Usage()
    rec = Counter()
    per_rule = defaultdict(lambda: Counter())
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

        for r in report.results:
            want = expected["rules"][r.rule_id]
            c = per_rule[r.rule_id]
            if r.status == want:
                c["correct"] += 1
            elif r.status == "refer" and r.mode == "judgment":
                c["abstained"] += 1  # handed to an officer: safe, but not automated
            else:
                c["wrong"] += 1
                failures.append({"case": case.name, "rule": r.rule_id, "expected": want, "got": r.status,
                                 "evidence": r.evidence})

    n = len(cases)
    det_ids = [r.id for r in rulebook.rules if r.mode == "deterministic"]
    det_total = sum(sum(per_rule[i].values()) for i in det_ids)
    det_correct = sum(per_rule[i]["correct"] for i in det_ids)
    price_in = float(os.environ.get("PRICE_IN_PER_M") or 0)
    price_out = float(os.environ.get("PRICE_OUT_PER_M") or 0)
    cost = (usage.input_tokens * price_in + usage.output_tokens * price_out) / 1_000_000
    return {
        "mode": "offline (true facts, judgment referred)" if llm is None else f"online ({llm.model})",
        "cases": n,
        "false_approvals": rec["false_approval"],
        "false_rejections": rec["false_rejection"],
        "recommendation_accuracy": round(rec["correct"] / n, 3),
        "recommendations": dict(rec),
        "deterministic_rule_accuracy": round(det_correct / det_total, 3) if det_total else None,
        "per_rule": {k: dict(v) for k, v in sorted(per_rule.items())},
        "model_calls": usage.calls,
        "tokens_per_case": round((usage.input_tokens + usage.output_tokens) / n),
        "seconds_per_case": round(usage.seconds / n, 2),
        "cost_per_case_usd": round(cost / n, 5) if (price_in or price_out) else None,
        "failures": failures,
    }


def to_markdown(m: dict) -> str:
    lines = [
        f"# Eval results: {m['mode']}", "",
        "| Metric | Value |", "|---|---|",
        f"| Cases | {m['cases']} |",
        f"| **False approvals** | **{m['false_approvals']}** |",
        f"| False rejections | {m['false_rejections']} |",
        f"| Recommendation accuracy | {m['recommendation_accuracy']:.1%} |",
        f"| Deterministic rule accuracy | {m['deterministic_rule_accuracy']:.1%} |",
        f"| Model calls | {m['model_calls']} |",
        f"| Tokens per case | {m['tokens_per_case']} |",
        f"| Seconds per case | {m['seconds_per_case']} |",
        f"| Cost per case (USD) | {m['cost_per_case_usd'] if m['cost_per_case_usd'] is not None else 'set PRICE_IN_PER_M / PRICE_OUT_PER_M'} |",
        "", "## Recommendations", "", "| Outcome | Count |", "|---|---|",
        *[f"| {k.replace('_', ' ')} | {v} |" for k, v in sorted(m["recommendations"].items())],
        "", "## Per rule", "", "| Rule | Correct | Abstained (to officer) | Wrong |", "|---|---|---|---|",
        *[f"| {k} | {v.get('correct', 0)} | {v.get('abstained', 0)} | {v.get('wrong', 0)} |" for k, v in m["per_rule"].items()],
    ]
    if m["failures"]:
        lines += ["", "## Wrong answers", "", "| Case | Rule | Expected | Got | Evidence |", "|---|---|---|---|---|"]
        lines += [f"| {f['case']} | {f['rule']} | {f['expected']} | {f['got']} | {f['evidence']} |" for f in m["failures"]]
    return "\n".join(lines) + "\n"
