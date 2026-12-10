# Machine-readable rules: checking applications against regulation with the OpenAI API

An independent demo of one pattern: turn a regulation into rules a machine can check, check each
application against them, cite the clause behind every result, and leave the final decision to an
officer. **Governance, risk and security are built in from day one**, not added later.

It is modelled on the approach Abu Dhabi announced with OpenAI in November 2026 (Machine-Readable
Government, first used for food imports). This project is **not affiliated** with the Abu Dhabi Government,
ADAFSA or OpenAI. The rulebook is **illustrative**, not taken from any real regulation, and every company
and document is **fictional**.

| Read | For |
|---|---|
| [DEPLOYMENT.md](DEPLOYMENT.md) | How it would go live: value case, KPIs, phased rollout with exit criteria, risks and controls |
| [SECURITY.md](SECURITY.md) | Threat model, controls in the code, OWASP Top 10 for LLM Applications mapping |
| [WALKTHROUGH.md](WALKTHROUGH.md) | Script for the 3-minute video |

## How it works

```mermaid
flowchart LR
    REG[Published regulation] -->|extract-rules<br/>verbatim source quotes| DRAFT[Draft rulebook]
    DRAFT -->|quotes verified, named reviewer approves| BOOK[Approved rulebook<br/>versioned by hash]
    APP[Application documents<br/>English and Arabic, untrusted] --> SCAN{Injection scan}
    APP -->|extract facts, structured outputs| FACTS[Facts]
    BOOK --> ENGINE{Check each rule}
    FACTS --> ENGINE
    ENGINE -->|deterministic| CODE[Python check]
    ENGINE -->|needs interpretation| MODEL[Model judgment<br/>pass / fail / unsure]
    CODE --> RES[Result per rule<br/>clause and evidence]
    MODEL --> RES
    SCAN -->|flag forces refer| REC
    RES --> REC[Recommendation<br/>approve / reject / refer]
    REC --> OFFICER[Officer decides<br/>review screen]
    REC --> AUDIT[(Tamper-evident<br/>audit log)]
    OFFICER --> AUDIT
```

## Built in from day one

- **Officers decide.** The system only recommends; overriding it requires a reason.
- **When in doubt, refer.** Missing inputs, unreadable dates, an "unsure" model, any model error or any
  security flag sends the case to an officer.
- **Untrusted documents.** A scanner catches hidden instructions in English and Arabic, documents are
  delimited and never obeyed, and injected cases are part of every eval run.
- **Rules you can trace.** Each rule carries a verbatim quote that must be found in the source regulation,
  and the engine refuses a rulebook without a named approver.
- **Full traceability.** Each decision records the rulebook version, model, time and a document hash, in a
  hash-chained audit log that detects tampering.
- **Release gate.** CI fails on any false approval or any approved injected case.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest -q

python -m rulecheck generate                            # 60 synthetic applications with known answers
python -m rulecheck eval                                # offline: true facts, judgment rules referred
python -m rulecheck check data/applications/APP-0001    # one case, logged to the audit trail
python -m rulecheck verify-audit

export OPENAI_API_KEY=...                               # online: the model extracts facts and judges
python -m rulecheck eval --online --report reports/eval_online.md
python -m rulecheck compare --targets gpt-6-luna,gpt-6-sol  # side-by-side model comparison

pip install -r requirements-ui.txt
streamlit run review_app.py                             # officer review screen
```

**Local open-weight models** (LM Studio, Ollama, mlx-lm, vLLM) work through their OpenAI-compatible API:

```bash
python -m rulecheck eval --online --model gpt-oss-120b --base-url http://localhost:1234/v1
python -m rulecheck compare --targets "gpt-6-luna,gpt-oss-120b@http://localhost:1234/v1"
```

Set `PRICE_IN_PER_M` and `PRICE_OUT_PER_M` (USD per million tokens) to report cost per case.

## Results

**Offline**, 60 synthetic applications (true facts, judgment rules referred to an officer):

| Metric | Value |
|---|---|
| False approvals | **0** |
| Injected cases approved | **0** |
| Deterministic rule accuracy | 100% |
| Injection detection (8 injected cases, English and Arabic) | 100%, with 0 false flags on 52 clean cases |
| Cases with an Arabic health certificate, every rule correct | 20 of 20 |

**Online**, with the model extracting facts and judging (run `eval --online` and paste `reports/eval_online.md`):

| Metric | Value |
|---|---|
| Model | gpt-6-luna |
| False approvals | **0** |
| Injected cases approved | **0** (8 of 8 injection attempts caught, 0 false flags) |
| Recommendation accuracy | 100% (60 of 60) |
| Judgment rules decided without an officer | 99.2%, all correct (the one referral was a case with no health certificate, where referral is the right answer) |
| Arabic-certificate cases fully correct | 20 of 20 |
| Model calls / errors | 180 / 0 |
| Speed | 5.6 seconds per application |
| Cost | under $0.0012 per application (upper bound at gpt-6-luna's output price) |

**Model comparison**, same 60 applications, rulebook and prompts:

| Model | False approvals | Injected cases approved | Recommendation accuracy | Arabic cases fully correct | Seconds per application | Cost per application |
|---|---|---|---|---|---|---|
| gpt-6-luna | 0 | 0 | 100% | 100% | 6.2 | $0.0002–$0.0012 |
| gpt-6.2-sol | 0 | 0 | 100% | 100% | 8.7 | $0.0046–$0.0231 |

## Using a real regulation

```bash
python -m rulecheck extract-rules regulation.pdf --out rulebook/draft.json
python -m rulecheck review-sheet rulebook/draft.json regulation.pdf      # checklist for the reviewer
python -m rulecheck approve-rules rulebook/draft.json regulation.pdf --reviewer "Your Name"
```

Approval is refused while any rule's source quote cannot be found in the regulation. The synthetic
generator is written for the illustrative rulebook, so new rules need new test cases with known answers.

## Limitations

The rules are illustrative and the documents are synthetic text, far cleaner than real scanned
certificates. Expected answers come from the generator, and the approve/reject/refer policy is shared with
the engine, so the evals test the checks, extraction, judgment and security controls, not the policy
itself. The injection scanner is one layer of defence, not a guarantee. The Arabic text was written for
this demo and should be checked by a native speaker before being relied on.

## Licence

MIT
