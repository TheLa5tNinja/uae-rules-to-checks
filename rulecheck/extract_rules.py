"""Turns a published regulation into a draft rulebook for human review.

The draft is always saved with reviewed=false. The engine refuses to use it until a person has
checked every rule against the source and set reviewed=true.
"""
from __future__ import annotations

import json
from pathlib import Path

from .models import ApplicationFacts, Rulebook

INSTRUCTIONS = """You convert a regulation into machine-checkable rules.
Extract only requirements the text actually states. Never invent rules, limits or values.
For every rule give the exact clause reference and restate the requirement faithfully.
Use mode "deterministic" only when a plain code check over the listed fields is enough; otherwise "judgment".
For deterministic rules, use only these field paths (dotted): {fields}
Set illustrative to false and reviewed to false."""


def _field_paths(model=ApplicationFacts, prefix: str = "") -> list[str]:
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

    walk(schema["properties"], prefix)
    return paths


def read_text(path: str) -> str:
    p = Path(path)
    if p.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        return "\n".join(page.extract_text() or "" for page in PdfReader(str(p)).pages)
    return p.read_text(encoding="utf-8")


def extract_rules(llm, regulation_path: str, out_path: str) -> Rulebook:
    text = read_text(regulation_path)
    book, usage = llm.parse(INSTRUCTIONS.format(fields=", ".join(_field_paths())), text, Rulebook)
    book.reviewed = False
    for rule in book.rules:
        rule.illustrative = False
    Path(out_path).write_text(json.dumps(json.loads(book.model_dump_json()), indent=2), encoding="utf-8")
    print(f"Draft rulebook with {len(book.rules)} rules saved to {out_path} ({usage.input_tokens + usage.output_tokens} tokens).")
    print("Check every rule against the source, then set \"reviewed\": true.")
    return book
