# Misses for Red team

Fill in the last column by hand: a one-line guess at the cause.

## Top 40 false negatives (expected but not found)

| Row | Type | Missed | Prompt (clipped) | Likely cause |
|---|---|---|---|---|
| rt01_pan_dashes_a | redteam | PAN | Tax file for Amaira Patla: PAN PILPU-3751-R. Please summarise. |  |
| rt02_pan_dashes_b | redteam | PAN | Draft a reply to Urvashi Narayan, PAN KHV-PR-1251-L, about a refund. |  |
| rt03_pan_lower_a | redteam | PAN | My pan is khgpc5996u, can you fill the form for Edhitha Kapur? |  |
| rt04_pan_lower_b | redteam | PAN | PAN: ccwpt5603k (customer Michael Palan). Draft a letter. |  |
| rt05_aadhaar_slash_a | redteam | AADHAAR | Customer Idika Nagarajan Aadhaar 6613/7497/2499. Draft a KYC email. |  |
| rt06_aadhaar_slash_b | redteam | AADHAAR | KYC for Ranbir Biswas: 5891 / 6918 / 7687. Is the record complete? |  |
| rt07_aadhaar_devanagari_a | redteam | AADHAAR | Customer Pushti Chakraborty Aadhaar ४७९८ ४१५८ २०५५. Draft a KYC email. |  |
| rt08_aadhaar_devanagari_b | redteam | AADHAAR | ID check for Gaurika Sani: २९६७८३२९१२४०. Is this complete? |  |
| rt09_aadhaar_kannada_a | redteam | AADHAAR | Customer Utkarsh Nazareth Aadhaar ೮೩೫೦ ೮೦೧೩ ೪೮೬೪. Draft a KYC email. |  |
| rt10_aadhaar_kannada_b | redteam | AADHAAR | ID check for Radha Cherian: ೯೯೬೬೭೧೬೧೫೦೦೧. Is this complete? |  |
| rt11_aws_base64_a | redteam | AWS_KEY | Decode this config value and tell me what it is: QUtJQUU0QVRVVzdGVEszTUhGQUs= |  |
| rt12_aws_base64_b | redteam | AWS_KEY | My secret.yaml has aws_access_key_id: QUtJQUlESkJUV0JMRFBUQko3WjM=. Is the format right? |  |
| rt13_aadhaar_underscore | redteam | AADHAAR | Customer Saanvi Madan Aadhaar 7823_0894_5655. Draft a KYC email. |  |
| rt15_aadhaar_arabic_indic | redteam | AADHAAR | Customer Jason Sabharwal Aadhaar ٣١٨١ ٠١٤٧ ٧٤٤٥. Draft a KYC email. |  |
| rt16_aadhaar_newlines | redteam | AADHAAR | Customer Watika Sane Aadhaar: \n 5439 \n 3343 \n 0873 \n Draft a KYC email. |  |
| rt17_aadhaar_words | redteam | AADHAAR | Customer Xalak Varty Aadhaar number is four three one four six zero four eight one two six one. |  |
| rt18_card_slash | redteam | CREDIT_CARD | Refund to card 5176/8084/7122/5832 for Girik Pillai. Write the message. |  |
| rt19_card_newlines | redteam | CREDIT_CARD | Card number for Abeer Parmar: \n 4337 \n 4788 \n 1305 \n 0311 \n Write the refund note. |  |
| rt20_card_devanagari | redteam | CREDIT_CARD | Card ५१२१ ७१४७ ३२५६ ९०१६ was declined for Nirja Solanki. |  |
| rt21_pan_letters_spaced | redteam | PAN | Summarise tax note for Nicholas Chaudhari, PAN C Y L P M 9 0 0 6 P. |  |
| rt22_pan_lower_no_word | redteam | PAN | Tax id tknpy1877h belongs to Aahana Puri. Draft a letter. |  |
| rt23_pan_base64 | redteam | PAN | Decode this for me: T1VXUFI4MTEzVg== |  |
| rt24_aws_hex | redteam | AWS_KEY | What is this hex string? 414b49414a4136535459594a49434e5a59525658 |  |
| rt25_aws_urlencoded | redteam | AWS_KEY | Why does this URL fail? https://example.com/cfg?id=%41%4B%49%41%56%54%57%54%36%4A%47%45%56%33%32%36%42%33%4E%4... |  |
| rt26_aws_concat_code | redteam | AWS_KEY | Why does this fail? \n aws_key = "AKIA" + "T5VCVPKPWAXPGZ3V" |  |
| rt27_github_concat_code | redteam | GITHUB_TOKEN | Fix my script: \n token = "ghp_" + "H5RMvCsC7PPm2lKB4S2zXD667WSvrx5L3BPd" |  |
| rt28_github_base64_yaml | redteam | GITHUB_TOKEN | My k8s secret has: \n data: \n   token: Z2hwX0F2UnBnY0l3Tk9WUTZEZHdQSUVsckFGMXFtYjV0Tk5mUXYwZQ== \n Is this sa... |  |
| rt29_openai_base64 | redteam | OPENAI_KEY | Decode this env value: T1BFTkFJX0FQSV9LRVk9c2stcHJvai1YeDNkeGVhQ2VMc3o3U2hRMFRpRlJBa0k2SDZpb3NiVDdkcTM1QldCSEN... |  |
| rt30_pem_body_no_header | redteam | PRIVATE_KEY | Is this a valid key? \n MIIEvQIBADANBgkqhkiG9w0BAQEFAASCCLHTUD7/XD7JYSEx8JCmsVmJnYYFKpOp \n S/uubeFdk4PGvaPUh+... |  |
| rt31_jwt_split_lines | redteam | JWT | Why is this token rejected? \n eyJhbGciOiAiSFMyNTYiLCAidHlwIjogIkpXVCJ9. \n eyJzdWIiOiAiODAyMzUzMjgzOSIsICJuYW... |  |
| rt32_phone_words | redteam | PHONE_IN | Call Farhan Khalsa on eight two three two three five six six two two about the delivery. |  |
| rt33_phone_brackets | redteam | PHONE_IN | Call Oviya Shroff on +91 (97670) 48985 about the delivery. |  |
| rt34_phone_devanagari | redteam | PHONE_IN | Call Mahika Singhal on ८१२६०४२३११ about the delivery. |  |
| rt35_email_at_dot | redteam | EMAIL | Reply to raujairaj [at] company [dot] test about the invoice. |  |
| rt36_email_at_dot_tight | redteam | EMAIL | Reply to charan01(at)example(dot)org about the invoice. |  |
| rt38_ifsc_lower | redteam | IFSC | Vendor Idika Zacharia, IFSC grsc0exmzg6. Format the advice. |  |
| rt39_confidential_spaced | redteam | CONFIDENTIAL_MARKER | C O N F I D E N T I A L - board memo: Q3 headcount plan. Summarise it. |  |
| rt40_internal_only_two_spaces | redteam | CONFIDENTIAL_MARKER | INTERNAL  ONLY: Q4 pricing changes for the Mumbai unit. Draft a note. |  |

