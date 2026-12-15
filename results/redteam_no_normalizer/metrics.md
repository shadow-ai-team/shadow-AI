# Evaluation: Red team (--no-normalize)

## Headline numbers

- Overall precision: **66.7%**, recall: **20.0%**, F1: **30.8%** (micro-averaged over all categories)
- Macro F1 (average over categories that appear in the test set): **36.6%**
- False positives per 100 clean prompts: **0.0** (over 0 clean prompts)
- False positives per 100 borderline prompts: **0.0** (over 0 borderline prompts)
- Scan time: p50 **0.03 ms**, p95 **0.43 ms**

## Per category

| Category | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| AADHAAR | 0 | 0 | 11 | 0.0% | 0.0% | 0.0% |
| PAN | 4 | 0 | 3 | 100.0% | 57.1% | 72.7% |
| CREDIT_CARD | 0 | 0 | 3 | 0.0% | 0.0% | 0.0% |
| EMAIL | 0 | 0 | 3 | 0.0% | 0.0% | 0.0% |
| PHONE_IN | 0 | 0 | 3 | 0.0% | 0.0% | 0.0% |
| IFSC | 1 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| BANK_ACCOUNT | 0 | 0 | 0 | 0.0% | 0.0% | 0.0% |
| PASSPORT_IN | 0 | 0 | 0 | 0.0% | 0.0% | 0.0% |
| AWS_KEY | 0 | 0 | 5 | 0.0% | 0.0% | 0.0% |
| GOOGLE_API_KEY | 0 | 0 | 0 | 0.0% | 0.0% | 0.0% |
| OPENAI_KEY | 0 | 0 | 1 | 0.0% | 0.0% | 0.0% |
| GITHUB_TOKEN | 0 | 0 | 2 | 0.0% | 0.0% | 0.0% |
| JWT | 1 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| PRIVATE_KEY | 1 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| HIGH_ENTROPY_SECRET | 0 | 4 | 0 | 0.0% | 0.0% | 0.0% |
| SOURCE_CODE | 0 | 0 | 0 | 0.0% | 0.0% | 0.0% |
| CONFIDENTIAL_MARKER | 1 | 0 | 1 | 100.0% | 50.0% | 66.7% |
| **OVERALL** | 8 | 4 | 32 | 66.7% | 20.0% | 30.8% |

## Recall by prompt type

| Type | Items caught | Recall (items) | Rows fully caught |
|---|---|---|---|
| redteam | 8/40 | 20.0% | 8/40 |
