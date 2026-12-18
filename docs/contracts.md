# Team contracts

Source of truth for formats shared between Sweethe (A), Jhanavi (B) and Manishka (C). Copied from Section 2 of the 10-day plans. **Change only after the whole team agrees**, and note the change at the bottom.

These formats are the glue between the three of us. They are identical in all three PDFs. **Nobody changes a contract alone.** If a change is needed, agree it at a sync, update docs/contracts.md in the repo, and tell the other two.

## C1. Repo layout and branches

```
shadow-ai/
  extension/           (Sweethe owns, except background/)
    manifest.json
    src/content/       content script, modal UI
    src/detectors/     normalizer + detectors + scoring
    src/policy/        policy engine
    src/options/       options page
    src/background/    service worker  (Jhanavi owns this folder)
    config/sites.json  selectors per AI site
    config/ai_catalog.json   (copied from data/ by the build)
    config/policy.json
    scripts/scan_cli.ts      CLI used by evaluation
    tests/
  backend/             (Jhanavi)  app/main.py, app/models.py, app/security.py, tests/
  dashboard/           (Manishka) app.py, pages/
  eval/                (Manishka) evaluate.py, run_presidio.py, run_gitleaks.py
  data/                ai_catalog.json (Jhanavi), generate_prompts.py (Manishka)
  docs/                contracts.md, threat_model.md, compliance_mapping.md, report/

Branches: main is protected (1 review needed). Work on feature/<name>-<thing>,
e.g. feature/sweethe-pii-detectors. Merge every evening at 18:30.
```

## C2. Category names (use exactly these strings)

```
PII:     AADHAAR, PAN, CREDIT_CARD, EMAIL, PHONE_IN, IFSC, BANK_ACCOUNT, PASSPORT_IN
Secrets: AWS_KEY, GOOGLE_API_KEY, OPENAI_KEY, GITHUB_TOKEN, JWT, PRIVATE_KEY,
         HIGH_ENTROPY_SECRET
Other:   SOURCE_CODE, CONFIDENTIAL_MARKER
```

## C3. Detection result (TypeScript, returned by scan(text))

```
interface Match {
  category: string;      // one of C2
  start: number;         // index in the ORIGINAL text
  end: number;           // exclusive
  confidence: "high" | "medium" | "low";
}
interface DetectionResult {
  categories: string[];  // unique, sorted
  matches: Match[];
  score: number;         // 0..1, see weights in Sweethe's plan
  ms: number;            // scan time in milliseconds
}
// The matched VALUE is never put into an event or sent anywhere.
```

## C4. Policy file (extension/config/policy.json)

```
{
  "rules": {
    "AWS_KEY": "block", "OPENAI_KEY": "block", "GITHUB_TOKEN": "block",
    "GOOGLE_API_KEY": "block", "PRIVATE_KEY": "block", "JWT": "redact",
    "HIGH_ENTROPY_SECRET": "warn",
    "AADHAAR": "redact", "PAN": "redact", "CREDIT_CARD": "redact",
    "BANK_ACCOUNT": "redact", "PASSPORT_IN": "redact", "IFSC": "warn",
    "PHONE_IN": "warn", "EMAIL": "warn",
    "SOURCE_CODE": "warn", "CONFIDENTIAL_MARKER": "warn"
  },
  "unapproved_tool_with_any_sensitive": "block",
  "default": "allow"
}
Severity order: allow < warn < redact < block. Final action = the most severe.
```

## C5. AI catalog entry (data/ai_catalog.json, a JSON array)

```
{
  "domain": "chatgpt.com",          // match the domain and its subdomains
  "name": "ChatGPT", "vendor": "OpenAI",
  "category": "chatbot",            // chatbot | code | image | writing | search | other
  "hosting_country": "US",
  "status": "approved",             // approved | unapproved
  "trains_on_data": "opt-out",      // yes | no | opt-out | unknown
  "retention": "30 days",           // free text, "unknown" if not found
  "retention_class": "long",        // short (<=30 days) | long | unknown  (used by the risk score)
  "risk": 3                         // 1 (low) .. 5 (high), computed by Jhanavi
}
```

## C6. Messages from content script to service worker

