"""Tamper-evident audit log (JSON Lines, hash-chained).

Every system recommendation and every officer decision is appended as one event. Each event stores the
hash of the previous event, so editing or deleting any line breaks the chain and `verify_log` reports it.
Documents are never stored in the log, only their SHA-256 hash (data minimisation).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .models import Report
from .security import sha256

GENESIS = "0" * 64


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _last_hash(path: Path) -> str:
    if not path.exists():
        return GENESIS
    last = None
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                last = line
    return json.loads(last)["hash"] if last else GENESIS


def append_event(path: str | Path, event: dict) -> dict:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    body = {"logged_at": _now(), **event, "prev_hash": _last_hash(p)}
    body["hash"] = sha256(json.dumps(body, sort_keys=True, ensure_ascii=False))
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(body, ensure_ascii=False) + "\n")
    return body


def log_recommendation(path: str | Path, report: Report) -> dict:
    return append_event(path, {
        "type": "system_recommendation",
        "decision_id": report.decision_id,
        "application_id": report.application_id,
        "recommendation": report.recommendation,
        "security_flags": report.security_flags,
        "rule_statuses": {r.rule_id: r.status for r in report.results},
        "rulebook_version": report.rulebook_version,
        "model": report.model,
        "model_served": report.model_served,
        "documents_sha256": report.documents_sha256,
    })


def log_officer_decision(path: str | Path, report: Report, officer: str, decision: str, reason: str = "") -> dict:
    if decision not in ("approve", "reject", "request_information"):
        raise ValueError(f"unknown decision {decision!r}")
    if not officer.strip():
        raise ValueError("officer name is required")
    override = report.recommendation in ("approve", "reject") and decision != report.recommendation
    if override and not reason.strip():
        raise ValueError("a reason is required when the officer's decision differs from the recommendation")
    return append_event(path, {
        "type": "officer_decision",
        "decision_id": report.decision_id,
        "application_id": report.application_id,
        "officer": officer.strip(),
        "decision": decision,
        "system_recommendation": report.recommendation,
        "override": override,
        "reason": reason.strip(),
    })


def verify_log(path: str | Path) -> tuple[bool, str]:
    """Check the hash chain. Returns (ok, message)."""
    p = Path(path)
    if not p.exists():
        return True, "no audit log yet"
    prev = GENESIS
    with p.open(encoding="utf-8") as f:
        for n, line in enumerate(f, start=1):
            if not line.strip():
                continue
            event = json.loads(line)
            stored = event.pop("hash", None)
            if event.get("prev_hash") != prev:
                return False, f"chain broken at line {n}: previous hash does not match"
            if sha256(json.dumps(event, sort_keys=True, ensure_ascii=False)) != stored:
                return False, f"line {n} has been altered"
            prev = stored
    return True, "audit log intact"
