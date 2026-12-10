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
| Tokens per case | 0 |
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
