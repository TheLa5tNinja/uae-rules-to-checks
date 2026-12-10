"""Plain-language decision notice for the applicant (ISO/IEC 42001 Annex A.8: information for interested parties).

Built from a fixed template with no model call, so the wording is predictable, reviewable and the same for
everyone. It is only produced after an officer has recorded a decision: the system's recommendation alone
never reaches an applicant. It cites the clause and the requirement in plain words, never model output or
text copied from the applicant's own documents.

The appeal window and contact details are placeholders for the authority to set.
"""
from __future__ import annotations

from datetime import datetime, timezone

from .models import Report, Rulebook

DECISION_WORDS = {
    "approve": "Approved",
    "reject": "Rejected",
    "request_information": "More information needed",
}
REVIEW_DAYS = "[N]"  # placeholder: set by the authority


def decision_notice(report: Report, rulebook: Rulebook, decision: str, reason: str = "") -> str:
    """Notice for the applicant. `decision` is the officer's recorded decision, not the recommendation."""
    if decision not in DECISION_WORDS:
        raise ValueError(f"unknown decision {decision!r}")
    rules = {r.id: r for r in rulebook.rules}
    failed = [r for r in report.results if r.status == "fail"]
    unconfirmed = [r for r in report.results if r.status == "refer"]
    override = report.recommendation in ("approve", "reject") and decision != report.recommendation

    def item(res, finding: str) -> str:
        rule = rules[res.rule_id]
        return f"- **{rule.clause}, {rule.title}.** {rule.requirement} {finding}"

    lines = [
        f"# Decision on import application {report.application_id}", "",
        f"**Decision:** {DECISION_WORDS[decision]}  ",
        f"**Date:** {datetime.now(timezone.utc).date().isoformat()}  ",
        f"**Reference:** {report.decision_id}", "",
        "## What this means", "",
    ]
    if decision == "approve":
        lines.append("Your consignment may proceed. Every requirement we checked was met or was confirmed by an officer.")
    elif decision == "reject":
        lines.append("Your consignment cannot be accepted as submitted, for the reasons below.")
    else:
        lines.append("We need more information before we can decide. Please send corrected or additional documents "
                     "covering the points below.")

    if decision != "approve":
        reasons = [item(r, "This requirement was not met.") for r in failed]
        to_confirm = [item(r, "We could not confirm this from the documents provided.") for r in unconfirmed]
        if report.security_flags and decision == "request_information":
            to_confirm.append("- Some content in the documents could not be verified automatically and needs to be "
                              "checked by an officer.")
        if decision == "request_information":
            reasons, to_confirm = reasons + to_confirm, []
        if override and reason.strip():
            reasons.append(f"- The officer's reason: {reason.strip()}")
        if reasons:
            lines += ["", "## Reasons", "", *reasons]
        if to_confirm:
            lines += ["", "## Also check before you resubmit", "", *to_confirm]

    lines += [
        "", "## How this decision was made", "",
        "An authorised officer made this decision. Software checked your documents against the published "
        "requirements and gave the officer a recommendation with the clause and evidence for each check; the officer "
        "reviewed it and decided. No decision is made by software alone.",
        f"Rule set version: {report.rulebook_version}.",
        "", "## What you can do", "",
        f"- Ask for the decision to be reviewed within {REVIEW_DAYS} days, quoting the reference above.",
        "- Send corrected documents as a new application.",
        "- Ask for the requirements cited above in full.",
        "", "_Illustrative notice from a demonstration system. The rules and the application are fictional._",
    ]
    return "\n".join(lines) + "\n"
