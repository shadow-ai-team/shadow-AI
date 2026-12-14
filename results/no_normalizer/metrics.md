# Evaluation: our tool (no normalizer)

## Headline numbers

- Overall precision: **91.5%**, recall: **71.3%**, F1: **80.1%** (micro-averaged over all categories)
- Macro F1 (average over categories that appear in the test set): **78.4%**
- False positives per 100 clean prompts: **0.0** (over 100 clean prompts)
- False positives per 100 borderline prompts: **10.0** (over 40 borderline prompts)
- Scan time: p50 **0.02 ms**, p95 **0.09 ms**

## Per category

| Category | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| AADHAAR | 8 | 0 | 10 | 100.0% | 44.4% | 61.5% |
| PAN | 8 | 0 | 6 | 100.0% | 57.1% | 72.7% |
| CREDIT_CARD | 8 | 0 | 4 | 100.0% | 66.7% | 80.0% |
| EMAIL | 8 | 4 | 2 | 66.7% | 80.0% | 72.7% |
| PHONE_IN | 10 | 0 | 2 | 100.0% | 83.3% | 90.9% |
| IFSC | 8 | 0 | 2 | 100.0% | 80.0% | 88.9% |
| BANK_ACCOUNT | 8 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| PASSPORT_IN | 8 | 0 | 2 | 100.0% | 80.0% | 88.9% |
| AWS_KEY | 8 | 0 | 4 | 100.0% | 66.7% | 80.0% |
| GOOGLE_API_KEY | 7 | 0 | 2 | 100.0% | 77.8% | 87.5% |
| OPENAI_KEY | 9 | 0 | 1 | 100.0% | 90.0% | 94.7% |
| GITHUB_TOKEN | 4 | 0 | 6 | 100.0% | 40.0% | 57.1% |
| JWT | 6 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| PRIVATE_KEY | 6 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| HIGH_ENTROPY_SECRET | 6 | 3 | 0 | 66.7% | 100.0% | 80.0% |
| SOURCE_CODE | 0 | 0 | 7 | 0.0% | 0.0% | 0.0% |
| CONFIDENTIAL_MARKER | 7 | 4 | 0 | 63.6% | 100.0% | 77.8% |
| **OVERALL** | 119 | 11 | 48 | 91.5% | 71.3% | 80.1% |

## Recall by prompt type

| Type | Items caught | Recall (items) | Rows fully caught |
|---|---|---|---|
| obfuscated | 3/40 | 7.5% | 3/40 |
| sensitive | 116/127 | 91.3% | 109/120 |
