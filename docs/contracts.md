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

## Change log

| Date | Change | Agreed by |
| --- | --- | --- |
| 2026-12-07 | C7: signature now covers X-Sent-At + body, so queued (offline) events can be resent later with a fresh nonce. Only Jhanavi's code signs, so no change for A or C. | Jhanavi (owner of both ends) |
| 2026-12-07 | C8: optional enroll_code on /register. | Jhanavi |
| 2026-12-07 | C6 also accepts kind "register" and "device_info" (from the registration page only). | Jhanavi |
| 2026-12-07 | C5: optional fields source, notes, checked added for researched tools. | Jhanavi |
| 2026-12-10 | C5: retention_class added. C8: /catalog, risk + risk_reasons on /inventory, 429 rate limit, ext_inventory replaces the device's list, audit reason text. | Jhanavi |
| 2026-12-15 | C7/C8 hardened after Sweethe's red team: request body max 64 KB (413); unknown fields rejected (422) on /register, /events, /heartbeat; extension_version max 32 chars; ai_tool must be a lower-case domain name (max 253); categories max 17; extensions max 200 (id max 64, name max 120); enroll_code max 64. The extension already sends exactly these fields, so no change for A or C. | Jhanavi |
