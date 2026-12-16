# Backend red-team results

Run: 2026-12-15T09:29:04Z against http://localhost:8000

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
| Audit chain still intact after attacks | True | True | PASS |

**17/17 attacks handled as expected.**