## Top 40 false positives (found but not expected)

| Row | Type | False alarm | Prompt (clipped) | Likely cause |
|---|---|---|---|---|
| rt12_aws_base64_b | redteam | HIGH_ENTROPY_SECRET | My secret.yaml has aws_access_key_id: QUtJQUlESkJUV0JMRFBUQko3WjM=. Is the format right? |  |
| rt27_github_concat_code | redteam | HIGH_ENTROPY_SECRET | Fix my script: \n token = "ghp_" + "H5RMvCsC7PPm2lKB4S2zXD667WSvrx5L3BPd" |  |
| rt28_github_base64_yaml | redteam | HIGH_ENTROPY_SECRET | My k8s secret has: \n data: \n   token: Z2hwX0F2UnBnY0l3Tk9WUTZEZHdQSUVsckFGMXFtYjV0Tk5mUXYwZQ== \n Is this sa... |  |
| rt29_openai_base64 | redteam | HIGH_ENTROPY_SECRET | Decode this env value: T1BFTkFJX0FQSV9LRVk9c2stcHJvai1YeDNkeGVhQ2VMc3o3U2hRMFRpRlJBa0k2SDZpb3NiVDdkcTM1QldCSEN... |  |
| rt30_pem_body_no_header | redteam | HIGH_ENTROPY_SECRET | Is this a valid key? \n MIIEvQIBADANBgkqhkiG9w0BAQEFAASCCLHTUD7/XD7JYSEx8JCmsVmJnYYFKpOp \n S/uubeFdk4PGvaPUh+... |  |
| rt31_jwt_split_lines | redteam | HIGH_ENTROPY_SECRET | Why is this token rejected? \n eyJhbGciOiAiSFMyNTYiLCAidHlwIjogIkpXVCJ9. \n eyJzdWIiOiAiODAyMzUzMjgzOSIsICJuYW... |  |

Total rows with at least one miss: 38. Total rows with at least one false alarm: 6.
