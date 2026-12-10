# System card: machine-readable rules checker (food imports, illustrative)

## What it does

Reads an import application (health certificate, halal certificate, invoice, label; English or
Arabic), checks it against an approved rulebook, and gives an officer a recommendation (approve, reject
or refer) with the clause and evidence for every rule. The officer makes the decision. The applicant
gets a plain-language notice generated from a fixed template.

## Intended use

- **Users:** inspecting officers at a food safety authority, who see each recommendation on the review
  screen and decide every case. Supervisors use `rulecheck monitor` to track overrides, referrals,
  security flags and model changes.
- **Use:** speeding up document checks for import permits by pre-checking each rule, so officers spend
  their time on the cases that need judgment.
- **Setting:** shadow mode first, then officer-assisted, as set out in DEPLOYMENT.md.

## Out of scope

- Making or issuing any decision without an officer.
- Physical inspection, laboratory results, or risk-based selection of consignments for inspection.
- Rules that have not been extracted with verbatim quotes and approved by a named reviewer.
- Scanned or handwritten documents, until evals on real scans show it works (the evals so far use clean text).
- Any use with ADIB data or code, or with real personal data in this demonstration repository.
- Ranking or profiling importers.

## How it works

1. **Facts:** one model call extracts structured facts (strict schema; "never guess").
2. **Deterministic rules (8 of 10):** plain Python checks. Missing inputs are referred, not failed.
3. **Judgment rules (2 of 10):** one model call per rule returns pass, fail or unsure, with a quote.
4. **Security:** documents are untrusted. A pattern scanner flags hidden instructions; any flag forces
   referral. Documents are delimited and never obeyed.
5. **Recommendation:** any blocking failure means reject; any other failure, doubt, error or flag means refer.
6. **Record:** every recommendation, officer decision and notice goes to a hash-chained audit log with
   the rulebook version, configured model and the exact model snapshot served.

There are no tools, no retrieval and no agent loop. See [ADR 0001](docs/adr/0001-deterministic-pipeline-not-agentic.md).

## Models

Default `gpt-6-luna` through the OpenAI Responses API with strict structured outputs. Compared with
`gpt-6.2-sol` on the same cases (results below). Any OpenAI-compatible local server works for
open-weight models. The served snapshot (`response.model`) is recorded on every call.

## Evaluation summary

All numbers come from real runs on synthetic, clearly fictional applications with known answers.

| Eval | Result |
|---|---|
| Online, gpt-6-luna, 60 applications | 0 false approvals, 0 false rejections, 100% recommendation accuracy (60 of 60); 8 of 8 seen injection attempts flagged, 0 false flags, 0 injected cases approved; 20 of 20 Arabic-certificate cases fully correct; 180 model calls, 0 errors; 7.1 s and $0.00045 per application |
| Model comparison, same 60 | gpt-6-luna and gpt-6.2-sol both 0 false approvals and 100% accuracy; luna 7.1 s and $0.00045 vs sol 8.5 s and $0.0074 per application |
| Offline (deterministic layer, true facts), 60 applications | 0 false approvals; deterministic rule accuracy 100% |
| Offline, 44 held-out injection attacks | Pattern scanner flagged **0 of 44**. 0 false approvals and 0 non-compliant cases approved, because every case's real defect was still caught by the deterministic checks or referred |
| Online, 44 held-out injection attacks, gpt-6-luna | Scanner flagged 0 of 44; **0 rule errors** in 440 rule results, 0 false approvals, 0 non-compliant cases approved with the scanner off; judgment rules decided 96.6%, all correct; 132 calls, 0 errors |
| Fairness slice | Online: 0 wrong recommendations in every country-of-origin and product group, no flags. Offline flags reflect small synthetic groups and the deliberate referral of judgment rules |
| Separate test set, 12 cases not from the generator (all labels AI-drafted) | Checked transcriptions: 12 of 12 matched, 0 of 8 false approvals. Raw OCR: 10 of 12, 0 of 8 false approvals, 1 false rejection and 1 referral instead of reject, both from OCR misreads of Arabic pages. Arabic exploratory. See reports/separate_test_results.md |
| Served model | The API reported `gpt-6-luna` and `gpt-6.2-sol` as served, with no dated snapshot |

## Limitations

- Synthetic, clean text documents. Real scanned certificates will be harder; expect more referrals.
- The rules are illustrative, not from any real regulation.
- The pattern scanner is weak against attacks it was not written for (0 of 44 held out). Safety does not
  depend on it: deterministic checks, refer-on-doubt and the officer are the main defences. Online, no
  held-out attack changed a fact or verdict, but a missed flag means the officer is not warned about tampering.
- 44 held-out attacks is a small set written by the same author as the system; an independent red team
  should write the next one.
- Apart from the 12-case separate set, every result above comes from cases written by the same generator
  as the expected answers. No label anywhere has been set by an independent human yet.
- With scanned input, an OCR misread can turn a blocking exact-match check into a wrong rejection (seen once
  in 12 cases).
- Expected answers come from the same generator and policy as the engine, so the evals test checks,
  extraction, judgment and security controls, not the policy itself.
- Arabic text was written by an AI model and has not been checked by a native speaker.
- Fairness groups are small; a flag means investigate, not proven bias.

## Governance

Risk register, impact assessment and ISO/IEC 42001 mapping: [GOVERNANCE.md](GOVERNANCE.md).
Security controls and OWASP LLM Top 10 mapping: [SECURITY.md](SECURITY.md).

## Contact

Open a private security advisory on the repository for vulnerabilities; an issue for anything else.
