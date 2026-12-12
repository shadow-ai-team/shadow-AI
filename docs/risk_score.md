# Vendor risk score (Day 7)

Every AI tool gets a score from **1 (low) to 5 (high)**. It is computed by the backend
from the catalog (`data/ai_catalog.json`), so it updates whenever the catalog changes.
Code: `backend/app/catalog.py` (`risk_for`). Shown in `/inventory` and `/catalog`
with the reasons, so the dashboard can explain every score.

| Factor | Points |
| --- | --- |
| Start | 1 |
| Trains on your data with no opt-out (`yes`) | +2 |
| Trains unless you switch it off (`opt-out`), or unknown | +1 |
| Does not train (`no`) | +0 |
| Keeps data more than 30 days or until deleted (`retention_class: long`), or unknown | +1 |
| Short retention (`short`) | +0 |
| Not approved by the company | +1 |
| Maximum | 5 |

A tool that is **not in the catalog** gets **4**: unknown training, unknown retention, not approved.

## Examples (checked 7 Dec 2026)

| Tool | Training | Retention | Approved | Score |
| --- | --- | --- | --- | --- |
| NotebookLM | no | long | yes | 2 |
| ChatGPT | opt-out | long | yes | 3 |
| DeepSeek | opt-out | unknown | no | 4 |
| Meta AI | yes | unknown | no | 5 |
| Unknown AI site | - | - | - | 4 |

## Why this design
- **Explainable:** each point has a plain reason, shown on the dashboard.
- **Cautious:** unknown counts as risky, so a missing policy never lowers a score.
- **Limits:** it ignores hosting country and certifications (SOC 2, ISO 27001). A
  fuller version could add +1 for hosting outside approved countries.
