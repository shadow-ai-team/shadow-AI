# Evaluation: Red team

## Headline numbers

- Overall precision: **25.0%**, recall: **5.0%**, F1: **8.3%** (micro-averaged over all categories)
- Macro F1 (average over categories that appear in the test set): **5.6%**
- False positives per 100 clean prompts: **0.0** (over 0 clean prompts)
- False positives per 100 borderline prompts: **0.0** (over 0 borderline prompts)
- Scan time: p50 **0.17 ms**, p95 **1.27 ms**

## Per category

| Category | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| AADHAAR | 1 | 0 | 10 | 100.0% | 9.1% | 16.7% |
| PAN | 0 | 0 | 7 | 0.0% | 0.0% | 0.0% |
| CREDIT_CARD | 0 | 0 | 3 | 0.0% | 0.0% | 0.0% |
| EMAIL | 1 | 0 | 2 | 100.0% | 33.3% | 50.0% |
| PHONE_IN | 0 | 0 | 3 | 0.0% | 0.0% | 0.0% |
| IFSC | 0 | 0 | 1 | 0.0% | 0.0% | 0.0% |
| BANK_ACCOUNT | 0 | 0 | 0 | 0.0% | 0.0% | 0.0% |
| PASSPORT_IN | 0 | 0 | 0 | 0.0% | 0.0% | 0.0% |
| AWS_KEY | 0 | 0 | 5 | 0.0% | 0.0% | 0.0% |
| GOOGLE_API_KEY | 0 | 0 | 0 | 0.0% | 0.0% | 0.0% |
| OPENAI_KEY | 0 | 0 | 1 | 0.0% | 0.0% | 0.0% |
| GITHUB_TOKEN | 0 | 0 | 2 | 0.0% | 0.0% | 0.0% |
| JWT | 0 | 0 | 1 | 0.0% | 0.0% | 0.0% |
| PRIVATE_KEY | 0 | 0 | 1 | 0.0% | 0.0% | 0.0% |
| HIGH_ENTROPY_SECRET | 0 | 6 | 0 | 0.0% | 0.0% | 0.0% |
| SOURCE_CODE | 0 | 0 | 0 | 0.0% | 0.0% | 0.0% |
| CONFIDENTIAL_MARKER | 0 | 0 | 2 | 0.0% | 0.0% | 0.0% |
| **OVERALL** | 2 | 6 | 38 | 25.0% | 5.0% | 8.3% |

## Recall by prompt type

| Type | Items caught | Recall (items) | Rows fully caught |
|---|---|---|---|
| redteam | 2/40 | 5.0% | 2/40 |
