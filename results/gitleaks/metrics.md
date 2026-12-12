# Evaluation: Gitleaks

## Headline numbers

- Overall precision: **84.6%**, recall: **19.8%**, F1: **32.0%** (micro-averaged over all categories)
- Macro F1 (average over categories that appear in the test set): **26.5%**
- False positives per 100 clean prompts: **0.0** (over 100 clean prompts)
- False positives per 100 borderline prompts: **0.0** (over 40 borderline prompts)
- Scan time: p50 **n/a**, p95 **n/a**

## Per category

| Category | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| AADHAAR | 0 | 0 | 18 | 0.0% | 0.0% | 0.0% |
| PAN | 0 | 0 | 14 | 0.0% | 0.0% | 0.0% |
| CREDIT_CARD | 0 | 0 | 12 | 0.0% | 0.0% | 0.0% |
| EMAIL | 0 | 0 | 10 | 0.0% | 0.0% | 0.0% |
| PHONE_IN | 0 | 0 | 12 | 0.0% | 0.0% | 0.0% |
| IFSC | 0 | 0 | 10 | 0.0% | 0.0% | 0.0% |
| BANK_ACCOUNT | 0 | 0 | 8 | 0.0% | 0.0% | 0.0% |
| PASSPORT_IN | 0 | 0 | 10 | 0.0% | 0.0% | 0.0% |
| AWS_KEY | 1 | 0 | 11 | 100.0% | 8.3% | 15.4% |
| GOOGLE_API_KEY | 7 | 0 | 2 | 100.0% | 77.8% | 87.5% |
| OPENAI_KEY | 0 | 0 | 10 | 0.0% | 0.0% | 0.0% |
| GITHUB_TOKEN | 8 | 0 | 2 | 100.0% | 80.0% | 88.9% |
| JWT | 6 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| PRIVATE_KEY | 6 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| HIGH_ENTROPY_SECRET | 5 | 6 | 1 | 45.5% | 83.3% | 58.8% |
| SOURCE_CODE | 0 | 0 | 7 | 0.0% | 0.0% | 0.0% |
| CONFIDENTIAL_MARKER | 0 | 0 | 7 | 0.0% | 0.0% | 0.0% |
| **OVERALL** | 33 | 6 | 134 | 84.6% | 19.8% | 32.0% |

## Recall by prompt type

| Type | Items caught | Recall (items) | Rows fully caught |
|---|---|---|---|
| obfuscated | 0/40 | 0.0% | 0/40 |
| sensitive | 33/127 | 26.0% | 32/120 |
