# Evaluation: Presidio (as shipped)

## Headline numbers

- Overall precision: **68.5%**, recall: **22.2%**, F1: **33.5%** (micro-averaged over all categories)
- Macro F1 (average over categories that appear in the test set): **19.0%**
- False positives per 100 clean prompts: **8.0** (over 100 clean prompts)
- False positives per 100 borderline prompts: **10.0** (over 40 borderline prompts)
- Scan time: p50 **7.18 ms**, p95 **15.83 ms**

## Per category

| Category | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| AADHAAR | 0 | 0 | 18 | 0.0% | 0.0% | 0.0% |
| PAN | 0 | 0 | 14 | 0.0% | 0.0% | 0.0% |
| CREDIT_CARD | 10 | 0 | 2 | 100.0% | 83.3% | 90.9% |
| EMAIL | 7 | 4 | 3 | 63.6% | 70.0% | 66.7% |
| PHONE_IN | 12 | 13 | 0 | 48.0% | 100.0% | 64.9% |
| IFSC | 0 | 0 | 10 | 0.0% | 0.0% | 0.0% |
| BANK_ACCOUNT | 8 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| PASSPORT_IN | 0 | 0 | 10 | 0.0% | 0.0% | 0.0% |
| AWS_KEY | 0 | 0 | 12 | 0.0% | 0.0% | 0.0% |
| GOOGLE_API_KEY | 0 | 0 | 9 | 0.0% | 0.0% | 0.0% |
| OPENAI_KEY | 0 | 0 | 10 | 0.0% | 0.0% | 0.0% |
| GITHUB_TOKEN | 0 | 0 | 10 | 0.0% | 0.0% | 0.0% |
| JWT | 0 | 0 | 6 | 0.0% | 0.0% | 0.0% |
| PRIVATE_KEY | 0 | 0 | 6 | 0.0% | 0.0% | 0.0% |
| HIGH_ENTROPY_SECRET | 0 | 0 | 6 | 0.0% | 0.0% | 0.0% |
| SOURCE_CODE | 0 | 0 | 7 | 0.0% | 0.0% | 0.0% |
| CONFIDENTIAL_MARKER | 0 | 0 | 7 | 0.0% | 0.0% | 0.0% |
| **OVERALL** | 37 | 17 | 130 | 68.5% | 22.2% | 33.5% |

## Recall by prompt type

| Type | Items caught | Recall (items) | Rows fully caught |
|---|---|---|---|
| obfuscated | 6/40 | 15.0% | 6/40 |
| sensitive | 31/127 | 24.4% | 28/120 |
