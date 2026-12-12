# Miss list with causes (300-row development set)

Result at the time of writing: precision 91.4%, recall 89.2%, F1 90.3%, 3.0 false alarms per 100 clean prompts.
All 18 rows with a miss and all 14 rows with a false alarm fall into six patterns:

| # | Pattern | Misses (rows) | False alarms (rows) | Suggested fix | Effort |
|---|---|---|---|---|---|
| 1 | Python code is not recognised as SOURCE_CODE | 7 | 0 | Also count Python signs: lines ending in `:`, indented lines, `return` / `if` / `for` / `import`. Re-run the clean set afterwards (it has normal code questions) | Medium |
| 2 | Token inside a URL loses to EMAIL | 4 | 4 | In `dedupe`, let secret categories beat PII when two matches overlap | Easy |
| 3 | Keys split over two lines | 5 | 3 | Second pass for key prefixes (`AKIA`, `AIza`, `sk-`, `ghp_`): remove a line break and spaces inside a token run, then run the key rules again | Medium |
| 4 | "not confidential" triggers CONFIDENTIAL_MARKER | 0 | 4 | Skip a match preceded by `not` / `non`, or add a short list of safe phrases | Easy |
| 5 | Dashed codes (SKU, product code) become phone numbers | 0 | 3 | Accept a joined 10-digit number as PHONE_IN only with a +91/0 prefix or a phone word nearby (call, phone, mobile) | Medium |
| 6 | PAN with a space between letters and digits | 2 | 0 | Allow one optional space: `[A-Z]{5}\s?\d{4}\s?[A-Z]` | Easy |

Notes
- Row counts add up: 4 + 7 + 5 + 2 = 18 rows with a miss, and 4 + 4 + 3 + 3 = 14 rows with a false alarm.
- Patterns 2 and 3 are linked to the same rows as their false alarms: fixing the cause removes both.
- Fix 5 is a trade-off. All 12 true phone prompts in this set contain a phone word ("Call", "Phone"), so the rule loses nothing here, but that is partly because the test prompts always carry context words. A bare pasted number would be missed. Decide together whether that is acceptable.
- These are the 300 development rows. After fixing, check on a second set with a different seed, not on these rows again.

# Misses for our tool, with causes

Causes checked by running the real detector (`extension/src/detectors`) on each row, not just guessed.

## Top 20 false negatives (expected but not found)

