# Backend red-team results

Run: 2026-12-10T18:59:47Z against http://localhost:8000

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
| Flood: 70 events in a burst (last one) | 429 | 429 | PASS |
| Audit chain still intact after attacks | True | True | PASS |

**11/11 attacks handled as expected.**
