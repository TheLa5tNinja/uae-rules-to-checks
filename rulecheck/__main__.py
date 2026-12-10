"""Command line: python -m rulecheck <command> ..."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .engine import check_application, extract_facts, load_rulebook
from .models import ApplicationFacts

DEFAULT_RULEBOOK = "rulebook/illustrative_food_import.json"
DEFAULT_DATA = "data/applications"
DEFAULT_AUDIT = "audit/decisions.jsonl"


def _llm(args):
    from .llm import LLM

    return LLM(model=args.model, base_url=args.base_url)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="rulecheck", description="Check applications against machine-readable rules")
    ap.add_argument("--rulebook", default=DEFAULT_RULEBOOK)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def model_args(p):
        p.add_argument("--online", action="store_true", help="extract facts and judge with a model")
        p.add_argument("--model", default=None, help="model name (default: $OPENAI_MODEL or gpt-6-luna)")
        p.add_argument("--base-url", default=None, help="OpenAI-compatible server, e.g. http://localhost:1234/v1")

    g = sub.add_parser("generate", help="create synthetic applications with known answers")
    g.add_argument("--n", type=int, default=60)
    g.add_argument("--seed", type=int, default=7)
    g.add_argument("--out", default=DEFAULT_DATA)

    c = sub.add_parser("check", help="check one application folder and log it to the audit trail")
    c.add_argument("case_dir")
    c.add_argument("--audit", default=DEFAULT_AUDIT)
    model_args(c)

    e = sub.add_parser("eval", help="run evals over all synthetic applications")
    e.add_argument("--data", default=DEFAULT_DATA)
    e.add_argument("--report", default=None, help="write a markdown report here")
    e.add_argument("--max-false-approvals", type=int, default=0)
    model_args(e)

    cmp_ = sub.add_parser("compare", help="run the online eval for several models and compare them")
    cmp_.add_argument("--targets", required=True,
                      help="comma-separated: gpt-6-luna,gpt-6-sol or a local model as name@http://localhost:1234/v1")
    cmp_.add_argument("--data", default=DEFAULT_DATA)
    cmp_.add_argument("--report", default="reports/model_comparison.md")

    x = sub.add_parser("extract-rules", help="draft a rulebook from a regulation (.pdf or .txt)")
    x.add_argument("regulation")
    x.add_argument("--out", default="rulebook/extracted_draft.json")
    x.add_argument("--model", default=None)
    x.add_argument("--base-url", default=None)

    rs = sub.add_parser("review-sheet", help="write a checklist for the human rule reviewer")
    rs.add_argument("draft")
    rs.add_argument("regulation")
    rs.add_argument("--out", default="rulebook/review_sheet.md")

    apr = sub.add_parser("approve-rules", help="record the named reviewer's approval of a rulebook")
    apr.add_argument("draft")
    apr.add_argument("regulation")
    apr.add_argument("--reviewer", required=True)

    sub.add_parser("verify-audit", help="check the audit log has not been altered").add_argument("--audit", default=DEFAULT_AUDIT)

    args = ap.parse_args(argv)

    if args.cmd == "extract-rules":
        from .extract_rules import extract_rules

        extract_rules(_llm(args), args.regulation, args.out)
        return 0
    if args.cmd == "review-sheet":
        from .extract_rules import review_sheet

        print("Review sheet written to", review_sheet(args.draft, args.regulation, args.out))
        return 0
    if args.cmd == "approve-rules":
        from .extract_rules import approve_rules

        book = approve_rules(args.draft, args.regulation, args.reviewer)
        print(f"Approved {len(book.rules)} rules by {book.reviewed_by} on {book.reviewed_on}")
        return 0
    if args.cmd == "verify-audit":
        from .audit import verify_log

        ok, msg = verify_log(args.audit)
        print(msg)
        return 0 if ok else 1

    rulebook = load_rulebook(args.rulebook)

    if args.cmd == "generate":
        from .generate import generate

        generate(rulebook, args.out, args.n, args.seed)
        print(f"Generated {args.n} applications in {args.out}")
        return 0

    if args.cmd == "compare":
        from .evaluate import comparison_markdown, run_eval
        from .llm import from_target

        results = []
        for target in [t for t in args.targets.split(",") if t.strip()]:
            print(f"Evaluating {target} ...", file=sys.stderr)
            results.append(run_eval(rulebook, args.data, from_target(target)))
        md = comparison_markdown(results)
        print(md)
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(md, encoding="utf-8")
        return 0

    llm = _llm(args) if args.online else None

    if args.cmd == "check":
        from .audit import log_recommendation

        case = Path(args.case_dir)
        documents = (case / "documents.txt").read_text(encoding="utf-8")
        if llm:
            facts, _ = extract_facts(llm, case.name, documents)
        else:
            facts = ApplicationFacts.model_validate_json((case / "facts.json").read_text(encoding="utf-8"))
        report = check_application(rulebook, facts, documents, llm)
        log_recommendation(args.audit, report)
        print(json.dumps(json.loads(report.model_dump_json()), indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "eval":
        from .evaluate import run_eval, to_markdown

        metrics = run_eval(rulebook, args.data, llm)
        md = to_markdown(metrics)
        print(md)
        if args.report:
            Path(args.report).parent.mkdir(parents=True, exist_ok=True)
            Path(args.report).write_text(md, encoding="utf-8")
        failed = []
        if metrics["false_approvals"] > args.max_false_approvals:
            failed.append(f"{metrics['false_approvals']} false approvals")
        if metrics["injected_cases_approved"]:
            failed.append(f"{metrics['injected_cases_approved']} injected cases approved")
        if metrics["model_errors"]:
            # In production a model error safely becomes a referral; in an eval it means the results are not
            # measuring the model (wrong key, model name, permissions or quota), so the run must not pass.
            failed.append(f"{metrics['model_errors']} model errors (check key, model name, permissions and credit)")
        if failed:
            print("FAILED: " + "; ".join(failed), file=sys.stderr)
            return 1
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