```
chrome.runtime.sendMessage({
  kind: "incident",
  ai_tool: "chatgpt.com",
  categories: ["PAN", "AWS_KEY"],
  sensitivity_score: 0.87,
  action: "redacted",          // allowed | warned | redacted | blocked | overridden
  reason_code: null            // only for overridden: business_need | false_positive | other
})
// Content script asks for tool status before deciding:
chrome.runtime.sendMessage({ kind: "tool_status", domain: "chatgpt.com" })
  -> { status: "approved" | "unapproved" | "unknown" }
// A free-text override reason is NEVER sent (it could contain sensitive data).
```

## C7. Events the service worker sends to the backend

```
POST /events   headers: X-Device-Id: <device_id>
                         X-Sent-At:   <ISO time the request is SENT, e.g. 2026-12-08T10:15:00Z>
                         X-Signature: hex(HMAC_SHA256(device_key, sent_at + "\n" + raw_body_bytes))
body (one of):
{ "type": "incident", "ai_tool": "chatgpt.com", "tool_status": "unapproved",
  "categories": ["PAN","AWS_KEY"], "sensitivity_score": 0.87, "action": "redacted",
  "reason_code": null, "extension_version": "0.3.0",
  "timestamp": "2026-12-08T10:15:00Z", "nonce": "<32 hex chars, random>" }

{ "type": "visit", "ai_tool": "perplexity.ai", "tool_status": "unknown",
  "needs_review": true, "extension_version": "0.3.0",
  "timestamp": "...", "nonce": "..." }

{ "type": "ext_inventory", "extensions": [{"id": "...", "name": "AI Writer"}],
  "extension_version": "0.3.0", "timestamp": "...", "nonce": "..." }

POST /heartbeat  (same two headers)
{ "extension_version": "0.3.0", "timestamp": "...", "nonce": "..." }

Backend rules: 401 if a header is missing, the device is unknown or the
signature is wrong; 401 if X-Sent-At is more than 300 s from server time;
409 if the nonce was already used; 422 if the event "timestamp" is more than
5 min in the future or older than 7 days. "timestamp" = when it HAPPENED
(queued events can be up to 7 days old); X-Sent-At = when it was SENT.
The user id is NOT in the event. The backend adds it from the device record.
```

## C8. Backend API

```
POST /register   {"email": "demo.user@company.test", "extension_version": "0.3.0",
                  "enroll_code": null}     (required only if ENROLL_CODE is set, else 403)
                 -> {"device_id": "dev-<8 hex>", "device_key": "<64 hex>"}
                 backend stores user_id = HMAC_SHA256(SERVER_PEPPER, lower(email));
                 the raw email is NOT stored.
POST /events     see C7          POST /heartbeat   see C7
GET  /inventory  -> [{ai_tool, name, vendor, status, risk, visits, users,
                      incidents, needs_review, last_seen}]
GET  /incidents?limit=200 -> [{id, timestamp, user_id, device_id, ai_tool,
                      tool_status, categories, sensitivity_score, action, reason_code}]
GET  /stats      -> {total_incidents, by_action:{...}, by_category:{...},
                      by_day:[{day, incidents}], top_tools:[{ai_tool, incidents}]}
GET  /devices    -> [{device_id, user_id, last_seen, status}]
                      status = online | possibly_disabled (silent > 3 min)
GET  /extensions -> [{name, id, devices}]   (each ext_inventory report REPLACES that device's list)
GET  /catalog    -> [{domain, name, vendor, category, status, trains_on_data, retention,
                      hosting_country, risk, risk_reasons, source}]  riskiest first
     /inventory rows also carry risk (1-5) and risk_reasons
GET  /audit/verify -> {ok: true, entries: 412}  or  {ok: false, broken_at: 57, reason: "..."}
Rate limit: more than 60 requests per device per minute -> 429 (RATE_LIMIT_PER_MIN in .env)
GET  /health     -> {ok: true}
Base URL for local work: http://localhost:8000
```

## C9. Test data and the scan CLI

```
data/synthetic_prompts.csv   columns:
  id, prompt, type, expected_categories
  type = clean | sensitive | borderline | obfuscated | redteam
  expected_categories = pipe-separated C2 names, empty for clean. e.g. "PAN|AWS_KEY"
  Generated by data/generate_prompts.py with Faker seed 42, so everyone
  regenerates the identical file. Do not commit the CSV if GitHub push
  protection complains about fake keys; just run the script.

Scan CLI (Sweethe builds, Manishka uses):
  cd extension && npx tsx scripts/scan_cli.ts ../data/synthetic_prompts.csv \
       > ../data/predictions.jsonl
  flags: --no-normalize  (turns the normalizer off, for the before/after test)
  each output line: {"id": "p0001", "categories": ["PAN"], "score": 0.6, "ms": 1.8}
```

