# Comparison with existing tools

Same 300 synthetic prompts for every tool (100 clean prompts). Each baseline is scored only on the categories it is designed to find.

## Personal data (Presidio's job)

| Tool | Precision | Recall | F1 | False alarms / 100 clean prompts |
|---|---|---|---|---|
| Our tool | 100.0% | 100.0% | 100.0% | 0.0 |
| Presidio (as shipped) | 68.5% | 39.4% | 50.0% | 8.0 |
| Presidio + India recognizers | 78.6% | 70.2% | 74.2% | 8.0 |

Per category (recall / precision):

| Category | Our tool | Presidio (as shipped) | Presidio + India recognizers |
|---|---|---|---|
| AADHAAR | 100.0% / 100.0% | 0.0% / 0.0% | 66.7% / 92.3% |
| PAN | 100.0% / 100.0% | 0.0% / 0.0% | 71.4% / 100.0% |
| CREDIT_CARD | 100.0% / 100.0% | 83.3% / 100.0% | 83.3% / 100.0% |
| EMAIL | 100.0% / 100.0% | 70.0% / 63.6% | 70.0% / 63.6% |
| PHONE_IN | 100.0% / 100.0% | 100.0% / 48.0% | 100.0% / 48.0% |
| IFSC | 100.0% / 100.0% | 0.0% / 0.0% | 0.0% / 0.0% |
| BANK_ACCOUNT | 100.0% / 100.0% | 100.0% / 100.0% | 100.0% / 100.0% |
| PASSPORT_IN | 100.0% / 100.0% | 0.0% / 0.0% | 70.0% / 100.0% |

## Secrets (Gitleaks' job)

| Tool | Precision | Recall | F1 | False alarms / 100 clean prompts |
|---|---|---|---|---|
| Our tool | 100.0% | 100.0% | 100.0% | 0.0 |
| Gitleaks | 84.6% | 55.9% | 67.3% | 0.0 |

Per category (recall / precision):

| Category | Our tool | Gitleaks |
|---|---|---|
| AWS_KEY | 100.0% / 100.0% | 8.3% / 100.0% |
| GOOGLE_API_KEY | 100.0% / 100.0% | 77.8% / 100.0% |
| OPENAI_KEY | 100.0% / 100.0% | 0.0% / 0.0% |
| GITHUB_TOKEN | 100.0% / 100.0% | 80.0% / 100.0% |
| JWT | 100.0% / 100.0% | 100.0% / 100.0% |
| PRIVATE_KEY | 100.0% / 100.0% | 100.0% / 100.0% |
| HIGH_ENTROPY_SECRET | 100.0% / 100.0% | 83.3% / 45.5% |

## Categories no baseline covers

Source code and confidential markers are not detected by Presidio or Gitleaks, so there is nothing to compare. Our own numbers for them:

| Category | Our recall | Our precision |
|---|---|---|
| SOURCE_CODE | 100.0% | 100.0% |
| CONFIDENTIAL_MARKER | 100.0% | 100.0% |

## How to read this fairly

- Presidio ran on raw text with a minimum confidence score (see the value used in run_presidio.py). Out of the box it has no Aadhaar, PAN or passport recognizer, so low recall there is a missing feature, not a bug. The India row shows what it does once those are switched on.
- Presidio entity names were mapped to our categories by hand (ENTITY_MAP in run_presidio.py). BANK_ACCOUNT uses US_BANK_NUMBER and IBAN_CODE, which is a loose match for Indian account numbers.
- Gitleaks ran with its default rules only, one file per prompt.
- Our fake keys only copy the shape of real ones. If a baseline scores 0% on a key type, check whether the generated key matches that tool's pattern before concluding it is weak.
- Our detector was tuned on these same 300 prompts (Day 9); Presidio and Gitleaks were not. Read the 'Our tool' columns as after-tuning numbers, not as a fair head-to-head. For an honest number use the held-out set (docs/evaluation.md).
- Synthetic data, 300 prompts: treat small differences as noise.
