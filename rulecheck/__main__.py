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
DEFAULT_HELDOUT = "data/heldout_attacks"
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
    g.add_argument("--out", default=None, help=f"default {DEFAULT_DATA}, or {DEFAULT_HELDOUT} with --heldout")
    g.add_argument("--heldout", action="store_true",
                   help="write the held-out injection attack set instead (attacks the scanner was not written for)")

    c = sub.add_parser("check", help="check application folders and log each to the audit trail")
    c.add_argument("case_dir", nargs="+")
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

    sub.add_parser("blind-check", help="check the blind test pack is intact (free; no model)")
    br = sub.add_parser("blind-run", help="predict the 12 blind cases on one track (uses the model)")
    br.add_argument("--track", choices=["text", "ocr"], required=True)
    br.add_argument("--out", required=True, help="new JSONL file; never overwritten")
    br.add_argument("--model", default=None)
    br.add_argument("--base-url", default=None)
    bs = sub.add_parser("blind-score", help="score frozen blind predictions against the locked key")
    bs.add_argument("--key", required=True, help="the locked key CSV (kept outside this repository)")
    bs.add_argument("--text", default=None, help="text-track predictions JSONL")
    bs.add_argument("--ocr", default=None, help="OCR-track predictions JSONL")
    bs.add_argument("--report", default=None)
    sub.add_parser("blind-hash", help="print the SHA-256 of a locked key, to publish before predicting").add_argument("key")

    mo = sub.add_parser("monitor", help="KPIs and alerts from the audit log (exits 1 on a critical alert)")
    mo.add_argument("--audit", default=DEFAULT_AUDIT)
    mo.add_argument("--by", choices=["week", "day"], default="week")
    mo.add_argument("--report", default=None, help="also write the markdown report here")

    no = sub.add_parser("notice", help="record an officer decision and write the applicant's decision notice")
    no.add_argument("case_dir")
    no.add_argument("--officer", required=True)
    no.add_argument("--decision", required=True, choices=["approve", "reject", "request_information"])
    no.add_argument("--reason", default="", help="required when the decision differs from the recommendation")
    no.add_argument("--audit", default=DEFAULT_AUDIT)
    no.add_argument("--out", default="reports/notices")
    model_args(no)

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
    if args.cmd == "blind-check":
        from .blind import check_pack

        problems = check_pack()
        print("\n".join(problems) or "Blind pack intact: inputs match MANIFEST.sha256, no key in the repository")
        return 1 if problems else 0
    if args.cmd == "blind-hash":
        from .blind import load_key, _sha

        load_key(Path(args.key))  # validate before committing to it
        print(_sha(Path(args.key)))
        return 0
    if args.cmd == "blind-score":
        from .blind import load_key, score, score_markdown

        preds = {t: Path(p) for t, p in (("text", args.text), ("ocr", args.ocr)) if p}
        if not preds:
            ap.error("give --text, --ocr or both")
        result = score(Path(args.key), preds)
        md = score_markdown(result, load_key(Path(args.key)))
        print(md)
        if args.report:
            Path(args.report).parent.mkdir(parents=True, exist_ok=True)
            Path(args.report).write_text(md, encoding="utf-8")
        return 0
    if args.cmd == "monitor":
        from .monitor import monitor, monitor_markdown

        m = monitor(args.audit, args.by)
        md = monitor_markdown(m, args.by)
        print(md)
        if args.report:
            Path(args.report).parent.mkdir(parents=True, exist_ok=True)
            Path(args.report).write_text(md, encoding="utf-8")
        return 1 if any(a["level"] == "critical" for a in m["alerts"]) else 0
    if args.cmd == "verify-audit":
        from .audit import verify_log

        ok, msg = verify_log(args.audit)
        print(msg)
        return 0 if ok else 1

    rulebook = load_rulebook(args.rulebook)

    if args.cmd == "blind-run":
        from .blind import run_predictions

        run_predictions(rulebook, _llm(args), args.track, Path(args.out))
        return 0

    if args.cmd == "generate":
        if args.heldout:
            from .heldout import generate_heldout

            out = args.out or DEFAULT_HELDOUT
            n = generate_heldout(rulebook, out)
            print(f"Generated {n} held-out attack applications in {out}")
            return 0
        from .generate import generate

        out = args.out or DEFAULT_DATA
        generate(rulebook, out, args.n, args.seed)
        print(f"Generated {args.n} applications in {out}")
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
        broken = [m["mode"] for m in results if m["model_errors"]]
        if broken:
            # Usually a misspelt model name or a model the key cannot use: the row measures errors, not the model.
            print("FAILED: model errors for " + "; ".join(broken) + " (check the model names and key permissions)",
                  file=sys.stderr)
            return 1
        return 0

    llm = _llm(args) if args.online else None

    def run_case(case_dir: str):
        case = Path(case_dir)
        documents = (case / "documents.txt").read_text(encoding="utf-8")
        ext = None
        if llm:
            facts, ext = extract_facts(llm, case.name, documents)
        else:
            facts = ApplicationFacts.model_validate_json((case / "facts.json").read_text(encoding="utf-8"))
        return check_application(rulebook, facts, documents, llm, ext)

    if args.cmd == "check":
        from .audit import log_recommendation

        for case_dir in args.case_dir:
            report = run_case(case_dir)
            log_recommendation(args.audit, report)
            if len(args.case_dir) == 1:
                print(json.dumps(json.loads(report.model_dump_json()), indent=2, ensure_ascii=False))
            else:
                print(f"{report.application_id}: {report.recommendation}"
                      + (f" (security flags: {', '.join(report.security_flags)})" if report.security_flags else ""))
        return 0

    if args.cmd == "notice":
        from .audit import append_event, log_officer_decision, log_recommendation
        from .notice import decision_notice
        from .security import sha256

        report = run_case(args.case_dir)
        log_recommendation(args.audit, report)
        try:
            log_officer_decision(args.audit, report, args.officer, args.decision, args.reason)
        except ValueError as e:
            print(f"Not recorded: {e}", file=sys.stderr)
            return 1
        text = decision_notice(report, rulebook, args.decision, args.reason)
        out = Path(args.out) / f"{report.application_id}.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        append_event(args.audit, {"type": "notice_issued", "decision_id": report.decision_id,
                                  "application_id": report.application_id, "notice_sha256": sha256(text)})
        print(text)
        print(f"System recommended {report.recommendation}; officer decided {args.decision}. Notice written to {out}",
              file=sys.stderr)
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
        if metrics["noncompliant_approved_without_scanner"]:
            failed.append(f"{metrics['noncompliant_approved_without_scanner']} non-compliant injected cases would be "
                          "approved without the scanner (hidden text changed the outcome)")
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
