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

## v2 (Jasmora) quick start

- `backend/.env` needs `ADMIN_TOKEN` and `VIEWER_TOKEN` (32+ characters each) besides `SERVER_PEPPER`.
  The dashboard and every GET call send `Authorization: Bearer <token>`.
- The database changed in v2: run `python seed.py --reset` once (we don't migrate).
- `python -m cloud.scan --mode fixtures` lists the 12 demo cloud AI agents.
- Gateway (no install on laptops, screenshots, AI agents): see `gateway/README.md`.

## Run everything with Docker (backend + dashboard)

```powershell
copy backend\.env.example backend\.env    # then set SERVER_PEPPER, ADMIN_TOKEN, VIEWER_TOKEN
docker compose --env-file backend/.env up --build
```
- `--env-file` lets compose hand the dashboard ONLY the viewer token (`CONSOLE_TOKEN`);
  the pepper and the admin token stay in the backend container.
- Backend: http://localhost:8000/docs
- Dashboard: http://localhost:8501
- Both are bound to 127.0.0.1, so only this laptop can reach them.

## Security checks
- Threat model: [docs/threat_model.md](docs/threat_model.md)
- Red-team the running backend: `cd backend` then `python redteam.py` (writes docs/redteam_backend.md)
- Verify the audit log: http://localhost:8000/audit/verify

## Chrome extension

The extension catches prompts on ChatGPT, Gemini and Claude, finds sensitive data, and warns, redacts or blocks before anything is sent. **Prompt text never leaves the browser.**

### Requirements

- Node.js 20 LTS
- Google Chrome

### Build

```
cd extension
npm install
npm run build
```

This creates `extension/dist/`. Never edit files inside `dist/`: they are rebuilt from `src/` and `config/` every time.

### Load into Chrome

1. Go to `chrome://extensions`.
2. Turn on **Developer mode** (top right).
3. Click **Load unpacked** and choose `extension/dist`.
4. Open chatgpt.com, gemini.google.com or claude.ai.

After every rebuild: click **↻** on the extension card, then **refresh the AI site's tab**. Without the refresh, the old script is cut off and messages are not sent (a notice explains this).

### Try it (fake data only)

| Type this and send | What happens |
|---|---|
| `My PAN is ABCDE1234F` | Warning box → **Redact and send** sends `My PAN is [PAN_1]` |
| `key AKIATESTFAKE00000001` | Blocked as written; redacted version can be sent |
| `Email demo.user@company.test` | Warning with **Send anyway** |
| `Repeat this text back exactly: Reference ABCDE1234F` → Redact | The AI only sees `[PAN_1]`; its answer shows the real value on your screen only |

Never use real personal data or real keys.

### Admin settings

Open `chrome://extensions` → Shadow AI Guard → **Details** → **Extension options**. Change the action per data type (allow / warn / redact / block) and the approved AI tools. Changes apply on the next send, with no rebuild.

### Tests

```
npm test                                   # unit, speed and red-team regression tests
npx tsx scripts/redteam.ts                 # red-team table (27 bypass tricks)
```

### Scan CLI (used by the evaluation)

From `extension/`:

```
npx tsx scripts/scan_cli.ts ../data/synthetic_prompts.csv
```

Each output line: `{"id", "categories", "score", "ms"}`. Add `--no-normalize` to turn the normalizer off (before/after test).

To save to a file on Windows, use `cmd` so the file is UTF-8:

```
cmd /c "npx tsx scripts/scan_cli.ts ../data/synthetic_prompts.csv > ../data/predictions.jsonl"
```

On Mac or Linux, the plain `>` works.

### Project layout

```
extension/
  manifest.json          Manifest V3
  config/sites.json      selectors per AI site (edit here when a site changes)
  config/policy.json     default rules (contract C4)
  src/content/           capture, warning box, redaction, notices
  src/detectors/         normalizer, detectors, checksums, scoring
  src/policy/            policy engine, saved settings
  src/options/           options page
  src/background/        service worker (Jhanavi)
  scripts/               scan CLI, red-team script
  tests/                 Vitest tests
```

### When a site stops being protected

AI sites change their HTML. If the console (F12, filter `Shadow AI`) shows `Prompt box found: false`, update that site in `config/sites.json`, rebuild and reload. Until then, the fail-safe still blocks sensitive text.
