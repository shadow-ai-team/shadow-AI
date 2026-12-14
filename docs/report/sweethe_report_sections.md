# Extension and Detection Engine

*Author: Sweethe (Role A, Extension & Detection)*


## 1. Overview

The browser extension is the part of the system the employee sees. It runs entirely inside the employee's browser and follows one rule: **the prompt text never leaves the browser.** When a user tries to send a prompt to ChatGPT, Gemini or Claude, the extension:

1. **captures** the prompt before the site sends it,
2. **normalizes** the text to undo hiding tricks,
3. **detects** personal data, secrets, source code and confidential markers,
4. **scores** the result and **decides** an action (allow, warn, redact or block) from the admin policy,
5. **shows a warning** and lets the user redact, edit, cancel or override with a reason,
6. **reports metadata only** (tool, categories, score, action, reason code) to the service worker.

## 2. Prompt capture

The content script listens in the **capture phase** on `window` for every way a prompt can be sent: the Enter key, each step of a send-button press (`pointerdown`, `mousedown`, `pointerup`, `mouseup`, `click`) and form `submit`. It stops the event, checks the prompt, and only then lets the send through itself.

The script runs at `document_start`, so its listeners are set up before the site's own code. This was needed after ChatGPT began handling the send before a normal content script could react.

**Per-site selectors live in one config file** (`config/sites.json`), not in code:

| Site | Prompt box | Send button | AI answer area |
|---|---|---|---|
| ChatGPT | `div[contenteditable][data-composer-markdown]` | `button[data-testid='send-button']` / `aria-label*='Send'` | `[data-markdown-text-style='assistant-message']` |
| Gemini | `div.ql-editor[contenteditable]` | `button[aria-label='Send message']` | `message-content` |
| Claude | `div#box[contenteditable]` | `button[data-testid='chat-input-send']` | `[data-testid='assistant-message']` |

