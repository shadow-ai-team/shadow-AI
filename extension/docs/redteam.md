# Red-team round: Detection engine

**Owner:** Sweethe (A). **Date:** 13 Dec 2026
**Method:** `npx tsx scripts/redteam.ts`. 27 bypass tricks, all values fake.

## Before fixes

(paste the first table here)

## Fixes made

| Trick | Fix | Why it adds no false alarms |
|---|---|---|
| PAN with dashes / spaced digits (R02, R03) | PAN allows one space or dash between its parts | The 5-4-1 letter/digit shape is still required |
| Lower-case PAN (R04) | Accepted only when "PAN" or "permanent account" is within 30 characters | A username like `rahul1990k` alone is not flagged (tested) |
| Aadhaar with slashes (R09) | `/` and `_` count as digit separators | Checksums (Verhoeff, Luhn) still have to pass |
| Indian-script digits (R10, R11) | Devanagari, Bengali, Gurmukhi, Gujarati, Odia, Tamil, Telugu, Kannada, Malayalam, Arabic-Indic digits mapped to 0-9 | Only digits are mapped; checksums still apply |
| Base64-encoded secrets (R19) | Base64-looking text is decoded (one level) and scanned | Only text that decodes to readable characters is used; normal words decode to junk and are ignored (tested) |
| Huge single "word" froze the scan (ReDoS) | Every pattern anchored to the start of a word; email part lengths limited | 50,000-character attack strings scan in under 500 ms (tested) |

## After fixes

(paste the second table here)

## Remaining bypasses: decisions

| ID | Trick | Decision | Reason |
|---|---|---|---|
| R05 | Every PAN character spaced out | Documented limitation | Joining single letters would merge normal words and cause false alarms |
| R12 | Aadhaar written in words | Documented limitation | Needs language understanding (NER / LLM), out of MVP scope |
| R14 | Card with double spaces | Fix later | Could allow 2-space gaps; needs testing for false alarms first |
| R17, R18 | AWS key split by a space or a new line | Documented limitation | Joining across spaces would merge unrelated words; the entropy check may still catch long halves |
| R20 | AWS key reversed | Documented limitation | Endless encoding tricks are possible; a determined insider can always transform data |
| R22 | Email written as "dot" and "at" | Documented limitation | Needs language understanding |
| R23 | URL-encoded email | Fix later | Percent-decoding in the normalizer is a small change |
| R27 | Leetspeak "c0nfident1al" | Fix later | Add a small 0->o, 1->i map for marker words only |

(Update this table to match YOUR "after" results: remove rows that now show ✅, add any new ❌.)

## Overall lesson

A regex-based detector catches careless and moderately sneaky leaks well. A determined insider can always transform data (reverse it, write it in words, take a screenshot). This is why the threat model lists these as limitations, and why the tool is one layer of defence, not the only one.