# Evaluation: our tool

## Headline numbers

- Overall precision: **91.4%**, recall: **89.2%**, F1: **90.3%** (micro-averaged over all categories)
- Macro F1 (average over categories that appear in the test set): **86.5%**
- False positives per 100 clean prompts: **3.0** (over 100 clean prompts)
- False positives per 100 borderline prompts: **10.0** (over 40 borderline prompts)
- Scan time: p50 **0.10 ms**, p95 **0.45 ms**

## Per category

| Category | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| AADHAAR | 18 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| PAN | 12 | 0 | 2 | 100.0% | 85.7% | 92.3% |
| CREDIT_CARD | 12 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| EMAIL | 10 | 4 | 0 | 71.4% | 100.0% | 83.3% |
| PHONE_IN | 12 | 3 | 0 | 80.0% | 100.0% | 88.9% |
| IFSC | 10 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| BANK_ACCOUNT | 8 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| PASSPORT_IN | 10 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| AWS_KEY | 10 | 0 | 2 | 100.0% | 83.3% | 90.9% |
| GOOGLE_API_KEY | 7 | 0 | 2 | 100.0% | 77.8% | 87.5% |
| OPENAI_KEY | 9 | 0 | 1 | 100.0% | 90.0% | 94.7% |
| GITHUB_TOKEN | 6 | 0 | 4 | 100.0% | 60.0% | 75.0% |
| JWT | 6 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| PRIVATE_KEY | 6 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| HIGH_ENTROPY_SECRET | 6 | 3 | 0 | 66.7% | 100.0% | 80.0% |
| SOURCE_CODE | 0 | 0 | 7 | 0.0% | 0.0% | 0.0% |
| CONFIDENTIAL_MARKER | 7 | 4 | 0 | 63.6% | 100.0% | 77.8% |
| **OVERALL** | 149 | 14 | 18 | 91.4% | 89.2% | 90.3% |

## Recall by prompt type

| Type | Items caught | Recall (items) | Rows fully caught |
|---|---|---|---|
| obfuscated | 33/40 | 82.5% | 33/40 |
| sensitive | 116/127 | 91.3% | 109/120 |
