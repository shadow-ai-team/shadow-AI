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

## Run everything with Docker (backend + dashboard)

```powershell
copy backend\.env.example backend\.env    # then set SERVER_PEPPER
docker compose up --build
```
- Backend: http://localhost:8000/docs
- Dashboard: http://localhost:8501
- Both are bound to 127.0.0.1, so only this laptop can reach them.

## Security checks
- Threat model: [docs/threat_model.md](docs/threat_model.md)
- Red-team the running backend: `cd backend` then `python redteam.py` (writes docs/redteam_backend.md)
- Verify the audit log: http://localhost:8000/audit/verify
