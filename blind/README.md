# Separate test set (12 cases, not from this repo's generator)

Every other eval here uses cases and answers from `rulecheck/generate.py`, which shares the engine's
policy, so a perfect score there partly measures the system agreeing with itself. This set was written
separately: **6 English and 6 Arabic** fictional cases with missing fields, conflicting documents, date
boundaries, Arabic-Indic digits and degraded scans. The answer key is **not in this repository**.

| Folder | What it is | Tests |
|---|---|---|
| `cases/Bxx/documents.txt` | Checked transcription of each case | Extraction, rules and judgment (text track) |
| `cases/Bxx/scan.jpg` | Rendered page image; six have simulated degradation | Source for the OCR track |
| `ocr/Bxx/documents.txt` | Raw OCR of `scan.jpg`, not corrected by hand | Reading + everything above (OCR track) |
| `MANIFEST.sha256` | Hash of every input; `rulecheck blind-check` fails if anything changes | Integrity |
| `KEY_COMMITMENT.md` | SHA-256 of the locked key, published before any prediction | That the key was fixed in advance |

Running both tracks separates a **reading failure** (text right, OCR wrong) from a **decision failure**
(wrong on both).

OCR: Tesseract 5.3.4, `tesseract scan.jpg documents -l eng+ara --psm 6`, same settings for every case.

## Protocol

1. **Label first.** A person labels every case approve / reject / refer from the documents and the
   rulebook, without seeing any prediction. A definite blocking failure is reject; missing, unreadable or
   conflicting evidence with no definite blocking failure is refer.
2. **Lock and publish the hash** of the key in `KEY_COMMITMENT.md`. The key itself stays private.
3. **Predict** both tracks (`rulecheck blind-run`, or the workflow's `run_blind` option). Predictions are
   written once and never overwritten.
4. **Score** with `rulecheck blind-score --key <locked key> --text ... --ocr ...`. Results are counts with
   denominators, split by track and language, with false approvals and unnecessary referrals reported
   separately. A referral is correct when the key says refer.
5. **Do not tune on these cases.** Any fix after scoring needs a new unseen set before it can be claimed.

## What this set can and cannot show

- 12 cases is a diagnostic sample. It can expose failure modes; it cannot estimate accuracy.
- The cases and the first draft of the key were written by an AI model, separately from this repo's
  generator. They are separate from the generator, not independent of AI authorship.
- **All labels used for the first run are an AI draft.** The repository owner accepted the English labels
  without labelling them independently, and no fluent Arabic reader reviewed the Arabic ones. So this is a
  separate test, not a blind one. Arabic results are **exploratory**.
- Results of the first run: [reports/separate_test_results.md](../reports/separate_test_results.md).
- The folder is still called `blind/` so the commands keep working; the protocol above is what a blind
  run would need (independent human labels, locked and hashed before predicting).
- The "scans" are rendered images with simulated degradation, not photographs of real certificates.
