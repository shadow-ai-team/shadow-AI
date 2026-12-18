# Backend red-team (attacker: Sweethe)

**Run:** 2026-12-15T06:22:32Z against `http://localhost:8000`  
**Script:** `py tools/attack_backend.py` --flood  
**Signing rule tested:** `X-Signature = hex(HMAC_SHA256(device_key, X-Sent-At + "\n" + raw body))`  
**All data fake.** Two test devices were registered for the attacks.

**Result: 17 of 19 attacks handled correctly.**

| # | Attack | Expected | Got | Result | Note |
|---|---|---|---|---|---|
| 1 | Genuine signed event (baseline) | accepted (2xx) | 200 | ✅ blocked / correct |  |
| 2 | No signature | 401 | 401 | ✅ blocked / correct |  |
| 3 | No X-Sent-At header | 401 | 401 | ✅ blocked / correct |  |
| 4 | Made-up signature | 401 | 401 | ✅ blocked / correct |  |
| 5 | Signed with another device's key | 401 | 401 | ✅ blocked / correct |  |
| 6 | Body edited after signing | 401 | 401 | ✅ blocked / correct |  |
| 7 | X-Sent-At changed after signing | 401 | 401 | ✅ blocked / correct |  |
| 8 | Exact replay of an accepted request | 409 | 409 | ✅ blocked / correct | (first send: 200) |
| 9 | Same nonce reused in a new request | 409 | 409 | ✅ blocked / correct | (first send: 200) |
| 10 | X-Sent-At 10 minutes in the past | 401 | 401 | ✅ blocked / correct |  |
| 11 | X-Sent-At 10 minutes in the future | 401 | 401 | ✅ blocked / correct |  |
| 12 | Unknown device id | 401 | 401 | ✅ blocked / correct |  |
| 13 | Event carrying prompt text | rejected, or extra field dropped | 200 | ✅ blocked / correct | (accepted, but the text was not stored) |
| 14 | Unknown category name | rejected (4xx) | 422 | ✅ blocked / correct |  |
| 15 | SQL-injection style ai_tool value | stored safely or rejected; backend still OK | 200 | ✅ blocked / correct | (/health 200, /incidents 200) |
| 16 | Oversized event (2 MB) | rejected (413/422) | 200 | ⚠️ finding |  |
| 17 | Heartbeat with no signature | 401 | 401 | ✅ blocked / correct |  |
| 18 | Audit log still verifies | {"ok": true} | 200 | ✅ blocked / correct | {"ok":true,"entries":12} |
| 19 | 70 events in a few seconds (rate limit) | some 429 | 0 x 429 | ⚠️ finding |  |

Findings (⚠️) need a decision with Jhanavi: fix now, fix later, or documented limitation.
