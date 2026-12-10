"""Monitoring from the audit log: turns the KPIs in DEPLOYMENT.md into a report that runs.

Reads the hash-chained audit log (it refuses to report on a log that fails verification), groups events
by week or day, and reports per period:
  - recommendations and their mix (approve / reject / refer), referral rate, security-flag rate
  - officer decisions, override rate, and every override with its reason
  - officer rejections of a system "approve": each one is a candidate false approval (a stop condition)
  - model mix: the exact snapshot(s) served, and rulebook versions in use
  - recommendations still waiting for an officer

Alerts follow the stop conditions and KPIs in DEPLOYMENT.md. `critical` alerts make the command exit
non-zero, so it can run on a schedule and page someone.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from .audit import verify_log

MAX_OVERRIDE_RATE = 0.10  # DEPLOYMENT.md: overrides tracked weekly; above this, review reasons before continuing
MAX_REFERRAL_RISE = 0.10  # referral rate rising this much period-on-period needs an explanation


def _period(ts: str, by: str) -> str:
    d = datetime.fromisoformat(ts)
    if by == "day":
        return d.date().isoformat()
    year, week, _ = d.isocalendar()
    return f"{year}-W{week:02d}"


def _rate(a: int, b: int):
    return round(a / b, 3) if b else None


def monitor(path: str | Path, by: str = "week", max_override_rate: float = MAX_OVERRIDE_RATE) -> dict:
    ok, msg = verify_log(path)
    if not ok:
        return {"audit_ok": False, "audit_message": msg, "periods": {},
                "alerts": [{"level": "critical", "period": "-", "alert": f"audit log failed verification: {msg}"}]}
    events = []
    p = Path(path)
    if p.exists():
        events = [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]

    recs = {e["decision_id"]: e for e in events if e.get("type") == "system_recommendation"}
    decided = set()
    periods: dict[str, dict] = defaultdict(lambda: {"recommendations": Counter(), "flagged": 0, "officer": Counter(),
                                                   "overrides": [], "served": Counter(), "rulebooks": Counter(),
                                                   "candidate_false_approvals": []})
    for e in events:
        per = periods[_period(e["logged_at"], by)]
        if e.get("type") == "system_recommendation":
            per["recommendations"][e["recommendation"]] += 1
            per["flagged"] += bool(e.get("security_flags"))
            per["rulebooks"][e.get("rulebook_version") or "unknown"] += 1
            for name in (e.get("model_served") or "none (offline)").split(", "):
                per["served"][name] += 1
        elif e.get("type") == "officer_decision":
            decided.add(e["decision_id"])
            per["officer"][e["decision"]] += 1
            if e.get("override"):
                per["overrides"].append({"application_id": e["application_id"], "system": e["system_recommendation"],
                                         "officer": e["decision"], "reason": e.get("reason", "")})
            if e.get("system_recommendation") == "approve" and e["decision"] == "reject":
                per["candidate_false_approvals"].append(e["application_id"])

    out, alerts = {}, []
    prev_referral, prev_served, prev_rulebooks = None, None, None
    for name in sorted(periods):
        per = periods[name]
        n_rec = sum(per["recommendations"].values())
        n_off = sum(per["officer"].values())
        referral = _rate(per["recommendations"]["refer"], n_rec)
        override = _rate(len(per["overrides"]), n_off)
        row = {
            "recommendations": n_rec, "mix": dict(per["recommendations"]), "referral_rate": referral,
            "security_flag_rate": _rate(per["flagged"], n_rec), "security_flagged": per["flagged"],
            "officer_decisions": n_off, "override_rate": override, "overrides": per["overrides"],
            "candidate_false_approvals": per["candidate_false_approvals"],
            "served_models": dict(per["served"]), "rulebook_versions": dict(per["rulebooks"]),
        }
        out[name] = row
        for app in per["candidate_false_approvals"]:
            alerts.append({"level": "critical", "period": name, "alert": f"{app}: system recommended approve, officer "
                           "rejected. Candidate false approval: stop condition in DEPLOYMENT.md, investigate before continuing"})
        if per["flagged"]:
            alerts.append({"level": "warning", "period": name,
                           "alert": f"{per['flagged']} recommendation(s) carried a security flag; check the officer saw each one"})
        if override is not None and override > max_override_rate:
            alerts.append({"level": "warning", "period": name,
                           "alert": f"override rate {override:.0%} is above {max_override_rate:.0%}; review the reasons"})
        if prev_referral is not None and referral is not None and referral - prev_referral >= MAX_REFERRAL_RISE:
            alerts.append({"level": "warning", "period": name,
                           "alert": f"referral rate rose from {prev_referral:.0%} to {referral:.0%}"})
        served = set(per["served"]) - {"none (offline)"}
        if len(served) > 1 or (prev_served and served and served != prev_served):
            alerts.append({"level": "critical", "period": name, "alert": "served model snapshot changed ("
                           + ", ".join(sorted(served)) + "); re-run evals before relying on it"})
        if len(per["rulebooks"]) > 1 or (prev_rulebooks and set(per["rulebooks"]) != prev_rulebooks):
            alerts.append({"level": "info", "period": name, "alert": "rulebook version changed ("
                           + ", ".join(sorted(per["rulebooks"])) + "); confirm it was approved and evals passed"})
        prev_referral = referral if referral is not None else prev_referral
        prev_served = served or prev_served
        prev_rulebooks = set(per["rulebooks"]) or prev_rulebooks

    pending = [r["application_id"] for d, r in recs.items() if d not in decided]
    return {"audit_ok": True, "audit_message": msg, "periods": out, "pending_officer_decision": len(pending),
            "alerts": alerts}


def monitor_markdown(m: dict, by: str = "week") -> str:
    lines = ["# Monitoring report from the audit log", "", f"Audit log: {m['audit_message']}", ""]
    if m["periods"]:
        lines += [f"| {by.title()} | Recommendations | Approve / reject / refer | Referral rate | Security flagged | "
                  "Officer decisions | Override rate | Candidate false approvals | Model snapshot served | Rulebook |",
                  "|---|---|---|---|---|---|---|---|---|---|"]
        for name, r in m["periods"].items():
            mix = r["mix"]
            lines.append(
                f"| {name} | {r['recommendations']} | {mix.get('approve', 0)} / {mix.get('reject', 0)} / {mix.get('refer', 0)} | "
                f"{_pct(r['referral_rate'])} | {r['security_flagged']} | {r['officer_decisions']} | {_pct(r['override_rate'])} | "
                f"{len(r['candidate_false_approvals'])} | {', '.join(f'{k} ({v})' for k, v in sorted(r['served_models'].items())) or '-'} | "
                f"{', '.join(sorted(r['rulebook_versions'])) or '-'} |")
        overrides = [(name, o) for name, r in m["periods"].items() for o in r["overrides"]]
        if overrides:
            lines += ["", "## Overrides and reasons", "", "| Period | Application | System | Officer | Reason |", "|---|---|---|---|---|"]
            lines += [f"| {p} | {o['application_id']} | {o['system']} | {o['officer']} | {o['reason']} |" for p, o in overrides]
        lines += ["", f"Recommendations still waiting for an officer decision: {m.get('pending_officer_decision', 0)}"]
    lines += ["", "## Alerts", ""]
    lines += [f"- **{a['level']}** ({a['period']}): {a['alert']}" for a in m["alerts"]] or ["None."]
    return "\n".join(lines) + "\n"


def _pct(v) -> str:
    return "n/a" if v is None else f"{v:.0%}"
