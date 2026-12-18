# Threat model (STRIDE) - Shadow AI Discovery & Leakage Prevention

Owner: Jhanavi (B). Covers the extension's service worker, the backend and the data
flows between them. Sweethe's detection and Manishka's dashboard are in scope where
they touch these flows. Last updated: 11 Dec 2026.

## What we protect
| Asset | Why it matters |
| --- | --- |
| Prompt text and matched values | The sensitive data itself; must never leave the browser |
| Incident metadata | Shows who leaked what kind of data; must be genuine and private |
| User identity (email) | Personal data; we keep only a keyed pseudonym |
| Device keys | Anyone holding one can send alerts as that laptop |
| SERVER_PEPPER | Protects pseudonyms; if leaked, user IDs could be matched to emails |
| Incident history | Evidence for investigations; must not be silently changed |

## Trust boundaries
1. Web page (untrusted AI site) <-> content script
2. Content script <-> service worker (same extension)
3. Laptop <-> backend (network)
4. Backend <-> database and admin

## STRIDE table
| # | STRIDE | Threat | Where | Control in place | Residual risk |
| --- | --- | --- | --- | --- | --- |
| 1 | Spoofing | Attacker sends alerts pretending to be a laptop | Laptop -> backend | Per-device HMAC-SHA256 signature; unknown device = 401 | Low |
| 2 | Spoofing | Stranger registers fake devices to pollute data | /register | Optional enrolment code (403); rate limit | Medium: one shared code can leak; per-user codes or SSO would fix |
| 3 | Spoofing | Employee extracts their own device key with dev tools and forges alerts | Laptop | Key is per device, so damage is limited to that device; rate limit | Medium: real deployment needs managed devices or hardware-backed keys |
| 4 | Tampering | Alert edited in transit (e.g. "blocked" changed to "allowed") | Network | Signature covers send time + exact body; any change = 401 | Low |
| 5 | Tampering | Insider edits or deletes old incidents in the database | Backend DB | Hash-chained audit log; /audit/verify shows the break | Medium: detects but does not prevent; chain head should be copied off-box regularly |
| 6 | Tampering | Malicious web page alters the prompt or hides it from the content script | AI site page | Detection runs on the text actually being sent; paste fallback | Medium: sites can change their page structure |
| 7 | Repudiation | User claims they never overrode a warning | Incident records | Signed per-device events + audit chain + reason code | Low |
| 8 | Repudiation | Admin denies changing records | Backend | Audit chain makes edits visible | Medium: no separate admin action log yet |
| 9 | Information disclosure | Prompt text or values reach the backend | Extension -> backend | Only metadata in C6/C7; backend accepts only known categories; free-text override note never sent | Low |
| 10 | Information disclosure | Database leak reveals who the users are | Backend DB | Emails never stored; user_id = HMAC(pepper, email) | Low while the pepper stays secret (.env, not git) |
| 11 | Information disclosure | Captured traffic reveals data | Network | Metadata only; production must use HTTPS (localhost is HTTP in the demo) | Medium in demo, Low with TLS |
| 12 | Information disclosure | Other AI browser extensions read the same page | Browser | Inventory of AI extensions reported to admin | Medium: we see them but cannot stop them |
| 13 | Denial of service | One laptop floods the backend | Backend | Rate limit 60 requests/min/device (429); queue cap 500 | Low for one device; a botnet of registered devices needs a global limit |
| 13b | Denial of service | One huge request (e.g. a 2 MB field) fills the database | Backend | Body cap 64 KB (413, MAX_BODY_BYTES); max length on every string and list; unknown fields rejected (422). Found by Sweethe's red team, fixed Dec 2026 | Low |
| 14 | Denial of service | Backend down, alerts lost | Laptop | Offline queue, retry after heartbeat | Low; events older than 7 days are dropped |
| 15 | Denial of service | User disables or removes the extension | Laptop | Heartbeat: silent > 3 min shows "possibly disabled" | Medium: production should force-install via Chrome enterprise policy |
| 16 | Elevation of privilege | Bad request crashes or abuses the backend | Backend | Pydantic validation (422); parameterised SQL via SQLModel; container runs as non-root | Low |
| 17 | Elevation of privilege | Anyone reads the dashboard and incident data | Dashboard / read APIs | v2: every GET needs a viewer or admin token (C14); ports bound to 127.0.0.1 | Low; SSO before real use |
| 18 | Elevation of privilege | Viewer (or anyone) loosens the rules, e.g. PAN -> allow | Settings API | Only the ADMIN token can PUT /settings (viewer 403, none 401); every change audited | Low; tokens are long-lived - SSO + short-lived tokens are future work |
| 19 | Information disclosure | Console token stolen | Dashboard | Tokens only in .env, constant-time compare, rotate by changing .env | Medium |
| 20 | Information disclosure | Gateway sees all AI traffic in clear text | Gateway | Inspects only AI hosts; never logs or stores text or images, only data types; runs inside the company | Medium: the gateway itself is a high-value target - harden and monitor it |
| 21 | Tampering | Gateway's TLS inspection certificate stolen | Gateway | Company CA kept on the gateway only; standard secure-web-gateway practice | Medium |
| 22 | Information disclosure | Screenshot text leaks because OCR misreads it | Gateway | Same detectors as text; 2x upscale and dark-mode inversion before OCR | Medium: OCR is not perfect (blurry, rotated, handwriting) - stated in the report |
| 23 | Spoofing | Agent or app bypasses the gateway (direct internet, pinned certificates) | Network | Egress firewall allows AI APIs only via the gateway; desktop agent on endpoints | Medium |
| 24 | Information disclosure | Local MCP config sends API keys in agent names/args | Desktop agent -> backend | Only base command names; args/env rejected (422); length + charset limits | Low |
| 25 | Elevation of privilege | Over-privileged cloud collector credentials | Cloud scan | Read-only List/Get policy (docs/cloud_readonly_policy.json); credentials never stored | Low |
| 26 | Repudiation | Someone runs or hides a cloud scan | Cloud scan | Admin only; scan summary written to the audit chain | Low |
| 27 | Repudiation | Demo numbers mistaken for real cloud data | Report | Fixture mode is labelled; AWS live mode is read-only; Azure/GCP live are future work | Low |
| 28 | Spoofing | A device pretends to be the gateway to blame another person | Backend | `kind: gateway` needs GATEWAY_CODE (constant-time compare); only gateways may send user_email (else 403) | Low |
| 29 | Information disclosure | Emails of gateway users stored or shown | Backend | Email hashed to the keyed id on arrival, never stored; graph shows `u-…` only | Low |
| 30 | Spoofing | Someone uses another person's proxy login | Gateway | bcrypt password file (git-ignored); in a company use SSO on the existing proxy | Medium |

## Known bypasses (accepted for the prototype, stated in the report)
- Incognito windows or other browsers (fix: enterprise policy to force-install and block others)
- Phones and personal laptops (fix: network/CASB discovery, out of scope)
- Screenshots or retyping data with tricks the detectors miss (red-team round measures this)

## Top 3 fixes before any real deployment
1. Login and role-based access on the dashboard and read endpoints (row 17)
2. HTTPS everywhere and managed device keys (rows 3, 11)
3. Force-install the extension by policy, and ship the audit chain head off the server (rows 5, 15)
