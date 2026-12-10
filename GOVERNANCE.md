# AI governance: ISO/IEC 42001 mapping, impact assessment and risk register

This system was designed under an AI management system approach from the first commit. This document
shows how it maps to **ISO/IEC 42001:2023** (AI management systems). It covers the system-level
requirements a code repository can show evidence for: risk assessment, risk treatment, impact
assessment and the Annex A controls. Organisation-level clauses (context, leadership, internal audit,
management review) belong to the authority that runs the system and are listed as open items.

> This is a mapping for a demonstration, not a certification claim. Clause and control titles are
> paraphrased; check references against a licensed copy of the standard. Likelihood and impact ratings
> are the author's assessment for the illustrative use case and would be re-done with the authority.

## 1. System in scope

| Item | Description |
|---|---|
| System | Checks food import applications against an approved rulebook and recommends approve, reject or refer to an officer |
| AI components | One model call to extract facts from documents, and one call per judgment rule (2 of 10 rules). Deterministic code does everything else |
| Decision authority | An officer makes every final decision. The system cannot approve anything on its own |
| Data | Synthetic applications only in this repository. In production: importer documents, which may contain personal data |
| Details | [SYSTEM_CARD.md](SYSTEM_CARD.md), [ADR 0001: why not agentic](docs/adr/0001-deterministic-pipeline-not-agentic.md), [SECURITY.md](SECURITY.md), [DEPLOYMENT.md](DEPLOYMENT.md) |

## 2. Clause mapping (6.1 and 8.2 to 8.4)

| Clause | What it asks for (paraphrased) | How this system meets it | Evidence |
|---|---|---|---|
| 6.1.2 AI risk assessment | A defined, repeatable process to identify, analyse and evaluate AI risks | Risk register below, with likelihood, impact and owner per risk; re-run at every phase gate and on any model or rulebook change | Section 4; DEPLOYMENT.md phase gates |
| 6.1.3 AI risk treatment | Choose treatments, select controls, compare them with Annex A, record a statement of applicability | Each risk is linked to controls in the code; Annex A applicability is in section 5 | Sections 4 and 5 |
| 6.1.4 AI system impact assessment | Assess consequences for individuals, groups and society of deploying the system | Impact assessment in section 3, including disparate impact by country of origin and product | Section 3; fairness slice in every eval report |
| 8.2 AI risk assessment (operation) | Perform risk assessments at planned intervals and on significant change | Release gate re-runs evals on every push; `monitor` alerts on a served-model change, a rulebook change or a rise in overrides | `.github/workflows/evals.yml`; `rulecheck monitor` |
| 8.3 AI risk treatment (operation) | Put the treatment plan into operation and check it works | Controls run in code and are tested; the eval release gate fails on any false approval, any approved injected case, or any non-compliant case that hidden text gets approved | `tests/`; `rulecheck eval` exit code |
| 8.4 AI system impact assessment (operation) | Perform impact assessments at planned intervals and on significant change | Fairness slice and Arabic slice in every eval; monitoring of overrides and referrals in operation | Eval reports; `rulecheck monitor` |

## 3. AI system impact assessment

| Who is affected | Potential impact | Severity | Reversible? | Controls | Residual |
|---|---|---|---|---|---|
| Consumers (public health) | A non-compliant consignment is approved (for example out-of-date food or a disease claim) | High | No, once food is sold | Officer decides every case; refer on doubt; release gate on zero false approvals; held-out attack evals; candidate false approvals raise a critical monitoring alert | Low |
| Importers | Wrongly rejected or delayed; rejection without a clear reason | Medium (financial) | Yes, through review | Every result cites a clause; plain-language decision notice from a fixed template; review and resubmission route stated in the notice | Low |
| Importers from particular countries, or of particular products | Higher error or referral rates for one group, so slower or harsher treatment | Medium | Yes | Fairness slice by country of origin and product category in every eval report, with flags; monitored in operation | Low to medium until measured on real data |
| Arabic-language applicants | Arabic documents misread more often than English | Medium | Yes | Arabic certificates and labels in every eval, reported separately; refer when unsure | Medium until checked by a native speaker on real documents |
| Officers | Automation bias (rubber-stamping); loss of skill | Medium | Yes | Override needs a reason; override and agreement rates monitored; random second review in fast-track (DEPLOYMENT.md phase 3) | Medium; needs training and monitoring |
| The authority | Loss of trust after a visible error; unclear accountability | High | Partly | Named rulebook approver; tamper-evident audit; officer owns the decision; stop conditions per phase | Low |

**Assessed outcome:** acceptable for shadow mode, with the conditions in DEPLOYMENT.md. Re-assess before
each phase gate, and after any change of model snapshot, rulebook or document type.

## 4. AI risk register

L = likelihood, I = impact, each 1 (low) to 3 (high), before controls. Residual is after controls.

