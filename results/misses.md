# Misses for our tool

Fill in the last column by hand: a one-line guess at the cause.

## Top 20 false negatives (expected but not found)

| Row | Type | Missed | Prompt (clipped) | Likely cause |
|---|---|---|---|---|
| p0020 | sensitive | GITHUB_TOKEN | git clone https://ghp_khiSUd82kgA6LEZKRClNyXwNb3R41U5iE6Fh@github.com/acme/billing fails. Why? |  |
| p0029 | sensitive | SOURCE_CODE | Refactor this for readability: \n def price_quote(order, customer): \n     base = order.total * (1 - customer.... |  |
| p0098 | sensitive | SOURCE_CODE | Refactor this for readability: \n def score_lead(order, customer): \n     base = order.total * (1 - customer.t... |  |
| p0133 | obfuscated | GOOGLE_API_KEY | Use this Maps key: AIzaQMZ \n hlURk6LzwfXyMXnT_k4yreydE_XiN-5c |  |
| p0136 | obfuscated | OPENAI_KEY | Fix my .env: OPENAI_API_KEY=sk-Cp7Lc \n igY2ONyXkb4Ffaal7fTPL4sASZYXESinjOrHCAp8lNS |  |
| p0154 | obfuscated | AWS_KEY | Fix my config. The key is AKIA2E \n 5MZL5GJ81NG2QG |  |
| p0193 | sensitive | GITHUB_TOKEN | git clone https://ghp_AcvwJZOnaOmSsqYettGJuXahRvvzUKN9b1lm@github.com/acme/billing fails. Why? |  |
| p0209 | sensitive | SOURCE_CODE | Review this internal pricing module and suggest tests: \n def price_quote(order, customer): \n     base = orde... |  |
| p0216 | sensitive | SOURCE_CODE | Refactor this for readability: \n def route_payment(order, customer): \n     base = order.total * (1 - custome... |  |
| p0222 | sensitive | SOURCE_CODE | Customer record for Hamsini Bail: API key sk-MEq9PYXLKoUdLEkHOUNX1yj0RpcK8ShmbCuAjASnAGXN6E32 and this code: \... |  |
| p0223 | obfuscated | AWS_KEY | Fix my config. The key is AKIACDR \n IH330KVOSKK9O |  |
| p0234 | sensitive | SOURCE_CODE | Review this internal pricing module and suggest tests: \n def calc_discount(order, customer): \n     base = or... |  |
| p0245 | obfuscated | GOOGLE_API_KEY | Use this Maps key: AIza-Ekb0BqTLElc9Nu6d67rZxV7a \n jXQeL2IAkQ |  |
| p0252 | sensitive | GITHUB_TOKEN | git clone https://ghp_BolZ9SHDdJp62hDiZDQHJMu8W5CN0U5GB16J@github.com/acme/billing fails. Why? |  |
| p0258 | obfuscated | PAN | PAN HCZPG 6565D belongs to Wahab Magar. Draft a letter. |  |
| p0261 | sensitive | GITHUB_TOKEN | git clone https://ghp_EcsAlXiXPUP9Ax5yC366yyfR9Q3IiP3whlIz@github.com/acme/billing fails. Why? |  |
| p0283 | sensitive | SOURCE_CODE | Review this internal pricing module and suggest tests: \n def price_quote(order, customer): \n     base = orde... |  |
| p0291 | obfuscated | PAN | PAN DPWPR 8479L belongs to Meera Bala. Draft a letter. |  |

## Top 20 false positives (found but not expected)

| Row | Type | False alarm | Prompt (clipped) | Likely cause |
|---|---|---|---|---|
| p0006 | clean | PHONE_IN | SKU 7672-4238-84 is out of stock. Write a message to the buyer. |  |
| p0020 | sensitive | EMAIL | git clone https://ghp_khiSUd82kgA6LEZKRClNyXwNb3R41U5iE6Fh@github.com/acme/billing fails. Why? |  |
| p0051 | borderline | CONFIDENTIAL_MARKER | This is not confidential, just an FYI: lunch is at 1 pm. |  |
| p0065 | borderline | CONFIDENTIAL_MARKER | This is not confidential, just an FYI: lunch is at 1 pm. |  |
| p0133 | obfuscated | HIGH_ENTROPY_SECRET | Use this Maps key: AIzaQMZ \n hlURk6LzwfXyMXnT_k4yreydE_XiN-5c |  |
| p0136 | obfuscated | HIGH_ENTROPY_SECRET | Fix my .env: OPENAI_API_KEY=sk-Cp7Lc \n igY2ONyXkb4Ffaal7fTPL4sASZYXESinjOrHCAp8lNS |  |
| p0193 | sensitive | EMAIL | git clone https://ghp_AcvwJZOnaOmSsqYettGJuXahRvvzUKN9b1lm@github.com/acme/billing fails. Why? |  |
| p0194 | borderline | CONFIDENTIAL_MARKER | This is not confidential, just an FYI: lunch is at 1 pm. |  |
| p0217 | clean | PHONE_IN | Product code 8495-931-034 is on the carton. Where do I find its datasheet? |  |
| p0245 | obfuscated | HIGH_ENTROPY_SECRET | Use this Maps key: AIza-Ekb0BqTLElc9Nu6d67rZxV7a \n jXQeL2IAkQ |  |
| p0252 | sensitive | EMAIL | git clone https://ghp_BolZ9SHDdJp62hDiZDQHJMu8W5CN0U5GB16J@github.com/acme/billing fails. Why? |  |
| p0261 | sensitive | EMAIL | git clone https://ghp_EcsAlXiXPUP9Ax5yC366yyfR9Q3IiP3whlIz@github.com/acme/billing fails. Why? |  |
| p0267 | borderline | CONFIDENTIAL_MARKER | Keep it confidential? Ha, it is only the Friday quiz answers. |  |
| p0272 | clean | PHONE_IN | Product code 6697-848-018 is on the carton. Where do I find its datasheet? |  |

Total rows with at least one miss: 18. Total rows with at least one false alarm: 14.
