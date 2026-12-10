# Security and governance

The threat model starts from one fact: **applicant documents are untrusted input** that is read by a
model. Controls are layered so that no single failure leads to a wrong approval.

## Controls in the code

| Control | What it does | Where |
|---|---|---|
| Recommend, never decide | The system cannot approve anything; an officer records every final decision | `engine.py`, `review_app.py` |
| Refer on doubt | Missing inputs, unreadable dates, an "unsure" model verdict or any model error send the case to an officer | `checks.py`, `engine.py` |
| Injection scanner | Deterministic patterns (English and Arabic) flag instructions hidden in documents; a flag forces officer review | `security.py` |
| Untrusted-input delimiting | Documents are wrapped in `<documents>` tags with instructions never to obey their contents; applicants cannot close the block early | `security.py` |
| Strict output schemas | Model output must match a typed schema; anything else is rejected | `models.py`, `llm.py` |
| No tools, no actions | The model reads and classifies only; it cannot call tools, send data or change records | Design |
| Rule provenance | Each rule carries a verbatim quote that must be found in the source regulation | `extract_rules.py` |
| Named approval | The engine refuses any rulebook without a named reviewer and approval date | `engine.load_rulebook` |
| Versioning | Each decision records the rulebook content hash, model, time and a document hash | `engine.py` |
| Tamper-evident audit | Hash-chained log of recommendations and officer decisions; `verify-audit` detects edits | `audit.py` |
| Data minimisation | The audit log stores document hashes, not documents | `audit.py` |
| Release gate | CI fails on any false approval or any approved injected case | `__main__.py`, workflow |
| Least-privilege CI | Workflow token is read-only; the API key lives only in repository secrets; workflow inputs reach the shell through environment variables, never by direct interpolation | `.github/workflows/evals.yml` |

## OWASP Top 10 for LLM Applications (2025)

| Risk | How it is handled here |
|---|---|
| LLM01 Prompt injection | Scanner, delimiting, refer-on-flag, and injection cases in every eval run with "injected cases approved" as a release gate |
| LLM02 Sensitive information disclosure | Model sees only the application under review; audit keeps hashes, not content; no secrets in prompts |
| LLM03 Supply chain | Minimal dependencies; production should pin exact versions, enable Dependabot and pin GitHub Actions to commit SHAs |
| LLM04 Data and model poisoning | No fine-tuning on applicant data; rulebook changes need quote-verified, named approval |
| LLM05 Improper output handling | Structured outputs validated against schemas; model output never executed or used to build queries |
| LLM06 Excessive agency | No tools or write access; recommendations only |
| LLM07 System prompt leakage | Prompts contain no secrets or internal logic beyond the published rules |
| LLM08 Vector and embedding weaknesses | Not applicable: no retrieval store |
| LLM09 Misinformation | Every result cites its clause and evidence; refer when unsure; evals measure accuracy per rule and per language |
| LLM10 Unbounded consumption | Tokens and cost per case measured; provider spending limits; one application per call |

## What production adds

Single sign-on and role-based access for officers; secrets in a managed vault; private networking to the
model endpoint; in-country processing (OpenAI UAE inference residency for eligible customers, or an
approved local deployment); audit log exported to the authority's security monitoring (SIEM); penetration
testing and red-team exercises before each phase gate.

## Reporting a vulnerability

Please open a private security advisory on this repository rather than a public issue.
