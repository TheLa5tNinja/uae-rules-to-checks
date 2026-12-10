"""Officer review screen.

    pip install -r requirements-ui.txt
    streamlit run review_app.py

Shows the recommendation, any security flags, every rule with its clause and evidence, and the documents.
The officer records the final decision; overriding the system needs a reason. Everything goes to the
tamper-evident audit log.
"""
import os
from pathlib import Path

import streamlit as st

from rulecheck.audit import log_officer_decision, log_recommendation, verify_log
from rulecheck.engine import check_application, extract_facts, load_rulebook
from rulecheck.models import ApplicationFacts

st.set_page_config(page_title="Application review", layout="wide")
RULEBOOK = os.environ.get("RULEBOOK", "rulebook/illustrative_food_import.json")
DATA = Path(os.environ.get("DATA_DIR", "data/applications"))
AUDIT = os.environ.get("AUDIT_LOG", "audit/decisions.jsonl")

book = load_rulebook(RULEBOOK)
titles = {r.id: r.title for r in book.rules}

with st.sidebar:
    st.header("Officer")
    officer = st.text_input("Your name")
    use_model = st.toggle("Use the model for extraction and judgment", value=False,
                          help="Needs OPENAI_API_KEY, or OPENAI_BASE_URL for a local server")
    ok, msg = verify_log(AUDIT)
    (st.success if ok else st.error)(f"Audit log: {msg}")
    st.caption(f"Rulebook approved by {book.reviewed_by} on {book.reviewed_on}")

cases = sorted(p.name for p in DATA.iterdir() if p.is_dir()) if DATA.exists() else []
if not cases:
    st.warning("No applications found. Run `python -m rulecheck generate` first.")
    st.stop()
case_id = st.selectbox("Application", cases)
case = DATA / case_id
documents = (case / "documents.txt").read_text(encoding="utf-8")

key = f"report-{case_id}-{use_model}"
if key not in st.session_state:
    llm = None
    if use_model:
        from rulecheck.llm import LLM

        llm = LLM()
        facts, _ = extract_facts(llm, case_id, documents)
    else:
        facts = ApplicationFacts.model_validate_json((case / "facts.json").read_text(encoding="utf-8"))
    with st.spinner("Checking the application..."):
        report = check_application(book, facts, documents, llm)
    log_recommendation(AUDIT, report)
    st.session_state[key] = report
report = st.session_state[key]

colour = {"approve": "green", "reject": "red", "refer": "orange"}[report.recommendation]
st.markdown(f"### System recommendation: :{colour}[{report.recommendation.upper()}]")
if report.security_flags:
    st.error("Possible prompt injection in the documents (" + ", ".join(report.security_flags) +
             "). Treat as suspected tampering; the system will not recommend approval.")
st.caption(f"Decision {report.decision_id} · rulebook {report.rulebook_version} · "
           f"model {report.model or 'none (offline)'} · {report.checked_at}")

left, right = st.columns([3, 2])
with left:
    st.subheader("Rule by rule")
    icon = {"pass": "✅", "fail": "❌", "refer": "🟠", "not_applicable": "➖"}
    st.dataframe([{"": icon[r.status], "Rule": r.rule_id, "Title": titles[r.rule_id], "Clause": r.clause,
                   "Status": r.status, "Evidence": r.evidence} for r in report.results],
                 hide_index=True, use_container_width=True)
with right:
    st.subheader("Documents (untrusted)")
    st.text(documents)

st.subheader("Your decision")
options = ["approve", "reject", "request_information"]
default = options.index(report.recommendation) if report.recommendation in options else None
decision = st.radio("Decision", options, index=default, horizontal=True)
overriding = decision is not None and report.recommendation in ("approve", "reject") and decision != report.recommendation
reason = st.text_area("Reason" + (" (required: you are overriding the system)" if overriding else ""))
if st.button("Record decision", type="primary", disabled=decision is None):
    try:
        log_officer_decision(AUDIT, report, officer, decision, reason)
        st.success("Decision recorded in the audit log.")
    except ValueError as e:
        st.error(str(e))
