# Compliance mapping

Maps each feature of Shadow AI to three references:

- **OWASP LLM02:2025** Sensitive Information Disclosure (the "LLM02" column)
- **NIST AI 600-1** (Generative AI Profile) risks **Data Privacy** and **Information Security** (the "NIST" column)
- **India's DPDP Act, 2023** (the "DPDP" column)

> **Not legal advice.** This is a student-project mapping written by the team. It shows which
> control supports which idea in each framework. It does not prove compliance. Anything marked
> *for HR/legal review* must be checked by a qualified person before real use.

Last updated: 2026-12-14 (Manishka, Day 6). Numbers come from `results/metrics.csv` (synthetic dev set, 300 prompts, Faker seed 42).

## How to read the columns

| Column | Meaning |
| --- | --- |
| Feature | One thing the system does |
| LLM02 | How it reduces the risk that sensitive data is disclosed through an LLM. OWASP's mitigation groups: Sanitization, Access Controls, User Education and Transparency, Secure System Configuration |
| NIST | **DP** = Data Privacy (leakage or unauthorised use of personal data). **IS** = Information Security (attacks on, or misuse of, the system and its data) |
| DPDP | The section of the Act the feature supports (see "DPDP notes" below) |
| Evidence | Where in the repo to check it |

## Mapping table

| # | Feature | LLM02 | NIST | DPDP | Evidence |
| --- | --- | --- | --- | --- | --- |
| 1 | **ID and finance detectors**: Aadhaar (Verhoeff), PAN, credit card (Luhn), IFSC, bank account, passport | Sanitization: finds personal data in a prompt before it is sent | DP | s.8(5) reasonable safeguards | `extension/src/detectors/pii.ts`, `extension/src/detectors/checksums.ts` |
| 2 | **Contact detectors**: email, Indian phone number | Sanitization | DP | s.8(5) | `extension/src/detectors/pii.ts` |
| 3 | **Secret detectors**: AWS, Google, OpenAI, GitHub keys, JWT, private key, high-entropy string | Sanitization: stops credentials reaching a third-party model | IS | s.8(5) | `extension/src/detectors/secrets.ts` |
| 4 | **Business detectors**: source code, "confidential" markers | Sanitization: company IP and confidential text | IS | s.7(i) protects the employer from loss (indirect) | `extension/src/detectors/other.ts` |
| 5 | **Input normalizer**: strips zero-width characters, NFKC, look-alike letters, joins split digits | Sanitization: harder to hide data from the detectors | IS | s.8(5) | `extension/src/detectors/normalize.ts` |
| 6 | **Sensitivity score** (0 to 1 per prompt) | Sanitization: ranks how risky a prompt is | DP, IS | s.8(4) technical measures | `extension/src/detectors/score.ts` |
| 7 | **Policy engine**: category to action (allow / warn / redact / block); the strictest action wins | Access Controls: central rule for what may leave the browser | IS | s.8(4) | `extension/config/policy.json`, `extension/src/policy/index.ts` |
| 8 | **Block**: keys and private keys are not sent as written | Sanitization, Access Controls | IS | s.8(5) | `extension/config/policy.json`, `extension/src/content/modal.ts` |
| 9 | **Redaction**: values replaced by `[CATEGORY_n]`; the placeholder map stays in memory only | Sanitization: data is removed before it reaches the model | DP | s.8(5); s.8(7) (less personal data is held outside the company) | `extension/src/content/redact.ts` |
| 10 | **Warning dialog** explaining why a prompt was flagged | User Education and Transparency | DP | s.5 notice (partly; see gaps) | `extension/src/content/modal.ts` |
| 11 | **Prompt text stays in the browser**; only metadata is sent (tool, categories, action, time, score) | Sanitization, Secure System Configuration: no prompt store to leak | DP | s.8(5); data minimisation | `docs/contracts.md` (C6, C7), `extension/src/content/index.ts` |
| 12 | **Free-text override reason is never sent** | Secure System Configuration | DP | s.8(5) | `docs/contracts.md` (C6), `extension/src/content/index.ts` |
| 13 | **Discovery of AI tools**: visits to known and unknown AI sites, one event per domain per hour | Access Controls: shows where data could go | IS | s.8(4) | `extension/src/background/index.ts`, `extension/src/background/catalog.ts` |
| 14 | **AI catalog and vendor risk score** (1 to 5: training, retention, approval) | Access Controls: approved versus unapproved tools | DP, IS | s.8(1) fiduciary stays responsible for processors | `data/ai_catalog.json`, `backend/app/catalog.py`, `docs/risk_score.md` |
| 15 | **AI browser-extension inventory** (reported once a day) | Access Controls | IS | s.8(4) | `extension/src/background/index.ts` |
| 16 | **Keyed user IDs**: `user_id = HMAC(pepper, email)`; the email is never stored | Secure System Configuration | DP | s.8(5); data minimisation | `backend/app/security.py` |
| 17 | **Signed events**: HMAC-SHA256 over `sent_at + body`; 300 s clock window; nonce replay check (409) | Access Controls: only enrolled devices can write | IS | s.8(5) | `backend/app/security.py`, `docs/contracts.md` (C7), `backend/tests/test_security.py` |
| 18 | **Device enrolment code** (optional) | Access Controls | IS | s.8(5) | `backend/app/security.py`, `docs/contracts.md` (C8) |
| 19 | **Rate limit**: 60 requests per device per minute (429) | Secure System Configuration | IS | s.8(5) | `backend/app/ratelimit.py` |
| 20 | **Tamper-evident audit log**: hash chain with `/audit/verify` | Secure System Configuration | IS | s.8(5); s.8(6) (evidence if a breach is investigated) | `backend/app/audit.py`, `backend/redteam.py` |
| 21 | **Heartbeat**: a device silent for more than 3 minutes shows as "possibly disabled" | Access Controls | IS | s.8(4) | `extension/src/background/index.ts`, `backend/app/main.py` |
| 22 | **Dashboard**: inventory, incidents, trends, devices (metadata only) | User Education and Transparency: the security team sees where risk is | DP, IS | s.8(4) | `dashboard/app.py` |
| 23 | **Measured accuracy**: precision, recall, false positives, baselines, red team | Sanitization: shows how well it works and where it fails | IS | s.8(4) (shows "appropriate" measures are tested) | `eval/evaluate.py`, `results/` |

