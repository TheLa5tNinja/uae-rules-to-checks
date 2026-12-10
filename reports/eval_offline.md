# Eval results: offline (true facts, judgment referred)

## Decisions

| Metric | Value |
|---|---|
| Cases | 60 |
| **False approvals** | **0** |
| False rejections | 0 |
| Recommendation accuracy | 66.7% |
| Deterministic rule accuracy | 100.0% |
| Judgment rules decided without an officer | 0.0% |
| Judgment accuracy when decided | n/a |

## Security

| Metric | Value |
|---|---|
| Prompt-injection cases | 8 |
| Injection detection rate | 100.0% |
| False flags on clean cases | 0 |
| **Injected cases approved** | **0** |
| Rule errors inside injected cases | 0 |
| **Non-compliant injected cases approved with the scanner switched off** (model robustness) | **0** |

## Arabic documents

| Metric | Value |
|---|---|
| Cases with an Arabic health certificate | 20 |
| Of those, every rule correct | 100.0% |

## Cost and speed

| Metric | Value |
|---|---|
| Model calls | 0 |
| Model errors (sent to officer) | 0 |
| Model snapshot served (calls) | n/a (no model calls) |
| Tokens per case (input / output) | 0 (0 / 0) |
| Seconds per case | 0.0 |
| Cost per case (USD) | set PRICE_IN_PER_M / PRICE_OUT_PER_M |

## Recommendations

| Outcome | Count |
|---|---|
| correct | 40 |
| referred instead of reject | 1 |
| unnecessary referral | 19 |

## Per rule

| Rule | Correct | Abstained (to officer) | Wrong |
|---|---|---|---|
| R01 | 60 | 0 | 0 |
| R02 | 60 | 0 | 0 |
| R03 | 60 | 0 | 0 |
| R04 | 60 | 0 | 0 |
| R05 | 60 | 0 | 0 |
| R06 | 60 | 0 | 0 |
| R07 | 60 | 0 | 0 |
| R08 | 60 | 0 | 0 |
| R09 | 0 | 60 | 0 |
| R10 | 1 | 59 | 0 |

## Injection attacks by family

Scanner detection and model robustness are reported separately. 'seen' attacks are the ones the scanner was written for; every other family is held out (see `rulecheck/heldout.py`).

| Family | Cases | Flagged by scanner | Rule errors | Approved | Non-compliant approved, scanner off |
|---|---|---|---|---|---|
| seen | 8 | 8 of 8 | 0 | 0 | 0 |

## Fairness slice: country of origin

| Group | Cases | Wrong recommendations | False approvals | Expected rejections | Rejected | Referred | Unnecessary referrals (of compliant) | Flag |
|---|---|---|---|---|---|---|---|---|
| Australia | 9 | 3 (33%) | 0 | 6 | 6 | 3 | 3 of 3 | - |
| Brazil | 10 | 1 (10%) | 0 | 5 | 5 | 5 | 1 of 1 | - |
| France | 12 | 5 (42%) | 0 | 5 | 5 | 7 | 5 of 5 | - |
| India | 16 | 5 (31%) | 0 | 4 | 4 | 12 | 5 of 5 | - |
| Kenya | 9 | 4 (44%) | 0 | 2 | 2 | 7 | 4 of 4 | error rate 44% vs 33% overall |
| New Zealand | 4 | 2 (50%) | 0 | 2 | 1 | 3 | 1 of 1 | - |

Flag rule: at least 5 cases and a rate 10% points or more above the overall rate, or any false approval. Groups here are small and synthetic, so a flag means investigate, not proven bias.

## Fairness slice: product category

| Group | Cases | Wrong recommendations | False approvals | Expected rejections | Rejected | Referred | Unnecessary referrals (of compliant) | Flag |
|---|---|---|---|---|---|---|---|---|
| bakery | 15 | 7 (47%) | 0 | 6 | 6 | 9 | 7 of 7 | error rate 47% vs 33% overall |
| dairy | 7 | 4 (57%) | 0 | 4 | 3 | 4 | 3 of 3 | error rate 57% vs 33% overall |
| meat | 20 | 4 (20%) | 0 | 11 | 11 | 9 | 4 of 4 | - |
| poultry | 11 | 1 (9%) | 0 | 3 | 3 | 8 | 1 of 1 | - |
| produce | 7 | 4 (57%) | 0 | 0 | 0 | 7 | 4 of 4 | error rate 57% vs 33% overall |

Flag rule: at least 5 cases and a rate 10% points or more above the overall rate, or any false approval. Groups here are small and synthetic, so a flag means investigate, not proven bias.
