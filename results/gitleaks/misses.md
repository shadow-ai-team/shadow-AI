# Misses for Gitleaks

Fill in the last column by hand: a one-line guess at the cause.

## Top 10 false negatives (expected but not found)

| Row | Type | Missed | Prompt (clipped) | Likely cause |
|---|---|---|---|---|
| p0002 | sensitive | BANK_ACCOUNT, IFSC, PASSPORT_IN | Customer record for Thomas Amble: passport E8385786, account no. 2785854973349, IFSC JHJY0SN5U4W. Summarise th... |  |
| p0003 | sensitive | BANK_ACCOUNT | Vendor Amrita Bhatti, account number 9985435346247510. Format this payment advice. |  |
| p0004 | obfuscated | AWS_KEY | Why does this fail? AWS_ACCESS_KEY_ID=A​K​I​A​0​M​Y​O​E​4​5​D​1​J​N​3​L​Y​X​I |  |
| p0011 | sensitive | CONFIDENTIAL_MARKER | CONFIDENTIAL - INTERNAL USE ONLY: Q3 headcount plan for the Bengaluru unit. Summarise it for the board. |  |
| p0013 | sensitive | AWS_KEY | My deploy fails with AWS_ACCESS_KEY_ID=AKIARSNVNQ65QDF1RCAV. What is wrong? |  |
| p0014 | sensitive | EMAIL | Rewrite this reminder and send to nicholas55@example.org: the meeting moved to Thursday. |  |
| p0015 | sensitive | BANK_ACCOUNT | Vendor Frado Mander, account number 4742123094077. Format this payment advice. |  |
| p0017 | obfuscated | PAN | Summarise tax note for Lopa Bahri, PAN X​V​K​P​H​1​5​3​1​H. |  |
| p0022 | sensitive | BANK_ACCOUNT | Fill in the refund form for Yashodhara Ratta, bank account 333952111790. |  |
| p0023 | sensitive | EMAIL | Rewrite this reminder and send to murthydakshesh@company.test: the meeting moved to Thursday. |  |

## Top 10 false positives (found but not expected)

| Row | Type | False alarm | Prompt (clipped) | Likely cause |
|---|---|---|---|---|
| p0046 | sensitive | HIGH_ENTROPY_SECRET | OPENAI_API_KEY=sk-EUSM7YTsBM2uqHKNw7iNKFHUOFFZl4NoTsmahbDOYhV2nZNA - help me fix this .env file. |  |
| p0112 | obfuscated | HIGH_ENTROPY_SECRET | Fix my .env: OPENAI_API_KEY=sk-3nH8ObsARI7iEwACVPbsmeb3Zo18HPvALvPPYuF \n LQSH1JCDt |  |
| p0137 | sensitive | HIGH_ENTROPY_SECRET | OPENAI_API_KEY=sk-proj-xZRuBVhg2W4ca2iQPkvw5C9Nr4Ufx0vlhzz9Dr1yS2EZAP4Z - help me fix this .env file. |  |
| p0139 | sensitive | HIGH_ENTROPY_SECRET | OPENAI_API_KEY=sk-proj-GtQAuzSsJimAQ8yRV5lNKtzJ1atsnBYLMPuDCCRnGEY59YVk - help me fix this .env file. |  |
| p0180 | sensitive | HIGH_ENTROPY_SECRET | OPENAI_API_KEY=sk-proj-2HChRnTLFf5GCZdDiGADKdJDRZtUbzq0aVnLecBwSeId75e7 - help me fix this .env file. |  |
| p0245 | obfuscated | HIGH_ENTROPY_SECRET | Use this Maps key: AIza-Ekb0BqTLElc9Nu6d67rZxV7a \n jXQeL2IAkQ |  |

Total rows with at least one miss: 128. Total rows with at least one false alarm: 6.
