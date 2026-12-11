# Misses for our tool

Fill in the last column by hand: a one-line guess at the cause.

## Top 10 false negatives (expected but not found)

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

## Top 10 false positives (found but not expected)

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

Total rows with at least one miss: 18. Total rows with at least one false alarm: 14.