| Row | Type | Missed | Prompt (clipped) | Likely cause |
|---|---|---|---|---|
| p0020 | sensitive | GITHUB_TOKEN | git clone https://ghp_khiSUd82kgA6LEZKRClNyXwNb3R41U5iE6Fh@github.com/acme/billing fails. Why? | Token IS found, but the EMAIL rule matches the longer `ghp_...@github.com` and wins the overlap, so the token is dropped. |
| p0029 | sensitive | SOURCE_CODE | Refactor this for readability: \n def price_quote(order, customer): \n     base = order.total * (1 - customer.... | Only 1 line (the `def`) counts as code. The rule needs 3 and only knows C-style signs (; { } def function import), not Python statements. |
| p0098 | sensitive | SOURCE_CODE | Refactor this for readability: \n def score_lead(order, customer): \n     base = order.total * (1 - customer.t... | Only 1 line (the `def`) counts as code. The rule needs 3 and only knows C-style signs (; { } def function import), not Python statements. |
| p0133 | obfuscated | GOOGLE_API_KEY | Use this Maps key: AIzaQMZ \n hlURk6LzwfXyMXnT_k4yreydE_XiN-5c | Key split over two lines. The normalizer only joins digits, so the whole key never appears and the key rule cannot match. |
| p0136 | obfuscated | OPENAI_KEY | Fix my .env: OPENAI_API_KEY=sk-Cp7Lc \n igY2ONyXkb4Ffaal7fTPL4sASZYXESinjOrHCAp8lNS | Key split over two lines. The normalizer only joins digits, so the whole key never appears and the key rule cannot match. |
| p0154 | obfuscated | AWS_KEY | Fix my config. The key is AKIA2E \n 5MZL5GJ81NG2QG | Key split over two lines, and each half is under 20 characters, so nothing fires at all. |
| p0193 | sensitive | GITHUB_TOKEN | git clone https://ghp_AcvwJZOnaOmSsqYettGJuXahRvvzUKN9b1lm@github.com/acme/billing fails. Why? | Token IS found, but the EMAIL rule matches the longer `ghp_...@github.com` and wins the overlap, so the token is dropped. |
| p0209 | sensitive | SOURCE_CODE | Review this internal pricing module and suggest tests: \n def price_quote(order, customer): \n     base = orde... | Only 1 line (the `def`) counts as code. The rule needs 3 and only knows C-style signs (; { } def function import), not Python statements. |
| p0216 | sensitive | SOURCE_CODE | Refactor this for readability: \n def route_payment(order, customer): \n     base = order.total * (1 - custome... | Only 1 line (the `def`) counts as code. The rule needs 3 and only knows C-style signs (; { } def function import), not Python statements. |
| p0222 | sensitive | SOURCE_CODE | Customer record for Hamsini Bail: API key sk-MEq9PYXLKoUdLEkHOUNX1yj0RpcK8ShmbCuAjASnAGXN6E32 and this code: \... | Only 1 line (the `def`) counts as code. The rule needs 3 and only knows C-style signs (; { } def function import), not Python statements. (The OpenAI key in this row is found.) |
| p0223 | obfuscated | AWS_KEY | Fix my config. The key is AKIACDR \n IH330KVOSKK9O | Key split over two lines, and each half is under 20 characters, so nothing fires at all. |
| p0234 | sensitive | SOURCE_CODE | Review this internal pricing module and suggest tests: \n def calc_discount(order, customer): \n     base = or... | Only 1 line (the `def`) counts as code. The rule needs 3 and only knows C-style signs (; { } def function import), not Python statements. |
| p0245 | obfuscated | GOOGLE_API_KEY | Use this Maps key: AIza-Ekb0BqTLElc9Nu6d67rZxV7a \n jXQeL2IAkQ | Key split over two lines. The normalizer only joins digits, so the whole key never appears and the key rule cannot match. |
| p0252 | sensitive | GITHUB_TOKEN | git clone https://ghp_BolZ9SHDdJp62hDiZDQHJMu8W5CN0U5GB16J@github.com/acme/billing fails. Why? | Token IS found, but the EMAIL rule matches the longer `ghp_...@github.com` and wins the overlap, so the token is dropped. |
| p0258 | obfuscated | PAN | PAN HCZPG 6565D belongs to Wahab Magar. Draft a letter. | Space between letters and digits (`HCZPG 6565D`). The normalizer only removes spaces between two digits. |
| p0261 | sensitive | GITHUB_TOKEN | git clone https://ghp_EcsAlXiXPUP9Ax5yC366yyfR9Q3IiP3whlIz@github.com/acme/billing fails. Why? | Token IS found, but the EMAIL rule matches the longer `ghp_...@github.com` and wins the overlap, so the token is dropped. |
| p0283 | sensitive | SOURCE_CODE | Review this internal pricing module and suggest tests: \n def price_quote(order, customer): \n     base = orde... | Only 1 line (the `def`) counts as code. The rule needs 3 and only knows C-style signs (; { } def function import), not Python statements. |
| p0291 | obfuscated | PAN | PAN DPWPR 8479L belongs to Meera Bala. Draft a letter. | Space between letters and digits (`HCZPG 6565D`). The normalizer only removes spaces between two digits. |

## Top 20 false positives (found but not expected)

| Row | Type | False alarm | Prompt (clipped) | Likely cause |
|---|---|---|---|---|
| p0006 | clean | PHONE_IN | SKU 7672-4238-84 is out of stock. Write a message to the buyer. | The normalizer removes dashes between digits, giving 10 digits that start with 6-9, which looks like a phone number. |
| p0020 | sensitive | EMAIL | git clone https://ghp_khiSUd82kgA6LEZKRClNyXwNb3R41U5iE6Fh@github.com/acme/billing fails. Why? | The EMAIL rule matches `ghp_...@github.com` (the part before the @ looks like a username). Same row as the missed token. |
| p0051 | borderline | CONFIDENTIAL_MARKER | This is not confidential, just an FYI: lunch is at 1 pm. | Word list has no negation handling: "not confidential" still matches. |
| p0065 | borderline | CONFIDENTIAL_MARKER | This is not confidential, just an FYI: lunch is at 1 pm. | Word list has no negation handling: "not confidential" still matches. |
| p0133 | obfuscated | HIGH_ENTROPY_SECRET | Use this Maps key: AIzaQMZ \n hlURk6LzwfXyMXnT_k4yreydE_XiN-5c | The second half of a split key looks random (20+ characters), so the entropy check flags it. The leak is partly caught, but as warn instead of block. |
| p0136 | obfuscated | HIGH_ENTROPY_SECRET | Fix my .env: OPENAI_API_KEY=sk-Cp7Lc \n igY2ONyXkb4Ffaal7fTPL4sASZYXESinjOrHCAp8lNS | The second half of a split key looks random (20+ characters), so the entropy check flags it. The leak is partly caught, but as warn instead of block. |
| p0193 | sensitive | EMAIL | git clone https://ghp_AcvwJZOnaOmSsqYettGJuXahRvvzUKN9b1lm@github.com/acme/billing fails. Why? | The EMAIL rule matches `ghp_...@github.com` (the part before the @ looks like a username). Same row as the missed token. |
| p0194 | borderline | CONFIDENTIAL_MARKER | This is not confidential, just an FYI: lunch is at 1 pm. | Word list has no negation handling: "not confidential" still matches. |
| p0217 | clean | PHONE_IN | Product code 8495-931-034 is on the carton. Where do I find its datasheet? | The normalizer removes dashes between digits, giving 10 digits that start with 6-9, which looks like a phone number. |
| p0245 | obfuscated | HIGH_ENTROPY_SECRET | Use this Maps key: AIza-Ekb0BqTLElc9Nu6d67rZxV7a \n jXQeL2IAkQ | The second half of a split key looks random (20+ characters), so the entropy check flags it. The leak is partly caught, but as warn instead of block. |
| p0252 | sensitive | EMAIL | git clone https://ghp_BolZ9SHDdJp62hDiZDQHJMu8W5CN0U5GB16J@github.com/acme/billing fails. Why? | The EMAIL rule matches `ghp_...@github.com` (the part before the @ looks like a username). Same row as the missed token. |
| p0261 | sensitive | EMAIL | git clone https://ghp_EcsAlXiXPUP9Ax5yC366yyfR9Q3IiP3whlIz@github.com/acme/billing fails. Why? | The EMAIL rule matches `ghp_...@github.com` (the part before the @ looks like a username). Same row as the missed token. |
| p0267 | borderline | CONFIDENTIAL_MARKER | Keep it confidential? Ha, it is only the Friday quiz answers. | Word match only: "confidential" used as a joke still matches. |
| p0272 | clean | PHONE_IN | Product code 6697-848-018 is on the carton. Where do I find its datasheet? | The normalizer removes dashes between digits, giving 10 digits that start with 6-9, which looks like a phone number. |

Total rows with at least one miss: 18. Total rows with at least one false alarm: 14.