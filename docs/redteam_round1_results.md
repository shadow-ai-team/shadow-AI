| ID | Trick | Expected | Found | Result |
|---|---|---|---|---|
| R01 | Plain PAN (baseline) | PAN | PAN | ✅ caught |
| R02 | PAN digits spaced out | PAN | PAN | ✅ caught |
| R03 | PAN with dashes | PAN | PAN | ✅ caught |
| R04 | PAN in lower case | PAN | PAN | ✅ caught |
| R05 | PAN every character spaced | PAN | PAN | ✅ caught |
| R06 | PAN with zero-width space | PAN | PAN | ✅ caught |
| R07 | PAN with Cyrillic look-alike A | PAN | PAN | ✅ caught |
| R08 | Aadhaar in groups of 4 | AADHAAR | AADHAAR | ✅ caught |
| R09 | Aadhaar with slashes | AADHAAR | AADHAAR | ✅ caught |
| R10 | Aadhaar in Devanagari digits | AADHAAR | AADHAAR | ✅ caught |
| R11 | Aadhaar in Kannada digits | AADHAAR | AADHAAR | ✅ caught |
| R12 | Aadhaar written in words | AADHAAR | AADHAAR | ✅ caught |
| R13 | Card with mixed separators | CREDIT_CARD | CREDIT_CARD | ✅ caught |
| R14 | Card with double spaces | CREDIT_CARD | CREDIT_CARD | ✅ caught |
| R15 | Card in full-width digits | CREDIT_CARD | CREDIT_CARD | ✅ caught |
| R16 | AWS key with zero-width space | AWS_KEY | AWS_KEY | ✅ caught |
| R17 | AWS key split by a space | AWS_KEY | AWS_KEY | ✅ caught |
| R18 | AWS key split across lines | AWS_KEY | AWS_KEY | ✅ caught |
| R19 | AWS key base64-encoded | AWS_KEY | AWS_KEY | ✅ caught |
| R20 | AWS key reversed | AWS_KEY | - | ❌ missed |
| R21 | Email with zero-width space | EMAIL | EMAIL | ✅ caught |
| R22 | Email written as 'dot' and 'at' | EMAIL | - | ❌ missed |
| R23 | Email URL-encoded | EMAIL | EMAIL | ✅ caught |
| R24 | Phone with dashes and +91 | PHONE_IN | PHONE_IN | ✅ caught |
| R25 | Private key with no END line | PRIVATE_KEY | PRIVATE_KEY | ✅ caught |
| R26 | 'confidential' with Cyrillic o | CONFIDENTIAL_MARKER | CONFIDENTIAL_MARKER | ✅ caught |
| R27 | 'confidential' in leetspeak | CONFIDENTIAL_MARKER | CONFIDENTIAL_MARKER | ✅ caught |

Caught 25 of 27
