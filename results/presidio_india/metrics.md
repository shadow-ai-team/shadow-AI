# Evaluation: Presidio + India recognizers

## Headline numbers

- Overall precision: **78.6%**, recall: **39.5%**, F1: **52.6%** (micro-averaged over all categories)
- Macro F1 (average over categories that appear in the test set): **33.3%**
- False positives per 100 clean prompts: **8.0** (over 100 clean prompts)
- False positives per 100 borderline prompts: **10.0** (over 40 borderline prompts)
- Scan time: p50 **7.30 ms**, p95 **18.19 ms**

## Per category

| Category | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| AADHAAR | 12 | 1 | 6 | 92.3% | 66.7% | 77.4% |
| PAN | 10 | 0 | 4 | 100.0% | 71.4% | 83.3% |
| CREDIT_CARD | 10 | 0 | 2 | 100.0% | 83.3% | 90.9% |
| EMAIL | 7 | 4 | 3 | 63.6% | 70.0% | 66.7% |
| PHONE_IN | 12 | 13 | 0 | 48.0% | 100.0% | 64.9% |
| IFSC | 0 | 0 | 10 | 0.0% | 0.0% | 0.0% |
| BANK_ACCOUNT | 8 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| PASSPORT_IN | 7 | 0 | 3 | 100.0% | 70.0% | 82.4% |
| AWS_KEY | 0 | 0 | 12 | 0.0% | 0.0% | 0.0% |
| GOOGLE_API_KEY | 0 | 0 | 9 | 0.0% | 0.0% | 0.0% |
| OPENAI_KEY | 0 | 0 | 10 | 0.0% | 0.0% | 0.0% |
| GITHUB_TOKEN | 0 | 0 | 10 | 0.0% | 0.0% | 0.0% |
| JWT | 0 | 0 | 6 | 0.0% | 0.0% | 0.0% |
| PRIVATE_KEY | 0 | 0 | 6 | 0.0% | 0.0% | 0.0% |
| HIGH_ENTROPY_SECRET | 0 | 0 | 6 | 0.0% | 0.0% | 0.0% |
| SOURCE_CODE | 0 | 0 | 7 | 0.0% | 0.0% | 0.0% |
| CONFIDENTIAL_MARKER | 0 | 0 | 7 | 0.0% | 0.0% | 0.0% |
| **OVERALL** | 66 | 18 | 101 | 78.6% | 39.5% | 52.6% |

## Recall by prompt type

| Type | Items caught | Recall (items) | Rows fully caught |
|---|---|---|---|
| obfuscated | 12/40 | 30.0% | 12/40 |
| sensitive | 54/127 | 42.5% | 49/120 |
