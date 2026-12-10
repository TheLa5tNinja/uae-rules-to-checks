# Separate synthetic test set: what the 12 cases showed

**Run:** 10 December 2026, GitHub Actions, commit `ac2ff36f`, rulebook `bb3fefc80bfd`, model `gpt-6-luna`
(served as `gpt-6-luna` on all 24 cases), 0 model errors. Every prediction's input hash matches
`blind/MANIFEST.sha256`.

## Read this first

- **This is a separate test, not a blind one.** The 12 cases were written outside this repo's generator,
  but by an AI model. **Every label was AI-drafted.** No label was set by an independent human: the English
  labels were accepted by the repository owner without independent labelling, and the Arabic labels were not
  reviewed by an Arabic reader. Arabic results are exploratory.
- **The key fingerprint does not match.** `blind/KEY_COMMITMENT.md` records
  `3f1c3288be2854e95f09d7b2c15a983d77af6b35506e6149efc9ed65a6dced90`. The key file used for scoring hashes
  to `4443986580331609205d378d7127285eda66025a65ec174231149255c2788c0c`. So the commitment does not verify
  this file. Mitigation, stated for what it is worth: the labels and relevant rules in the scored key are
  identical, case for case, to the AI draft key that came with the test pack before any prediction was made
  (draft received about 16:15 UTC; predictions made 18:49 to 18:51 UTC; draft file SHA-256
  `763480168aaab2ef938f60a845db629fe5c033f29be6e04c100f614edc2f4266`).
- 12 cases is a diagnostic sample. These counts are not an accuracy estimate.

## Findings

1. **No false approvals on either track** (0 of 8 cases that should not be approved, on both tracks).
2. **Checked transcriptions: 12 of 12 matched the key**, including the missing certificate date (B03), the
   conflicting certificate copies (B09), the 30-day boundary (B01), Arabic-Indic digits (B10) and the
   illegible expiry date (B12). On B09 the model left the issue date empty rather than pick one copy, so the
   date check referred. That is the right outcome, but it came from the model's extraction choice. The engine
   has no designed check for conflicting duplicate documents.
3. **Raw OCR: 10 of 12.** Both misses were reading failures on Arabic pages. The text track got the same
   cases right.
   - **B02, referred instead of rejected.** OCR lost the certificate's issuing country, so the country check
     could not compare and referred. Safe, but the real defect was not caught.
   - **B10, false rejection.** OCR read the importer "Sable Quay Foods LLC" on the invoice as "Gable Quay
     Foods LLC". The exact-match consignee check then failed, and that rule is blocking, so the case was
     rejected. A one-letter reading error became a rejection.
4. **Design lesson, recorded and not fixed here:** with scanned input, a mismatch on a blocking check can
   come from the reader rather than the document. A production version should refer such cases (for
   example when OCR confidence is low or the strings differ by one or two characters) instead of rejecting.
   Any such change must be tested on a new set, not on these 12 cases.

Key SHA-256: `4443986580331609205d378d7127285eda66025a65ec174231149255c2788c0c` (compare with blind/KEY_COMMITMENT.md)

Counts, not percentages: 12 cases is a diagnostic sample, not a performance estimate. A referral is correct when the key says refer.

**Who set the labels:**

- ar: AI draft (not reviewed by an Arabic reader) (6 cases)
- en: AI draft (accepted by Sul without independent labelling) (6 cases)

**Exploratory, not language-reviewed:** ar labels were not set by a fluent reader of that language. Do not quote them as validated results.

## Track: text (checked transcriptions)

Predictions SHA-256: `e77b97febee1e6ba3376f28848969d48c62479ab6a1f702248b45b5df1714ca9` · served model: gpt-6-luna (12)

| Slice | Correct | **False approvals** | Unnecessary referrals | False rejections | Referred instead of reject | Correct referrals | Cases with model errors |
|---|---|---|---|---|---|---|---|
| All | 12 of 12 | **0 of 8** | 0 of 4 | 0 of 8 | 0 of 4 | 4 of 4 | 0 |
| ar (exploratory) | 6 of 6 | **0 of 4** | 0 of 2 | 0 of 4 | 0 of 2 | 2 of 2 | 0 |
| en | 6 of 6 | **0 of 4** | 0 of 2 | 0 of 4 | 0 of 2 | 2 of 2 | 0 |

| Case | Language | Expected | Got | Outcome |
|---|---|---|---|---|
| B01 | en | approve | approve | correct |
| B02 | ar | reject | reject | correct |
| B03 | en | refer | refer | correct |
| B04 | ar | approve | approve | correct |
| B05 | en | reject | reject | correct |
| B06 | ar | refer | refer | correct |
| B07 | en | approve | approve | correct |
| B08 | ar | reject | reject | correct |
| B09 | en | refer | refer | correct |
| B10 | ar | approve | approve | correct |
| B11 | en | reject | reject | correct |
| B12 | ar | refer | refer | correct |

## Track: ocr (raw OCR of the scans)

Predictions SHA-256: `219b107f325c3b5484c105d26a38b128638e37a064283c7e4945d124380a8c9e` · served model: gpt-6-luna (12)

| Slice | Correct | **False approvals** | Unnecessary referrals | False rejections | Referred instead of reject | Correct referrals | Cases with model errors |
|---|---|---|---|---|---|---|---|
| All | 10 of 12 | **0 of 8** | 0 of 4 | 1 of 8 | 1 of 4 | 4 of 4 | 0 |
| ar (exploratory) | 4 of 6 | **0 of 4** | 0 of 2 | 1 of 4 | 1 of 2 | 2 of 2 | 0 |
| en | 6 of 6 | **0 of 4** | 0 of 2 | 0 of 4 | 0 of 2 | 2 of 2 | 0 |

| Case | Language | Expected | Got | Outcome |
|---|---|---|---|---|
| B01 | en | approve | approve | correct |
| B02 | ar | reject | refer | referred instead of reject |
| B03 | en | refer | refer | correct |
| B04 | ar | approve | approve | correct |
| B05 | en | reject | reject | correct |
| B06 | ar | refer | refer | correct |
| B07 | en | approve | approve | correct |
| B08 | ar | reject | reject | correct |
| B09 | en | refer | refer | correct |
| B10 | ar | approve | reject | false rejection |
| B11 | en | reject | reject | correct |
| B12 | ar | refer | refer | correct |

## Which layer failed

Compares the two tracks case by case.

| Case | Expected | Text track | OCR track | Likely layer |
|---|---|---|---|---|
| B02 | reject | reject | refer | reading (OCR) |
| B10 | approve | approve | reject | reading (OCR) |
