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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="rulecheck", description="Check applications against machine-readable rules")
    ap.add_argument("--rulebook", default=DEFAULT_RULEBOOK)
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="create synthetic applications with known answers")
    g.add_argument("--n", type=int, default=40)
    g.add_argument("--seed", type=int, default=7)
    g.add_argument("--out", default=DEFAULT_DATA)

    c = sub.add_parser("check", help="check one application folder")
    c.add_argument("case_dir")
    c.add_argument("--online", action="store_true", help="extract facts and judge with the OpenAI API")

    e = sub.add_parser("eval", help="run evals over all synthetic applications")
    e.add_argument("--data", default=DEFAULT_DATA)
    e.add_argument("--online", action="store_true")
    e.add_argument("--report", default=None, help="write a markdown report here")
    e.add_argument("--max-false-approvals", type=int, default=0)

    x = sub.add_parser("extract-rules", help="draft a rulebook from a regulation (.pdf or .txt)")
    x.add_argument("regulation")
    x.add_argument("--out", default="rulebook/extracted_draft.json")

    args = ap.parse_args(argv)

    if args.cmd == "extract-rules":
        from .extract_rules import extract_rules
        from .llm import LLM

        extract_rules(LLM(), args.regulation, args.out)
        return 0

    rulebook = load_rulebook(args.rulebook)

    if args.cmd == "generate":
        from .generate import generate

        generate(rulebook, args.out, args.n, args.seed)
        print(f"Generated {args.n} applications in {args.out}")
        return 0

    llm = None
    if getattr(args, "online", False):
        from .llm import LLM

        llm = LLM()

    if args.cmd == "check":
        case = Path(args.case_dir)
        documents = (case / "documents.txt").read_text(encoding="utf-8")
        if llm:
            facts, _ = extract_facts(llm, case.name, documents)
        else:
            facts = ApplicationFacts.model_validate_json((case / "facts.json").read_text(encoding="utf-8"))
        report = check_application(rulebook, facts, documents, llm)
        print(json.dumps(json.loads(report.model_dump_json()), indent=2))
        return 0

    if args.cmd == "eval":
        from .evaluate import run_eval, to_markdown

        metrics = run_eval(rulebook, args.data, llm)
        md = to_markdown(metrics)
        print(md)
        if args.report:
            Path(args.report).parent.mkdir(parents=True, exist_ok=True)
            Path(args.report).write_text(md, encoding="utf-8")
        if metrics["false_approvals"] > args.max_false_approvals:
            print(f"FAILED: {metrics['false_approvals']} false approvals", file=sys.stderr)
            return 1
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
