# Backend red-team results

Run: 2026-12-18T12:02:39Z against http://localhost:8000

| Attack | Expected | Got | Result |
| --- | --- | --- | --- |
| Genuine signed event (control) | 200 | 200 | PASS |
| Tamper: change 'blocked' to 'allowed' after signing | 401 | 401 | PASS |
| Forge: sign with a guessed key | 401 | 401 | PASS |
| Spoof: unknown device id | 401 | 401 | PASS |
| No signature headers | 401 | 401 | PASS |
| Old message (sent 10 minutes ago) | 401 | 401 | PASS |
| Replay the same message | 409 | 409 | PASS |
| Inject unknown category | 422 | 422 | PASS |
| Invent an event from next year | 422 | 422 | PASS |
| Oversized: 2 MB extension_version | 413 | 413 | PASS |
| Long field under the size cap (200 chars) | 422 | 422 | PASS |
| Smuggle an unknown 'prompt' field | 422 | 422 | PASS |
| ai_tool that is not a domain | 422 | 422 | PASS |
| Too many extensions (201) | 422 | 422 | PASS |
| Flood: 70 events in a burst (last one) | 429 | 429 | PASS |
| Flood: how many of the 70 got 429 (at least 10) | True | True | PASS |
| Read /inventory with no token | 401 | 401 | PASS |
| Read /incidents with no token | 401 | 401 | PASS |
| Read /stats with no token | 401 | 401 | PASS |
| Read /devices with no token | 401 | 401 | PASS |
| Read /audit/verify with no token | 401 | 401 | PASS |
| Token with one character changed | 401 | 401 | PASS |
| Viewer tries to loosen settings (PAN -> allow) | 403 | 403 | PASS |
| No token tries to change settings | 401 | 401 | PASS |
| Viewer tries to run a cloud scan | 403 | 403 | PASS |
| Settings with a made-up data type | 422 | 422 | PASS |
| Desktop incident smuggling prompt text | 422 | 422 | PASS |
| Local agent inventory with env vars (API keys) | 422 | 422 | PASS |
| Local agent command with arguments | 422 | 422 | PASS |
| 51 desktop apps | 422 | 422 | PASS |
| Desktop app not in the catalog | 422 | 422 | PASS |
| Agent name with injection characters | 422 | 422 | PASS |
| Audit chain still intact after attacks | True | True | PASS |

**33/33 attacks handled as expected.**