During the project ChatGPT changed its HTML twice (the `#prompt-textarea` id disappeared and the send button's handling changed). Each fix was a one-line config change, which confirms the config-file design.

**Fail-safe, not fail-open.** If a site changes and the prompt box can no longer be found, the extension still scans any text box where Enter is pressed. Clean text goes through; sensitive text is **blocked** with a visible notice. Redaction is not available in this mode, but nothing slips through silently. This was tested by deliberately breaking the ChatGPT selector.

## 3. Detection method

### 3.1 Normalizer

Before detection, the text is cleaned. The normalizer:

- applies Unicode **NFKC** (e.g. full-width `１２３` becomes `123`),
- removes **zero-width characters** (U+200B–U+200D, U+2060, U+FEFF, soft hyphen),
- maps **Cyrillic and Greek look-alike letters** to Latin (e.g. Cyrillic `А` to `A`),
- maps **Indian-script and Arabic digits** to 0–9 (Devanagari, Bengali, Gurmukhi, Gujarati, Odia, Tamil, Telugu, Kannada, Malayalam, Arabic-Indic),
- decodes **URL-encoding** of printable characters (`%40` to `@`),
- **joins digits** separated by up to two spaces, dots, dashes, slashes or underscores (`2341 2341 2341` to `234123412341`).

It keeps a **position map** from every cleaned character back to the original text, so every match points at the user's real text. This is what makes redaction exact.

Two cleaned versions are used: PII detectors see the digit-joined text; secret and code detectors see the text without digit joining, because joining would break keys like `AIza...12-34...`.

### 3.2 Detectors

| Category | Technique | Confidence |
|---|---|---|
| AADHAAR | 12 digits, first digit 2–9, **Verhoeff** checksum | high |
| PAN | 5 letters, 4 digits, 1 letter (optional space/dash between parts); lower case only with the word "PAN" nearby | high / medium |
| CREDIT_CARD | 13–19 digits, **Luhn** checksum | high |
| EMAIL | Standard address shape, length-limited | high |
| PHONE_IN | Optional +91/91/0, then 10 digits starting 6–9 | high with prefix, else medium |
| IFSC | 4 letters, `0`, 6 letters/digits | high |
| PASSPORT_IN | Letter + 7 digits | high near "passport", else low |
| BANK_ACCOUNT | 9–18 digits **only** within 30 characters of "account", "a/c" or "acc no" | medium |
| AWS_KEY, GOOGLE_API_KEY, OPENAI_KEY, GITHUB_TOKEN | Known key prefixes and lengths (`AKIA`, `AIza`, `sk-`, `ghp_`...) | high |
| JWT | Three base64url parts, first starts `eyJ` | high |
| PRIVATE_KEY | `-----BEGIN ... PRIVATE KEY-----` block | high |
| HIGH_ENTROPY_SECRET | 20+ key-like characters, Shannon entropy > 4.0 bits/char, 3+ character types | medium |
| SOURCE_CODE | 3+ lines with code signs (`;`, `{ }`, `function`, `import`, `=>`...) | medium |
| CONFIDENTIAL_MARKER | "confidential", "internal only", "do not distribute", "proprietary", "NDA", including leetspeak (`c0nfident1al`) | medium |

**Checksums cut false alarms.** A random 12-digit number passes Verhoeff only about 1 time in 10, and a random 16-digit number passes Luhn about 1 time in 10, so most look-alike numbers are ignored.

**Encoded secrets.** Text that looks like base64 is decoded (one level) and scanned. It is only used if it decodes to readable text, so ordinary long words are ignored.

**Overlaps.** When two matches overlap (e.g. 12 digits that are both an Aadhaar and a bank account), the higher-confidence match wins. SOURCE_CODE covers a whole block and is kept alongside the values inside it.

### 3.3 Scoring

Each category has a weight. The score combines them so that more kinds of sensitive data give a higher score, never above 1:

**score = 1 − ∏ (1 − weight)**

Weights: secrets 0.9; Aadhaar, PAN, card, bank account, passport 0.7; high-entropy, source code, confidential 0.5; phone, email, IFSC 0.3. Example: PAN + AWS key = 1 − (0.3 × 0.1) = **0.97**.

### 3.4 Performance and ReDoS

| Input | Scan time |
|---|---|
| 5,000 characters (mixed realistic text) | 5,000 chars: 18.2 ms (target < 100 ms) |
| 50,000 characters (mixed realistic text) | 50,000 chars: 120.8 ms |
| 50,000-character attack strings (one long word, many `@`, spaced digits...) | all < 500 ms |

The speed tests found a **ReDoS** (regular-expression denial of service) weakness: a 50,000-character single "word" took about 1.8 seconds because the email pattern tried to start a match at every position. All patterns are now anchored to the start of a word and length-limited, and attack-shaped inputs are part of the test suite.

## 4. Policy engine

The policy (contract C4) maps each category to allow, warn, redact or block. When several categories are found, the **most severe** wins (allow < warn < redact < block). On an **unapproved** AI tool, any sensitive data means block.

Admins change rules on the **options page** (one dropdown per category, plus the approved-tools list). Rules are saved in `chrome.storage.local` and read on **every send**, so changes apply immediately without rebuilding or reloading.

Design decision: a **block** still offers "Redact and send". Block means the data cannot be sent *as written*; the redacted version contains none of it. This matches the demo story (a prompt with an API key gets a one-click redacted version).

## 5. Warning modal and redaction

The warning box is built inside a **closed Shadow DOM**, so the AI site's styles cannot break it and its scripts cannot read it. It lists each finding by category with a **masked preview** (`AB••••••4F`) and one line on why it is risky.

**Redaction** replaces each value with a numbered placeholder (`[PAN_1]`, `[AWS_KEY_1]`). The same value always gets the same placeholder, and numbering continues through a conversation. Values are replaced from the end of the text backwards so positions stay correct.

**Safety re-check:** after redacting, the extension re-reads the prompt box and scans it again. If any value that should be redacted is still there (for example, the site ignored the change), the message is **not sent** and the user is told why.

Every outcome sends an incident message with **category names, score, action and reason code only**, never the text or values. Clean prompts send nothing.

## 6. Reversible redaction

The AI only ever receives placeholders, but its answer may refer to them ("Dear [PAN_1]..."). The extension keeps a **placeholder-to-value map in memory only** (never stored, never sent) and swaps the real values back **on screen** as the answer streams in.

Three safety rules:

1. **Only inside the AI's answer area.** The user's own message bubble keeps showing `[PAN_1]`, which is what was really sent.
2. **Never inside editable areas.** ChatGPT sometimes shows answers as an editable email or document card. Writing the real value into an editor could be treated as a user edit, saved and **uploaded**, leaking exactly what was redacted. These areas keep the placeholder.
3. **Memory is cleared when the conversation changes.** Address changes within 15 seconds of a send are treated as the same conversation (a new chat changes its address when the first message is sent).

**Evidence:** [Figure X: the answer on screen shows the real (fake) PAN, while the network request payload contains only `[PAN_1]`.]

## 7. Override with a reason

For **redact** findings, the user may override and send as written by choosing a reason: business need, false positive, or other. Only the **reason code** is reported. An optional typed note stays in the box and is never sent, because it could itself contain sensitive data. Override is not offered for **block**, and **warn** already has "Send anyway".

## 8. Red-team results

27 bypass tricks were run against the detectors (`scripts/redteam.ts`, all fake values):

| | Caught |
|---|---|
| Before fixes | [11] / 27 |
| After fixes | [21] / 27 |

Fixed: PAN with dashes, spaces or lower case (near "PAN"); Aadhaar with slashes or in Indian-script digits; base64-encoded keys; cards with double spaces; URL-encoded emails; leetspeak confidential markers. Each fix has a regression test, plus a test proving it adds no false alarms (e.g. a lower-case username, dates, file paths, percentages). Full tables and decisions: `docs/redteam.md`.

## 9. Limitations

- **Meaning, not shape.** Regex finds patterns, not meaning. Values written in words ("two three four one..."), spelled out ("demo dot user at..."), reversed, or split across lines are not caught. NER or a local language model could help (future work).
- **Determined insiders.** Someone can always transform data, take a screenshot, or use another device, browser profile or incognito window (extensions are off in incognito by default). The tool reduces accidental and casual leaks; it is one layer of defence.
- **Site changes.** AI sites change their HTML often. The config file and the fail-safe block limit the damage, but selectors need maintenance.
- **Editable answers** keep placeholders (by design, see Section 6).
- **Lower-case PAN** is only caught near the word "PAN", to avoid flagging usernames.
- **Only three sites** (ChatGPT, Gemini, Claude) are protected in the MVP.
