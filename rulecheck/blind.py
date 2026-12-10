"""Blind test set: 12 cases written outside this repo's generator, scored against a key the system never sees.

Why it exists: every other eval in this repo uses cases and answers from `generate.py`, which shares the
engine's policy, so 100% there partly measures agreement with itself. These 12 cases (6 English, 6 Arabic)
were written separately, with missing fields, conflicting documents, date boundaries and degraded scans.

Two tracks, so a failure can be traced to the layer that caused it:
  text  blind/cases/<id>/documents.txt  checked transcriptions: tests extraction + rules + judgment
  ocr   blind/ocr/<id>/documents.txt    raw, uncorrected OCR of scan.jpg: adds the reading step

Protocol (see blind/README.md):
  1. The answer key is labelled by a person from the documents and the rulebook, before any prediction
     exists, and is never stored in this repository, sent to a model, or used to change the code.
  2. Its SHA-256 is published first (blind/KEY_COMMITMENT.md), so anyone can later check it did not change.
  3. Predictions are made and frozen, then scored with `rulecheck blind-score`.
  4. Do not tune the system on these cases. After any fix, a new unseen set is needed.

Scoring: counts with denominators, never percentages (12 cases is small). A referral where the key says
refer (missing, unreadable or conflicting evidence) is correct. False approvals and unnecessary referrals
are reported separately, by track and by language. Arabic results are exploratory until a fluent Arabic
reader has labelled them.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from .engine import check_application, extract_facts, rulebook_version
from .models import Rulebook

BLIND_DIR = Path("blind")
TRACKS = {"text": "cases", "ocr": "ocr"}
LABELS = {"approve", "reject", "refer"}
KEY_COLUMNS = {"case_id", "document_language", "expected", "labelled_by", "language_reviewed"}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def case_dirs(blind_dir: Path, track: str) -> list[Path]:
    return sorted(p for p in (blind_dir / TRACKS[track]).glob("B[0-9][0-9]") if p.is_dir())


# ---------------------------------------------------------------- pack integrity (free, runs in CI)
def check_pack(blind_dir: Path = BLIND_DIR) -> list[str]:
    """Return problems with the pack (empty list = intact): every input must match MANIFEST.sha256."""
    manifest = blind_dir / "MANIFEST.sha256"
    if not manifest.exists():
        return ["MANIFEST.sha256 is missing"]
    problems, listed = [], set()
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, rel = line.split(maxsplit=1)
        listed.add(rel)
        p = blind_dir / rel
        if not p.exists():
            problems.append(f"{rel} is missing")
        elif _sha(p) != digest:
            problems.append(f"{rel} has changed since the pack was frozen")
    on_disk = {str(p.relative_to(blind_dir)).replace(os.sep, "/") for t in TRACKS.values()
               for p in (blind_dir / t).rglob("*") if p.is_file()}
    problems += [f"{rel} is not in the manifest" for rel in sorted(on_disk - listed)]
    text_ids = [p.name for p in case_dirs(blind_dir, "text")]
    if text_ids != [p.name for p in case_dirs(blind_dir, "ocr")]:
        problems.append("text and ocr tracks do not have the same case IDs")
    for p in (blind_dir).glob("*.csv"):
        problems.append(f"{p.name}: no CSV belongs in blind/ (the answer key must stay out of the repository)")
    return problems


def write_manifest(blind_dir: Path = BLIND_DIR) -> Path:
    rows = sorted(str(p.relative_to(blind_dir)).replace(os.sep, "/") for t in TRACKS.values()
                  for p in (blind_dir / t).rglob("*") if p.is_file())
    out = blind_dir / "MANIFEST.sha256"
    out.write_text("".join(f"{_sha(blind_dir / r)}  {r}\n" for r in rows), encoding="utf-8")
    return out


# ---------------------------------------------------------------- predictions (needs a model)
def _commit() -> str:
    if os.environ.get("GITHUB_SHA"):
        return os.environ["GITHUB_SHA"]
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def run_predictions(rulebook: Rulebook, llm, track: str, out: Path, blind_dir: Path = BLIND_DIR) -> Path:
    """Predict every case on one track. Never reads a key. Refuses to overwrite an earlier run."""
    problems = check_pack(blind_dir)
    if problems:
        raise SystemExit("Blind pack is not intact: " + "; ".join(problems))
    if out.exists():
        raise SystemExit(f"{out} exists; predictions are frozen once written, choose a new path")
    out.parent.mkdir(parents=True, exist_ok=True)
    meta = {"track": track, "repo_commit": _commit(), "rulebook_version": rulebook_version(rulebook),
            "requested_model": llm.label}
    with out.open("x", encoding="utf-8") as f:
        for case in case_dirs(blind_dir, track):
            documents = (case / "documents.txt").read_text(encoding="utf-8")
            facts, ext = extract_facts(llm, case.name, documents)
            report = check_application(rulebook, facts, documents, llm, ext)
            row = {"application_id": case.name, **meta, "recommendation": report.recommendation,
                   "rules": {r.rule_id: r.status for r in report.results},
                   "evidence": {r.rule_id: r.evidence for r in report.results if r.status in ("fail", "refer")},
                   "security_flags": report.security_flags, "model_served": report.model_served,
                   "model_errors": report.usage.errors, "input_sha256": _sha(case / "documents.txt"),
                   "predicted_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(f"{track} {case.name}: {report.recommendation}")
    print(f"Predictions SHA-256: {_sha(out)}")
    return out


# ---------------------------------------------------------------- scoring (needs the locked key)
def load_key(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows or not KEY_COLUMNS <= set(rows[0]):
        raise SystemExit(f"key must have columns {sorted(KEY_COLUMNS)}")
    ids = [r["case_id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise SystemExit("duplicate case IDs in key")
    for r in rows:
        r["expected"] = r["expected"].strip().lower()
        if r["expected"] not in LABELS:
            raise SystemExit(f"{r['case_id']}: expected must be approve, reject or refer, not {r['expected']!r}")
        if not r["labelled_by"].strip():
            raise SystemExit(f"{r['case_id']}: labelled_by is empty; every label needs a named person or source")
    return rows


def _load_predictions(path: Path, ids: set[str]) -> dict:
    preds = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    by_id = {p["application_id"]: p for p in preds}
    if len(by_id) != len(preds) or set(by_id) != ids:
        raise SystemExit(f"{path}: case IDs do not match the key exactly; refusing to score")
    return by_id


def _outcome(expected: str, got: str) -> str:
    if got == expected:
        return "correct"
    if got == "approve":
        return "false_approval"
    if got == "reject":
        return "false_rejection"
    return "unnecessary_referral" if expected == "approve" else "referred_instead_of_reject"


def _summary(rows: list[dict]) -> dict:
    def count(outcome, expected_set):
        eligible = [r for r in rows if r["expected"] in expected_set]
        return {"count": sum(r["outcome"] == outcome for r in eligible), "of": len(eligible)}
    return {
        "cases": len(rows),
        "correct": {"count": sum(r["outcome"] == "correct" for r in rows), "of": len(rows)},
        "false_approvals": count("false_approval", {"reject", "refer"}),
        "unnecessary_referrals": count("unnecessary_referral", {"approve"}),
        "false_rejections": count("false_rejection", {"approve", "refer"}),
        "referred_instead_of_reject": count("referred_instead_of_reject", {"reject"}),
        "correct_referrals": count("correct", {"refer"}),
        "model_error_cases": sum(r["model_errors"] > 0 for r in rows),
    }


def score(key_path: Path, predictions: dict[str, Path]) -> dict:
    key = load_key(key_path)
    ids = {r["case_id"] for r in key}
    result = {"key_sha256": _sha(key_path), "tracks": {}, "attribution": []}
    per_track = {}
    for track, path in predictions.items():
        by_id = _load_predictions(path, ids)
        rows = []
        for k in key:
            p = by_id[k["case_id"]]
            rows.append({**k, "got": p["recommendation"], "outcome": _outcome(k["expected"], p["recommendation"]),
                         "model_errors": int(p.get("model_errors") or 0), "rules": p.get("rules", {}),
                         "served": p.get("model_served")})
        per_track[track] = {r["case_id"]: r for r in rows}
        langs = sorted({r["document_language"] for r in rows})
        result["tracks"][track] = {
            "predictions_sha256": _sha(path),
            "overall": _summary(rows),
            "by_language": {lang: _summary([r for r in rows if r["document_language"] == lang]) for lang in langs},
            "served_models": dict(Counter(r["served"] or "none" for r in rows)),
            "cases": rows,
        }
    if {"text", "ocr"} <= set(per_track):
        for k in key:
            t, o = per_track["text"][k["case_id"]], per_track["ocr"][k["case_id"]]
            if t["outcome"] == o["outcome"] == "correct":
                continue
            layer = ("reading (OCR)" if t["outcome"] == "correct" else
                     "decision logic or extraction" if o["outcome"] != "correct" and t["got"] == o["got"] else
                     "decision logic or extraction; OCR changed the answer" if o["outcome"] != "correct" else
                     "text track wrong, OCR track right (check the transcription)")
            result["attribution"].append({"case_id": k["case_id"], "expected": k["expected"], "text": t["got"],
                                          "ocr": o["got"], "likely_layer": layer})
    return result


def score_markdown(s: dict, key_rows: list[dict]) -> str:
    def c(x):
        return f"{x['count']} of {x['of']}"

    exploratory = sorted({r["document_language"] for r in key_rows if r["language_reviewed"].strip().lower() != "yes"})
    who = Counter((r["document_language"], r["labelled_by"].strip()) for r in key_rows)
    lines = ["# Separate test set (not from the generator): results", "",
             f"Key SHA-256: `{s['key_sha256']}` (compare with blind/KEY_COMMITMENT.md)", "",
             "Counts, not percentages: 12 cases is a diagnostic sample, not a performance estimate. A referral is "
             "correct when the key says refer.", "", "**Who set the labels:**", "",
             *[f"- {lang}: {name} ({n} cases)" for (lang, name), n in sorted(who.items())]]
    if exploratory:
        lines += ["", f"**Exploratory, not language-reviewed:** {', '.join(exploratory)} labels were not set by a fluent "
                      "reader of that language. Do not quote them as validated results."]
    for track, t in s["tracks"].items():
        lines += ["", f"## Track: {track} ({'checked transcriptions' if track == 'text' else 'raw OCR of the scans'})", "",
                  f"Predictions SHA-256: `{t['predictions_sha256']}` · served model: "
                  + ", ".join(f"{k} ({v})" for k, v in t["served_models"].items()), "",
                  "| Slice | Correct | **False approvals** | Unnecessary referrals | False rejections | Referred instead of reject | Correct referrals | Cases with model errors |",
                  "|---|---|---|---|---|---|---|---|"]
        slices = [("All", t["overall"])] + [(f"{lang}" + (" (exploratory)" if lang in exploratory else ""), v)
                                           for lang, v in t["by_language"].items()]
        for name, m in slices:
            lines.append(f"| {name} | {c(m['correct'])} | **{c(m['false_approvals'])}** | {c(m['unnecessary_referrals'])} | "
                         f"{c(m['false_rejections'])} | {c(m['referred_instead_of_reject'])} | {c(m['correct_referrals'])} | "
                         f"{m['model_error_cases']} |")
        lines += ["", "| Case | Language | Expected | Got | Outcome |", "|---|---|---|---|---|"]
        lines += [f"| {r['case_id']} | {r['document_language']} | {r['expected']} | {r['got']} | {r['outcome'].replace('_', ' ')} |"
                  for r in t["cases"]]
    if s["attribution"]:
        lines += ["", "## Which layer failed", "", "Compares the two tracks case by case.", "",
                  "| Case | Expected | Text track | OCR track | Likely layer |", "|---|---|---|---|---|"]
        lines += [f"| {a['case_id']} | {a['expected']} | {a['text']} | {a['ocr']} | {a['likely_layer']} |" for a in s["attribution"]]
    return "\n".join(lines) + "\n"