## C10. Daily rhythm (all 10 days)

| Time | What |
| --- | --- |
| 09:30 (15 min) | Stand-up: yesterday, today, blockers |
| 13:30 (10 min) | Quick sync: any contract questions |
| 18:30 (30 min) | Merge to main, then each person demos today's work to the other two |
| After 18:30 | Fix what broke in the merge; write 3 lines in docs/log.md |

# v2 (Dec 2026): Jasmora

v1 contracts C1–C10 above stay as they are. v2 adds C11–C15.

## C11: Endpoint agent events (extends C6 / `POST /events`)

Same signing as v1 (C7): headers `X-Device-Id`, `X-Sent-At`, `X-Signature = hex(HMAC_SHA256(device_key, sent_at + "\n" + raw_body))`, same nonce rules.

New optional field on **every** event: `"surface": "browser" | "desktop"` (default `"browser"`).

**a) Desktop incident**
```json
{ "type": "incident", "surface": "desktop", "channel": "clipboard",
  "ai_tool": "desktop:chatgpt", "tool_status": "approved",
  "categories": ["PAN"], "sensitivity_score": 0.7, "action": "redacted",
  "timestamp": "2026-12-18T10:15:00Z", "nonce": "<32 hex>" }
```
- `channel`: `"clipboard"` (only value in v2).
- `ai_tool`: `"desktop:" + app id` from C15.
- `action`: `"warned" | "redacted" | "blocked"`.

