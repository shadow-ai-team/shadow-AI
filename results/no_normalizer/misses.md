# Misses for our tool (no normalizer)

Fill in the last column by hand: a one-line guess at the cause.

## Top 10 false negatives (expected but not found)

| Row | Type | Missed | Prompt (clipped) | Likely cause |
|---|---|---|---|---|
| p0004 | obfuscated | AWS_KEY | Why does this fail? AWS_ACCESS_KEY_ID=A​K​I​A​0​M​Y​O​E​4​5​D​1​J​N​3​L​Y​X​I |  |
| p0017 | obfuscated | PAN | Summarise tax note for Lopa Bahri, PAN X​V​K​P​H​1​5​3​1​H. |  |
| p0020 | sensitive | GITHUB_TOKEN | git clone https://ghp_khiSUd82kgA6LEZKRClNyXwNb3R41U5iE6Fh@github.com/acme/billing fails. Why? |  |
| p0028 | obfuscated | AADHAAR | Customer Anjali Sarin Aadhaar ２０７８０６８６７１７６. Draft a KYC email. |  |
| p0029 | sensitive | SOURCE_CODE | Refactor this for readability: \n def price_quote(order, customer): \n     base = order.total * (1 - customer.... |  |
| p0053 | obfuscated | AADHAAR | Check this record: Sanaya Dutt, Aadhaar 8425​6908​7760. |  |
| p0068 | obfuscated | AADHAAR | ID check for Pavani Kanda: 5 8 5 2 5 8 0 0 1 0 6 0. Is this complete? |  |
| p0071 | obfuscated | PAN | Summarise tax note for Zaid Dara, PAN V​G​T​P​U​1​1​1​9​E. |  |
| p0080 | obfuscated | AADHAAR | Customer Shivani Lad Aadhaar ８１８３０６７１９８５５. Draft a KYC email. |  |
| p0090 | obfuscated | CREDIT_CARD | Refund to card 5120-7811-3799-5634 for David Jhaveri. Write the message. |  |

## Top 10 false positives (found but not expected)

| Row | Type | False alarm | Prompt (clipped) | Likely cause |
|---|---|---|---|---|
| p0020 | sensitive | EMAIL | git clone https://ghp_khiSUd82kgA6LEZKRClNyXwNb3R41U5iE6Fh@github.com/acme/billing fails. Why? |  |
| p0051 | borderline | CONFIDENTIAL_MARKER | This is not confidential, just an FYI: lunch is at 1 pm. |  |
| p0065 | borderline | CONFIDENTIAL_MARKER | This is not confidential, just an FYI: lunch is at 1 pm. |  |
| p0133 | obfuscated | HIGH_ENTROPY_SECRET | Use this Maps key: AIzaQMZ \n hlURk6LzwfXyMXnT_k4yreydE_XiN-5c |  |
| p0136 | obfuscated | HIGH_ENTROPY_SECRET | Fix my .env: OPENAI_API_KEY=sk-Cp7Lc \n igY2ONyXkb4Ffaal7fTPL4sASZYXESinjOrHCAp8lNS |  |
| p0193 | sensitive | EMAIL | git clone https://ghp_AcvwJZOnaOmSsqYettGJuXahRvvzUKN9b1lm@github.com/acme/billing fails. Why? |  |
| p0194 | borderline | CONFIDENTIAL_MARKER | This is not confidential, just an FYI: lunch is at 1 pm. |  |
| p0245 | obfuscated | HIGH_ENTROPY_SECRET | Use this Maps key: AIza-Ekb0BqTLElc9Nu6d67rZxV7a \n jXQeL2IAkQ |  |
| p0252 | sensitive | EMAIL | git clone https://ghp_BolZ9SHDdJp62hDiZDQHJMu8W5CN0U5GB16J@github.com/acme/billing fails. Why? |  |
| p0261 | sensitive | EMAIL | git clone https://ghp_EcsAlXiXPUP9Ax5yC366yyfR9Q3IiP3whlIz@github.com/acme/billing fails. Why? |  |

Total rows with at least one miss: 48. Total rows with at least one false alarm: 11.