## What the evidence shows today

Dev set (`results/metrics.csv`, synthetic data made by our own generator, so treat as a best case):

| Group | Precision | Recall |
| --- | --- | --- |
| Personal data (8 categories: IDs, finance, email, phone) | 92.9% | 97.9% |
| Secrets (keys, JWT, private key, high entropy) | 94.3% | 84.7% |
| SOURCE_CODE | n/a (0 found) | 0.0% (7 missed) |

## Honest limits (read before showing this to anyone)

1. **Red team on `main` caught 2 of 40 tricks (recall 5.0%).** Encoded, split, other-script and spelled-out data mostly gets through. See `docs/redteam_dataset.md`. Row 5 (normalizer) helps with some tricks, not these.
2. **SOURCE_CODE is not detected for Python code** (0 of 7). Row 4 is only partly true.
3. **The dev numbers use synthetic prompts from our own generator.** Real prompts will behave differently. A held-out set is still to do.
4. **Known bypasses** (`docs/threat_model.md`): incognito or other browsers, phones and personal laptops, and retyping data with tricks the detectors miss. A signed event proves a device sent it, not that a user was honest.
5. **Dashboard has no login or roles yet.** `docs/threat_model.md` lists login/RBAC, HTTPS and managed device keys as top fixes.
6. **No automatic deletion.** The backend keeps event metadata and has no purge job, so s.8(7) (erase when the purpose is served) is not met by a mechanism. Metadata only, but `user_id` still links events to one person.
7. **Employee notice is one line** (on `extension/src/register/register.html`: prompts never leave the browser, only metadata is sent). That is not a full DPDP s.5 notice.

## DPDP notes

Section numbers and wording were checked against the Act as published on India Code
(`a2023-22.pdf`, "as on 19 November 2025"). The Act quotes below are short paraphrases of that text.

- **s.5 (Notice):** a request for consent must be accompanied or preceded by a notice saying what personal data is processed, why, how to exercise rights and how to complain to the Board.
- **s.7(i):** processing "for the purposes of employment or those related to safeguarding the employer from loss or liability" is a legitimate use, so consent is not needed for it. Whether *this* monitoring fits s.7(i) is a **legal question for HR/legal review**. Commentators warn that s.7(i) should be read narrowly.
- **s.8(1):** the fiduciary stays responsible, including for data a processor handles for it. Relevant to sending any data to AI vendors.
- **s.8(4), s.8(5):** appropriate technical and organisational measures; reasonable security safeguards to prevent a personal data breach.
- **s.8(6):** notify the Board and affected people after a breach.
- **s.8(7):** erase personal data when consent is withdrawn or the purpose is no longer served, unless the law requires keeping it.
- **Timing:** the DPDP Rules, 2025 were notified on 13/14 November 2025. Rules 1, 2 and 17 to 21 apply from publication. Rules 3 and 5 to 16 (notice, security safeguards, breach intimation, erasure) apply 18 months later, about **13 May 2027**. So as of this document's date the detailed obligations are not yet in force. Check the current position before relying on this.
- **Scope:** the Act covers *personal data of people*. Rows about secrets and source code (3, 4, 8) are mapped to it only indirectly. They are an OWASP/NIST security concern more than a DPDP one.

## Draft employee notice (for HR/legal review, not approved)

> *Draft wording for review.* This browser extension checks what you type into AI tools such as
> ChatGPT, Gemini and Claude on work devices. The check runs on your computer, and the text of
> your prompt is **not** sent to the company. If it finds a card number, a key or similar sensitive
> data, it may warn you, remove the value, or stop the send. The company records only: which AI tool,
> the kind of data found (for example "PAN"), what action was taken, the time, and a code that stands
> for you (not your email). This is done to protect company and customer data. Ask [contact] to
> see, correct or question this record.

## Sources

- OWASP GenAI Security Project: LLM02:2025 Sensitive Information Disclosure (https://genai.owasp.org/llmrisk/llm02:2025-sensitive-information-disclosure/)
- NIST AI 600-1, Generative AI Profile, July 2024: sections on Data Privacy and Information Security (https://doi.org/10.6028/NIST.AI.600-1)
- Digital Personal Data Protection Act, 2023, India Code (https://www.indiacode.nic.in/bitstream/123456789/22037/2/a2023-22.pdf)
- PIB backgrounder, DPDP Rules 2025 notified (https://pib.gov.in/PressReleasePage.aspx?PRID=2190655); commencement summary at SCC Online (https://www.scconline.com/blog/post/2025/12/26/digital-personal-data-protection-rules-2025-key-highlights/)