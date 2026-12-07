# Shadow AI Discovery & Data Leakage Prevention

A Chrome extension, a FastAPI backend and a Streamlit dashboard that discover which AI tools employees use and stop sensitive data (PII, secrets, source code) from being pasted into them. The prompt text never leaves the browser; only signed metadata reaches the backend.

UNSW Bengaluru group project, guided by Ashok Kalappa (BISO, HCL).

| Role | Person | Folder |
| --- | --- | --- |
| A - Extension & Detection | Sweethe | `extension/` |
| B - Discovery, Backend & Security | Jhanavi | `backend/`, `extension/src/background/`, `data/ai_catalog.json` |
| C - Dashboard, Data & Evaluation | Manishka | `dashboard/`, `eval/`, `data/generate_prompts.py` |

Team rules and formats: see [docs/contracts.md](docs/contracts.md).

## Run the backend

```powershell
cd backend
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload     # then open http://localhost:8000/health
pytest                            # run the tests
```
