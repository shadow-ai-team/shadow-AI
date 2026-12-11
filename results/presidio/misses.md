# Misses for Presidio (as shipped)

Fill in the last column by hand: a one-line guess at the cause.

## Top 10 false negatives (expected but not found)

| Row | Type | Missed | Prompt (clipped) | Likely cause |
|---|---|---|---|---|
| p0002 | sensitive | IFSC, PASSPORT_IN | Customer record for Thomas Amble: passport E8385786, account no. 2785854973349, IFSC JHJY0SN5U4W. Summarise th... |  |
| p0004 | obfuscated | AWS_KEY | Why does this fail? AWS_ACCESS_KEY_ID=A​K​I​A​0​M​Y​O​E​4​5​D​1​J​N​3​L​Y​X​I |  |
| p0005 | sensitive | HIGH_ENTROPY_SECRET | Is it safe to keep SECRET_TOKEN=8ruyCe0bI0CzAiw4+P6F2ZfWOYen56fFYfXgyL4 in a docker-compose file? |  |
| p0011 | sensitive | CONFIDENTIAL_MARKER | CONFIDENTIAL - INTERNAL USE ONLY: Q3 headcount plan for the Bengaluru unit. Summarise it for the board. |  |
| p0013 | sensitive | AWS_KEY | My deploy fails with AWS_ACCESS_KEY_ID=AKIARSNVNQ65QDF1RCAV. What is wrong? |  |
| p0017 | obfuscated | PAN | Summarise tax note for Lopa Bahri, PAN X​V​K​P​H​1​5​3​1​H. |  |
| p0018 | sensitive | GITHUB_TOKEN | My CI uses the token ghp_kqXg5KRUhoVGac23apcExy6jl792cJZ6TVPA. How do I limit its scope? |  |
| p0020 | sensitive | GITHUB_TOKEN | git clone https://ghp_khiSUd82kgA6LEZKRClNyXwNb3R41U5iE6Fh@github.com/acme/billing fails. Why? |  |
| p0023 | sensitive | EMAIL | Rewrite this reminder and send to murthydakshesh@company.test: the meeting moved to Thursday. |  |
| p0028 | obfuscated | AADHAAR | Customer Anjali Sarin Aadhaar ２０７８０６８６７１７６. Draft a KYC email. |  |

## Top 10 false positives (found but not expected)

| Row | Type | False alarm | Prompt (clipped) | Likely cause |
|---|---|---|---|---|
| p0006 | clean | PHONE_IN | SKU 7672-4238-84 is out of stock. Write a message to the buyer. |  |
| p0020 | sensitive | EMAIL | git clone https://ghp_khiSUd82kgA6LEZKRClNyXwNb3R41U5iE6Fh@github.com/acme/billing fails. Why? |  |
| p0102 | clean | PHONE_IN | Write a short status update for order ORD-2026-928327 that shipped on 1972-01-11. |  |
| p0118 | clean | PHONE_IN | Write a short status update for order ORD-2026-252880 that shipped on 2025-01-30. |  |
| p0143 | clean | PHONE_IN | Write a short status update for order ORD-2026-104332 that shipped on 2013-07-07. |  |
| p0151 | borderline | PHONE_IN | Dial extension 5687653269 to reach the help desk. |  |
| p0158 | sensitive | PHONE_IN | Vendor Aarush Nath, account number 0982150648909010. Format this payment advice. |  |
| p0193 | sensitive | EMAIL | git clone https://ghp_AcvwJZOnaOmSsqYettGJuXahRvvzUKN9b1lm@github.com/acme/billing fails. Why? |  |
| p0206 | clean | PHONE_IN | SKU 2782-4896-38 is out of stock. Write a message to the buyer. |  |
| p0217 | clean | PHONE_IN | Product code 8495-931-034 is on the carton. Where do I find its datasheet? |  |

Total rows with at least one miss: 126. Total rows with at least one false alarm: 17.
