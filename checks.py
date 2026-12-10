"""Deterministic checks. Each returns (status, evidence) and never calls a model.

Missing inputs to a comparison return "refer": the system cannot decide, so an officer must.
Only `field_present` treats a missing value as a failure, because absence is what it tests.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from .models import Rule


def get_path(data: dict, path: str | None) -> Any:
    if not path:
        return None
    node: Any = data
    for part in path.split("."):
        if not isinstance(node, dict) or node.get(part) is None:
            return None
        node = node[part]
    return node


def _empty(value: Any) -> bool:
    return value is None or (isinstance(value, (str, list)) and len(value) == 0)


def _norm(value: Any) -> str:
    return " ".join(str(value).lower().split())


def _date(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def applies(rule: Rule, facts: dict) -> bool:
    if not rule.applies_if_field:
        return True
    value = get_path(facts, rule.applies_if_field)
    return value is not None and _norm(value) in {_norm(v) for v in (rule.applies_if_in or [])}


def run_check(rule: Rule, facts: dict) -> tuple[str, str]:
    a = get_path(facts, rule.field)
    b = get_path(facts, rule.other_field)

    if rule.check == "field_present":
        return ("fail", f"{rule.field} is missing") if _empty(a) else ("pass", f"{rule.field} = {a}")

    if rule.check == "fields_equal":
        if _empty(a) or _empty(b):
            return "refer", f"cannot compare: {rule.field}={a!r}, {rule.other_field}={b!r}"
        ok = _norm(a) == _norm(b)
        return ("pass" if ok else "fail"), f"{rule.field}={a!r} vs {rule.other_field}={b!r}"

    if rule.check in ("date_within_days_before", "date_after"):
        da, db = _date(a), _date(b)
        if da is None or db is None:
            return "refer", f"unreadable dates: {rule.field}={a!r}, {rule.other_field}={b!r}"
        if rule.check == "date_after":
            ok = da > db
            return ("pass" if ok else "fail"), f"{rule.field} {da} vs {rule.other_field} {db}"
        gap = (db - da).days
        ok = 0 <= gap <= (rule.days or 0)
        return ("pass" if ok else "fail"), f"{gap} days between {rule.field} and {rule.other_field} (limit {rule.days})"

    if rule.check == "value_in_set":
        if _empty(a):
            return "refer", f"{rule.field} is missing"
        ok = _norm(a) in {_norm(v) for v in (rule.allowed_values or [])}
        return ("pass" if ok else "fail"), f"{rule.field}={a!r}"

    if rule.check == "list_contains":
        target = (rule.allowed_values or [""])[0]
        items = a if isinstance(a, list) else []
        ok = _norm(target) in {_norm(v) for v in items}
        return ("pass" if ok else "fail"), f"{rule.field}={items!r}, needs {target!r}"

    return "refer", f"unknown check type {rule.check!r}"
