# Machine-readable rules: checking applications against regulation with the OpenAI API

An independent demo of one pattern: turn a regulation into rules a machine can check, check each
application against them, cite the clause behind every result, and leave the final decision to an officer.

It is modelled on the approach Abu Dhabi announced with OpenAI in November 2026 (Machine-Readable
Government, first used for food imports). This project is **not affiliated** with the Abu Dhabi Government,
ADAFSA or OpenAI. The rulebook is **illustrative**, not taken from any real regulation, and every company
and document is **fictional**.

## How it works

```mermaid
flowchart LR
    REG[Published regulation<br/>PDF or text] -->|extract-rules<br/>Responses API, structured outputs| DRAFT[Draft rulebook<br/>reviewed = false]
    DRAFT -->|human checks every rule| BOOK[Reviewed rulebook]
    APP[Application documents] -->|extract facts<br/>structured outputs| FACTS[Facts]
    BOOK --> ENGINE
    FACTS --> ENGINE{Check each rule}
    ENGINE -->|deterministic| CODE[Python check]
    ENGINE -->|needs interpretation| MODEL[Model judgment<br/>pass / fail / unsure]
    CODE --> RES[Result per rule<br/>with clause and evidence]
    MODEL --> RES
    RES --> REC[Recommendation<br/>approve / reject / refer]
    REC --> OFFICER[Officer decides]
```

## Design choices

- **Code first, model second.** Dates, matching names and required documents are checked in plain
  Python. The model is used only where a rule needs reading and interpretation.
- **When in doubt, refer.** An "unsure" model verdict, a missing input to a comparison, or an
  unreadable date sends the case to an officer instead of guessing.
- **Every result is traceable.** Each rule result cites its clause and the evidence used.
- **No unreviewed rules.** Rules drafted by the model are saved with `reviewed: false`, and the engine
  refuses to run them until a person has checked them and set `reviewed: true`.
- **The metric that matters is false approvals.** Approving a non-compliant application is the error a
  regulator cannot accept, so CI fails if it happens even once.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -q

python -m rulecheck generate --n 40               # synthetic applications with known answers
python -m rulecheck eval                          # offline: true facts, judgment rules referred
python -m rulecheck check data/applications/APP-0001

export OPENAI_API_KEY=...                         # online: the model extracts facts and judges
export OPENAI_MODEL=gpt-5-mini                    # or any model that supports structured outputs
python -m rulecheck eval --online --report reports/eval_online.md
```

Set `PRICE_IN_PER_M` and `PRICE_OUT_PER_M` (USD per million tokens) to report cost per case.

## Results

Offline, 40 synthetic applications (true facts, judgment rules referred to an officer):

| Metric | Value |
|---|---|
| False approvals | **0** |
| False rejections | 0 |
| Deterministic rule accuracy | 100% |
| Recommendation accuracy | 72.5% (the rest were referred to an officer, because judgment rules need a model) |

Online, with the model extracting facts and judging (run `eval --online` and paste `reports/eval_online.md`):

| Metric | Value |
|---|---|
| Model | _to fill_ |
| False approvals | _to fill_ |
| Recommendation accuracy | _to fill_ |
| Judgment rules decided without an officer | _to fill_ |
| Tokens / seconds / cost per case | _to fill_ |

## Using a real regulation

```bash
python -m rulecheck extract-rules path/to/regulation.pdf --out rulebook/extracted_draft.json
```

Check every rule against the source, correct it, then set `"reviewed": true`. The synthetic
generator is written for the illustrative rulebook, so new rules need new test cases with known answers.

## What production would need

- Model processing in the UAE (OpenAI offers UAE inference residency to eligible enterprise customers)
- Identity and access control, and an audit log of every recommendation and officer decision
- An officer review screen showing each rule, its clause and the evidence
- Version control and sign-off for rule changes, with evals re-run on every change
- Monitoring of false approvals and referral rates on live traffic
- Arabic documents and scanned PDFs (file inputs with vision), and PDPL-compliant data handling

## Limitations

The rules are illustrative and the documents are synthetic text, far cleaner than real certificates.
Expected answers come from the generator, and the approve/reject/refer policy is shared with the engine,
so the evals test the checks, extraction and judgment, not the policy itself.

## Licence

MIT