| ID | Risk | L | I | Controls (where in the code) | Residual | Owner |
|---|---|---|---|---|---|---|
| AR-01 | Wrong approval of a non-compliant application | 2 | 3 | Officer decides; refer on doubt (`engine.recommend`); release gate on false approvals (`__main__.py`) | Low | Authority policy owner |
| AR-02 | Prompt injection in applicant documents changes a result | 3 | 3 | Scanner (`security.py`); delimiting; strict schemas; deterministic checks on extracted facts; flag forces refer; held-out attack evals with a model-robustness gate (`heldout.py`, `evaluate.py`) | Medium: the pattern scanner caught 0 of 44 held-out attacks, so safety rests on the other layers; online, none of the 44 changed a fact or verdict. See SECURITY.md | Deployment team |
| AR-03 | Model misreads a document or hallucinates a fact | 2 | 3 | Structured outputs; "never guess" extraction; deterministic checks; refer on unsure or missing input | Low | Deployment team |
| AR-04 | Provider changes the model behind the same name | 2 | 2 | Served snapshot recorded per call (`llm.served_model`) in reports and the audit log; `monitor` raises a critical alert on any change; re-run evals before accepting it | Low | Deployment team |
| AR-05 | Rulebook wrong or out of date | 2 | 3 | Verbatim source quotes verified against the regulation; named approver required; version hash on every decision (`extract_rules.py`, `engine.load_rulebook`) | Low | Authority policy owner |
| AR-06 | Unequal error or referral rates by country of origin or product | 2 | 2 | Fairness slice with flags in every eval (`evaluate.fairness`); monitoring in operation | Medium until measured on real data | Authority policy owner |
| AR-07 | Officers over-rely on recommendations | 2 | 2 | Override reason required; override rate alert (`monitor.py`); second-review sampling | Medium | Authority operations lead |
| AR-08 | Personal data exposed or kept too long | 1 | 3 | Audit stores hashes, not documents; minimum data to the model; in-country processing; retention agreed with the data protection officer | Low | Data protection officer |
| AR-09 | Compromised dependency or CI action | 1 | 3 | Exact pinned versions; Dependabot; Actions pinned to commit SHAs; read-only workflow token; secret scanning | Low | Authority IT and security |
| AR-10 | Applicant cannot understand or challenge a decision | 2 | 2 | Plain-language notice citing clauses, issued only after the officer's decision; review route (`notice.py`) | Low | Authority policy owner |
| AR-11 | Audit trail altered to hide an error | 1 | 3 | Hash-chained log; `verify-audit`; `monitor` refuses an altered log | Low | Authority IT and security |
| AR-12 | Cost or latency overrun | 1 | 1 | Tokens, cost and seconds per case in every eval; provider spending limits | Low | Deployment team |

## 5. Annex A controls: applicability and evidence

| Control area | Applies? | How it is met here | Evidence |
|---|---|---|---|
| A.2 Policies related to AI | Yes (authority) | Working principles stated: officer decides, refer on doubt, deterministic before AI, governance from day one | README "Built in from day one"; this document |
| A.3 Internal organisation (roles, reporting concerns) | Yes | Roles and accountabilities defined; vulnerability reporting route | DEPLOYMENT.md section 7; SECURITY.md |
| A.4 Resources for AI systems (data, tooling, computing, people) | Yes | Dependencies pinned and listed; model and its served snapshot recorded; local open-weight option documented | `requirements.txt`; SYSTEM_CARD.md |
| A.5 Assessing impacts of AI systems | Yes | Impact assessment above; impacts on groups measured by the fairness slice | Section 3; eval reports |
| A.6 AI system life cycle (requirements, design, verification and validation, deployment, operation and monitoring, technical documentation, event logs) | Yes | ADR for the design; tests and evals as verification; phased rollout with exit criteria; `monitor` for operation; hash-chained event log | `docs/adr/`; `tests/`; DEPLOYMENT.md; `monitor.py`; `audit.py` |
| A.7 Data for AI systems (acquisition, quality, provenance, preparation) | Yes | Synthetic data only, generated with known answers; rule provenance by verbatim quote; no training on applicant data | `generate.py`; `extract_rules.py` |
| A.8 Information for interested parties (users, applicants, incidents) | Yes | System card for officers and reviewers; plain-language decision notice for applicants; incident route | SYSTEM_CARD.md; `notice.py`; SECURITY.md |
| A.9 Use of AI systems (responsible use, intended use) | Yes | Intended and out-of-scope uses stated; officer decides; override needs a reason | SYSTEM_CARD.md; `audit.log_officer_decision` |
| A.10 Third-party and customer relationships | Yes | Model provider is a supplier: served model recorded, evals re-run on change, data residency choice documented; responsibilities split between authority and deployment team | SECURITY.md "What production adds"; DEPLOYMENT.md roles |

## 6. Open items before production

- Organisation-level AIMS clauses (context, leadership, objectives, competence, internal audit,
  management review) are owned by the authority and are not shown here.
- Re-run the impact assessment and fairness slice on real documents, including scanned certificates.
- A native Arabic speaker checks all Arabic text and the Arabic eval cases.
- Harden the injection scanner (for example Unicode normalisation) and measure it on a **new** held-out
  set written by someone else, so the result is not circular.
- Agree retention periods and access to the audit log with the data protection officer (PDPL).
