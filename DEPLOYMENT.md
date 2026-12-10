# Deployment pack: from demo to a live government service

How this system would be taken from proof of concept to production with a regulator or government
authority. Governance, risk and security controls are part of the design from day one, not a later phase.

> Every figure marked **illustrative** is an assumption for demonstration. In a real engagement they are
> replaced with the customer's own measurements during discovery.

## 1. The problem and who it serves

| Who | Today | With the system |
|---|---|---|
| Inspecting officer | Reads every document, checks every rule by hand | Sees each rule pre-checked with the clause and evidence, decides faster, focuses on the hard cases |
| Importer | Waits in a queue; rejections arrive without clear reasons | Faster decisions; a plain-language notice cites the exact clause and how to ask for a review (`rulecheck notice`) |
| Authority leadership | Limited visibility of consistency and workload | Measured accuracy, handling time and override reasons; a complete audit trail |
| Policy owner | Rules live in PDFs | Rules are versioned, reviewed and testable, so a policy change can be tested before it goes live |

## 2. Value case

**Formula**

- Officer hours today = applications per year × minutes per manual review ÷ 60
- Officer hours with the system = applications × (share confirmed quickly × minutes to confirm + share referred × minutes for a referred case) ÷ 60
- Model cost per year = applications × cost per case, where cost per case comes from the eval report

**Illustrative example**

| Assumption (illustrative) | Value |
|---|---|
| Applications per year | 100,000 |
| Minutes per manual review today | 20 |
| Share the system can recommend with no flags (taken from shadow-mode results) | 60% |
| Minutes for an officer to confirm a clear recommendation | 4 |
| Minutes for a referred case (pre-checked, so faster than today) | 15 |

| Result | Value |
|---|---|
| Officer hours today | 33,333 |
| Officer hours with the system | 14,000 |
| **Hours released** | **19,333 (58%)**, about 12 full-time officers at 1,600 hours a year |
| Model cost | applications × eval cost per case: measured, not assumed |

Released hours are redeployed to inspections and complex cases. The case for doing this is better
consistency and faster service, not just cost.

## 3. KPIs

| Area | KPI | Target (to agree with the customer) |
|---|---|---|
| Safety | False approvals: approve where the officer or audit finds non-compliance | **0**; any occurrence triggers a stop-and-review |
| Safety | Injected or tampered documents approved | **0** |
| Quality | Agreement with officer decisions, per rule | ≥ 95% on deterministic rules before Phase 2 |
| Quality | Officer override rate, with reasons | Tracked weekly; every override reason reviewed |
| Quality | Appeals or complaints upheld | No increase on baseline |
| Efficiency | Average handling time per application | Down by the agreed % on baseline |
| Efficiency | Share of cases needing full review (referral rate) | Falling over time without any rise in false approvals |
| Cost | Cost per case; total monthly spend | Within budget; alert at 80% |
| Reliability | Model errors and p95 latency | Errors always refer to an officer; latency within the service level |
| Adoption | Share of cases handled through the review screen; officer satisfaction | ≥ 90% of cases; survey each phase |

**Running the KPIs.** `python -m rulecheck monitor` reads the audit log and reports, per week, the
recommendation mix, referral rate, security flags, officer override rate with every reason, candidate
false approvals (officer rejected a system approve), and the model snapshots and rulebook versions in
use. It exits non-zero on a critical alert, so it can run on a schedule. Fairness by country of origin
and product category is in every eval report.

## 4. Phased rollout with acceptance criteria

| Phase | What happens | Exit criteria (all must be met) |
|---|---|---|
| **0. Discovery and rules** (2–4 weeks) | Map the current workflow; measure the baseline (handling time, error and appeal rates); extract rules from the regulation; policy owner reviews and approves the rulebook; data-protection and residency assessment | Rulebook approved by a named owner; baseline measured; PDPL assessment signed off; processing location confirmed; KPI targets agreed |
| **1. Shadow mode** (4–6 weeks) | System runs on live cases; officers do not see its output; results are compared with officer decisions | Agreed minimum number of cases; **0 false approvals**; deterministic agreement ≥ 95%; every disagreement explained; cost per case within budget |
| **2. Officer-assisted** (6–8 weeks) | Officers see recommendations and decide every case; override reasons are captured | Handling time down on baseline; override reasons understood and acted on; no rise in appeals; officers trained and positive |
| **3. Fast-track** (ongoing) | Clear approve recommendations with no flags get one-click confirmation; a random 5–10% of them get a full second review; rejections and referrals always get full review | Sampled reviews show 0 false approvals; KPIs stable for an agreed period |
| **4. Scale** | Reuse the same pattern for other permit and certificate types | New rulebook approved and evals passing before each go-live |

**Stop conditions at any phase:** a false approval, an approved tampered document, a model or rulebook
change without passing evals, or an unexplained rise in overrides. Each returns the service to the previous phase.

## 5. Risks and controls (built in, not bolted on)

| Risk | Control in this design | Where |
|---|---|---|
| Wrong approval of a non-compliant application | Officer makes the final decision; refer-on-doubt; evals block release on any false approval | `engine.recommend`, CI |
| Prompt injection or tampered documents | Injection scanner, untrusted-input delimiting, a flag forces officer review, injected cases in every eval run | `security.py`, evals |
| Model invents or misreads a rule | Every rule needs a verbatim source quote found in the regulation; named reviewer approval; engine refuses unapproved rulebooks | `extract_rules.py`, `load_rulebook` |
| Regulation changes | Rulebook is versioned by content hash; every decision records the version; changes need re-approval and passing evals | `rulebook_version`, audit |
| Model updates change behaviour | Record the exact served snapshot on every call; `monitor` alerts on any change; re-run evals before accepting it; compare models side by side | `llm.py`, `monitor`, `compare`, CI |
| Unequal treatment by origin or product | Fairness slice in every eval with flags; monitored in operation | `evaluate.fairness` |
| Data residency | Process in-country: OpenAI UAE inference residency for eligible customers, or an approved local deployment | Deployment choice |
| Personal data (PDPL) | Audit stores document hashes, not documents; least data sent to the model; retention agreed with the data owner | `audit.py` |
| Automation bias (officers rubber-stamp) | Override needs a reason; random second reviews; override and agreement rates monitored | Review screen, KPIs |
| Arabic documents misread | Bilingual eval cases; Arabic results reported separately; refer when unsure | `generate.py`, evals |
| Outage or model error | Any model error becomes a referral; officers can always process manually | `engine.judge`, `extract_facts` |
| Cost overrun | Tokens and cost per case measured in every eval; budget alerts | Evals, provider limits |
| Tampering with the audit trail | Hash-chained audit log with a verification command | `audit.py`, `verify-audit` |

Full risk register and impact assessment: [GOVERNANCE.md](GOVERNANCE.md).

## 6. Adoption and change

- **Officers co-design the review screen** in Phase 1, so the tool fits how they actually work.
- **Training before Phase 2:** what the system checks, what it cannot, and why every flag matters.
- **Override reasons feed improvement:** weekly review of overrides leads to rule fixes, prompt fixes or new eval cases.
- **Clear accountability:** the authority owns the rules and every decision; the system recommends.

## 7. Roles

| Role | Accountable for |
|---|---|
| Authority policy owner | Approving the rulebook and every change to it |
| Inspecting officers | Final decisions; override reasons |
| Authority IT and security | Integration, identity and access, hosting, monitoring |
| Deployment team | Building, evals, phase gates, training, measuring KPIs |
| Data protection officer | PDPL assessment, retention, access to the audit trail |
