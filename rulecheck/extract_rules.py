"""Turning a published regulation into an approved rulebook, with a person accountable for every rule.

  extract-rules   the model drafts rules from the regulation; each must carry a verbatim source quote.
                  Quotes that cannot be found in the source are flagged as possible hallucinations.
  review-sheet    writes a checklist for the human reviewer: clause, quote, requirement, check, found?
  approve-rules   records the reviewer's name and date; refuses if any rule lacks a quote found in the source.
The engine will not run a rulebook without a named approver.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from .models import ApplicationFacts, Rulebook

INSTRUCTIONS = """You convert a regulation into machine-checkable rules.
Extract only requirements the text actually states. Never invent rules, limits or values.
For every rule give the exact clause reference, copy the supporting sentence verbatim into source_quote,
and restate the requirement faithfully. Use mode "deterministic" only when a plain code check over the
listed fields is enough; otherwise "judgment". For deterministic rules, use only these field paths: {fields}
Set illustrative to false, reviewed to false, and leave reviewed_by and reviewed_on null."""


def _field_paths(model=ApplicationFacts) -> list[str]:
    paths = []
    schema = model.model_json_schema()
    defs = schema.get("$defs", {})

    def walk(props: dict, pre: str):
        for name, spec in props.items():
            ref = spec.get("$ref") or next((a.get("$ref") for a in spec.get("anyOf", []) if "$ref" in a), None)
            if ref:
                walk(defs[ref.split("/")[-1]]["properties"], f"{pre}{name}.")
            else:
                paths.append(f"{pre}{name}")

    walk(schema["properties"], "")
    return paths


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def read_text(path: str) -> str:
    p = Path(path)
    if p.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        return "\n".join(page.extract_text() or "" for page in PdfReader(str(p)).pages)
    return p.read_text(encoding="utf-8")


def quotes_found(book: Rulebook, source_text: str) -> dict[str, bool]:
    src = _norm(source_text)
    return {r.id: bool(r.source_quote.strip()) and _norm(r.source_quote) in src for r in book.rules}


def extract_rules(llm, regulation_path: str, out_path: str) -> Rulebook:
    text = read_text(regulation_path)
    book, usage = llm.parse(INSTRUCTIONS.format(fields=", ".join(_field_paths())), text, Rulebook)
    book.reviewed, book.reviewed_by, book.reviewed_on = False, None, None
    for rule in book.rules:
        rule.illustrative = False
    Path(out_path).write_text(json.dumps(json.loads(book.model_dump_json()), indent=2, ensure_ascii=False), encoding="utf-8")
    missing = [k for k, ok in quotes_found(book, text).items() if not ok]
    print(f"Draft rulebook with {len(book.rules)} rules saved to {out_path} ({usage.input_tokens + usage.output_tokens} tokens).")
    if missing:
        print(f"WARNING: source quotes not found verbatim in the regulation for {', '.join(missing)}. Check or remove these rules.")
    print("Next: python -m rulecheck review-sheet", out_path, regulation_path)
    return book


def review_sheet(book_path: str, regulation_path: str, out_path: str) -> str:
    book = Rulebook.model_validate_json(Path(book_path).read_text(encoding="utf-8"))
    found = quotes_found(book, read_text(regulation_path))
    lines = [f"# Rule review: {book.source}", "",
             "Check each rule against the regulation. Correct or delete any rule that is wrong, then run "
             "`python -m rulecheck approve-rules` with your name.", "",
             "| Rule | Clause | Quote found in source | Source quote | Requirement | How it is checked | Blocking | Reviewer OK? |",
             "|---|---|---|---|---|---|---|---|"]
    for r in book.rules:
        how = r.mode if r.mode == "judgment" else f"{r.check}({r.field}{', ' + r.other_field if r.other_field else ''})"
        lines.append(f"| {r.id} | {r.clause} | {'yes' if found[r.id] else '**NO**'} | {r.source_quote} | "
                     f"{r.requirement} | {how} | {'yes' if r.blocking else 'no'} | ☐ |")
    Path(out_path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def approve_rules(book_path: str, regulation_path: str, reviewer: str) -> Rulebook:
    if not reviewer.strip():
        raise ValueError("reviewer name is required")
    p = Path(book_path)
    book = Rulebook.model_validate_json(p.read_text(encoding="utf-8"))
    missing = [k for k, ok in quotes_found(book, read_text(regulation_path)).items() if not ok]
    if missing:
        raise ValueError(f"cannot approve: source quotes not found for {', '.join(missing)}")
    book.reviewed, book.reviewed_by, book.reviewed_on = True, reviewer.strip(), date.today().isoformat()
    p.write_text(json.dumps(json.loads(book.model_dump_json()), indent=2, ensure_ascii=False), encoding="utf-8")
    return book