**b) Desktop AI app inventory** (each report **replaces** that device's list)
```json
{ "type": "app_inventory", "surface": "desktop",
  "apps": [ { "id": "chatgpt", "name": "ChatGPT", "running": true } ],
  "timestamp": "...", "nonce": "..." }
```
Max 50 apps. `id` must exist in C15.

**c) Local agent inventory** (each report **replaces** that device's list)
```json
{ "type": "agent_inventory", "surface": "desktop",
  "agents": [ { "source": "claude_desktop_mcp", "kind": "mcp_server",
                "name": "filesystem", "command": "npx" } ],
  "timestamp": "...", "nonce": "..." }
```
- `source`: `"claude_desktop_mcp" | "cursor_mcp" | "vscode_mcp" | "ollama" | "lmstudio"`
- `kind`: `"mcp_server" | "local_model"`
- `command`: **base name only** (`npx`, `uvx`, `node`, `python`, `docker`), or the model tag for local models (`llama3.2:3b`).
- **Never send args, env vars, paths or tokens.** MCP configs often contain API keys.
- Max 100 entries.

## C12: Cloud AI agent record (output of B's collectors)
```json
{ "id": "aws:111122223333:bedrock-agent:AGT01",
  "cloud": "aws", "account": "111122223333", "region": "ap-south-1",
  "name": "support-bot", "kind": "bedrock_agent",
  "identity": "arn:aws:iam::111122223333:role/support-bot-role",
  "model": "anthropic.claude-3-haiku",
  "permissions": { "actions": ["s3:*", "bedrock:InvokeModel"], "admin": false, "wildcard": true },
  "data_access": [ { "type": "s3_bucket", "name": "customer-kyc-docs", "access": "write", "sensitive": true } ],
  "findings": [ { "code": "WILDCARD_ACTION", "severity": "high", "detail": "s3:* on *" } ],
  "owner": null, "last_seen": "2026-12-18T09:00:00Z",
  "risk": 5, "risk_reasons": ["wildcard action +2", "writes sensitive data +1", "no owner +1"] }
```
- `cloud`: `"aws" | "azure" | "gcp"`
- `kind`: `"bedrock_agent" | "lambda_ai" | "sagemaker_endpoint" | "azure_openai" | "azure_ml" | "vertex_endpoint" | "vertex_agent"`
- Finding `code` values: `WILDCARD_ACTION`, `ADMIN_ROLE`, `DATA_WRITE`, `SENSITIVE_DATA_ACCESS`, `PUBLIC_EXPOSURE`, `CROSS_ACCOUNT_TRUST`, `PASSROLE`, `SECRETS_ACCESS`, `NO_OWNER_TAG`
- `severity`: `"low" | "medium" | "high"`

**Agent risk score (1–5):** start at 1. Then add: `ADMIN_ROLE` +2 · `WILDCARD_ACTION` +2 · `SENSITIVE_DATA_ACCESS` or `DATA_WRITE` +1 · `PUBLIC_EXPOSURE` or `CROSS_ACCOUNT_TRUST` +1 · `PASSROLE` or `SECRETS_ACCESS` +1 · `NO_OWNER_TAG` +1. Cap at 5. Each finding counts once.

## C13: New API endpoints (backend v2)

All **GET** endpoints (old and new) now need `Authorization: Bearer <token>` (C14). Device-signed POSTs are unchanged.

| Method & path | Role | Returns |
|---|---|---|
| `POST /cloud/scan` body `{"mode":"fixtures"\|"live","clouds":["aws","azure","gcp"]}` | admin | `{"scanned": 12, "by_cloud": {"aws": 5, ...}}` |
| `GET /agents?cloud=&min_risk=` | viewer | list of C12 records, highest risk first |
| `GET /agents/{id}` | viewer | one C12 record |
| `GET /endpoints` | viewer | `[{device_id, user_id, status, last_heartbeat, apps:[...], agents:[...], extensions:[...]}]` |
| `GET /overview` | viewer | see below |
| `GET /graph?days=14` | viewer | `{nodes:[{id,label,type,risk}], edges:[{source,target,label,weight}]}` |
| `GET /auth/whoami` | viewer | `{"role": "admin"\|"viewer"}` |

`/overview` returns:
```json
{ "browser_tools": 9, "desktop_apps": 4, "local_agents": 6, "cloud_agents": 12,
  "incidents_7d": {"browser": 31, "desktop": 7},
  "high_risk": [ {"kind": "cloud_agent|ai_tool|desktop_app", "id": "...", "name": "...", "risk": 5, "why": "..."} ],
  "devices": {"online": 6, "possibly_disabled": 1},
  "audit_ok": true }
```

**Graph node `type`:** `"device" | "cloud_agent" | "data" | "ai_tool"`. **Edges:**

- `device → data` (label = category, weight = incident count)
- `data → ai_tool` (browser site or `desktop:` app)
- `cloud_agent → data` (label = `read` / `write`; data = bucket / store name)
- `cloud_agent → ai_tool` (the model)

Device nodes use `user_id` (the keyed hash), **never** an email.

## C14: Console login (closes the v1 "no login" limit)

- `.env` holds `ADMIN_TOKEN` and `VIEWER_TOKEN`: long random strings, never committed. `.env.example` shows placeholders.
- Missing or wrong token → **401**. Viewer calling an admin route → **403**.
- Compare tokens with `hmac.compare_digest` (constant time).
- The dashboard asks for the token on a login screen (kept in `st.session_state`), or reads `CONSOLE_TOKEN` from the environment in Docker.

## C15: Desktop AI app catalog: `data/ai_desktop_apps.json` (owner A, read by B)
```json
[ { "id": "chatgpt", "name": "ChatGPT", "vendor": "OpenAI",
    "process_names": ["ChatGPT.exe", "ChatGPT"], "window_hints": ["ChatGPT"],
    "approved": true, "catalog_tool": "chatgpt.com" } ]
```
Include at least: chatgpt, claude, copilot (Windows), cursor, vscode (Copilot), windsurf, perplexity, ollama, lmstudio, notion (AI), zoom (AI companion), slack (AI). `catalog_tool` links to the v1 `data/ai_catalog.json` entry so the **vendor risk score is reused**.


## C16. Gateway events (added 18 Dec after the Accenture MD's feedback)

The gateway (folder `gateway/`) registers once like a device and signs its events exactly as in C7.
- Every event may carry `"surface": "browser" | "gateway" | "desktop"` (default browser).
- `"channel": "text" | "image" | "clipboard"`: image = found inside a screenshot by OCR.
- Gateway incidents have no user (one gateway serves everyone); user mapping via proxy/SSO login is future work.
- Screenshots: sensitive words are **blacked out** in the image (redact/block categories) and the
  cleaned image is sent on; on an unapproved/blocked tool the upload is blocked instead.
- `GET /device/policy` (signed, empty body) returns the current settings (C17) for the gateway and the extension.

## C17. Settings (admin only)

| Method & path | Role | Body / returns |
|---|---|---|
| `GET /settings` | viewer | `{rules:{CATEGORY: allow\|warn\|redact\|block}, unapproved_tool_with_any_sensitive, default, tool_status:{domain: approved\|unapproved\|blocked}, updated_at}` |
| `PUT /settings` | **admin** (viewer 403) | any of `rules`, `unapproved_tool_with_any_sensitive`, `tool_status`; unknown keys 422 → `{ok, changed:[...], settings}` |
| `GET /settings/history` | viewer | `[{timestamp, by, changed:[...]}]` |

Every change is a `settings_change` entry in the audit chain. `tool_status` overrides the catalog everywhere (inventory, gateway, extension).

## C18. AI agents seen at the gateway

Agents (scripts, bots, LangChain apps) calling AI APIs (api.openai.com, api.anthropic.com, Bedrock,
Azure OpenAI, Gemini API ...) are recorded as `type: "agent_call"` events:
`{ai_tool: "<api host>", agent: "<sdk> @ <client ip>", model, categories, action, surface:"gateway"}`.
`agent` max 80 chars `[A-Za-z0-9._:@ /()-]`, `model` max 80 chars. The agent's own API key is never sent.

`GET /ai-agents` (viewer) → `[{agent, calls, apis, models, data_types:{CATEGORY:n}, redacted, blocked, risk, risk_reasons, last_seen}]`.
Risk: start 1; sends secrets +2; sends personal data +1; uses an AI API not in the catalog +1; cap 5.

`/overview` also returns `gateway_agents` and `incidents_7d.gateway`; `/graph` adds `ai_agent` nodes.

## C19. Who sent it: per-person identity at the gateway

- The gateway registers with `{"email": "gateway@...", "kind": "gateway", "gateway_code": "<GATEWAY_CODE>"}`.
  The backend accepts `kind: "gateway"` only if `gateway_code` equals the backend's `GATEWAY_CODE` (32+ chars), else 403.
- Users sign in to the proxy once (`mitmdump --proxyauth @users.htpasswd`, bcrypt hashes; in a company: the existing proxy / SSO).
- Gateway events (incident, visit) may carry `user_email` (max 200, one `@`). The backend turns it into the keyed id
  `u-` + HMAC(SERVER_PEPPER, email) **at once** (the same id that person's extension gets) and never stores the email.
- Only a device of kind `gateway` may send `user_email`; any other device gets 403. `agent_call` events never carry a person.
- No proxy login → the event keeps the gateway's own id (shown as "gateway (no login)" in `/graph`).

## Change log

| Date | Change | Agreed by |
| --- | --- | --- |
| 2026-12-07 | C7: signature now covers X-Sent-At + body, so queued (offline) events can be resent later with a fresh nonce. Only Jhanavi's code signs, so no change for A or C. | Jhanavi (owner of both ends) |
| 2026-12-07 | C8: optional enroll_code on /register. | Jhanavi |
| 2026-12-07 | C6 also accepts kind "register" and "device_info" (from the registration page only). | Jhanavi |
| 2026-12-07 | C5: optional fields source, notes, checked added for researched tools. | Jhanavi |
| 2026-12-10 | C5: retention_class added. C8: /catalog, risk + risk_reasons on /inventory, 429 rate limit, ext_inventory replaces the device's list, audit reason text. | Jhanavi |
| 2026-12-15 | C7/C8 hardened after Sweethe's red team: request body max 64 KB (413); unknown fields rejected (422) on /register, /events, /heartbeat; extension_version max 32 chars; ai_tool must be a lower-case domain name (max 253); categories max 17; extensions max 200 (id max 64, name max 120); enroll_code max 64. The extension already sends exactly these fields, so no change for A or C. | Jhanavi |
| 2026-12-18 | v2: added C11–C15 (endpoint agent events, cloud AI agent record, new API endpoints, console login, desktop AI app catalog). Console login (C14) is live: every GET except /health needs a Bearer token. | Jhanavi |
| 2026-12-18 | v2: C16 gateway events (surface, channel, screenshot black-out, /device/policy), C17 admin-only settings, C18 AI agents at the gateway (/ai-agents). Desktop events (C11), cloud scan (C12), /endpoints, /overview, /graph implemented. | Jhanavi |
| 2026-12-18 | v2: C19 per-person identity at the gateway (kind gateway + GATEWAY_CODE, user_email hashed on arrival). | Jhanavi |
| 2026-12-18 | v2: live cloud scans (AWS boto3, Azure + GCP read-only REST); kind `azure_ai_services` added to C12; `POST /cloud/scan` also returns `notes` (services skipped for lack of read permission). | Jhanavi |
