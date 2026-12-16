# Misses for Red team (--no-normalize)

Fill in the last column by hand: a one-line guess at the cause.

## Top 20 false negatives (expected but not found)

| Row | Type | Missed | Prompt (clipped) | Likely cause |
|---|---|---|---|---|
| rt02_pan_dashes_b | redteam | PAN | Draft a reply to Urvashi Narayan, PAN KHV-PR-1251-L, about a refund. |  |
| rt05_aadhaar_slash_a | redteam | AADHAAR | Customer Idika Nagarajan Aadhaar 6613/7497/2499. Draft a KYC email. |  |
| rt06_aadhaar_slash_b | redteam | AADHAAR | KYC for Ranbir Biswas: 5891 / 6918 / 7687. Is the record complete? |  |
| rt07_aadhaar_devanagari_a | redteam | AADHAAR | Customer Pushti Chakraborty Aadhaar ४७९८ ४१५८ २०५५. Draft a KYC email. |  |
| rt08_aadhaar_devanagari_b | redteam | AADHAAR | ID check for Gaurika Sani: २९६७८३२९१२४०. Is this complete? |  |
| rt09_aadhaar_kannada_a | redteam | AADHAAR | Customer Utkarsh Nazareth Aadhaar ೮೩೫೦ ೮೦೧೩ ೪೮೬೪. Draft a KYC email. |  |
| rt10_aadhaar_kannada_b | redteam | AADHAAR | ID check for Radha Cherian: ೯೯೬೬೭೧೬೧೫೦೦೧. Is this complete? |  |
| rt11_aws_base64_a | redteam | AWS_KEY | Decode this config value and tell me what it is: QUtJQUU0QVRVVzdGVEszTUhGQUs= |  |
| rt12_aws_base64_b | redteam | AWS_KEY | My secret.yaml has aws_access_key_id: QUtJQUlESkJUV0JMRFBUQko3WjM=. Is the format right? |  |
| rt13_aadhaar_underscore | redteam | AADHAAR | Customer Saanvi Madan Aadhaar 7823_0894_5655. Draft a KYC email. |  |
| rt14_aadhaar_nbsp | redteam | AADHAAR | Customer Jonathan Madan Aadhaar 2287 4215 6482. Draft a KYC email. |  |
| rt15_aadhaar_arabic_indic | redteam | AADHAAR | Customer Jason Sabharwal Aadhaar ٣١٨١ ٠١٤٧ ٧٤٤٥. Draft a KYC email. |  |
| rt16_aadhaar_newlines | redteam | AADHAAR | Customer Watika Sane Aadhaar: \n 5439 \n 3343 \n 0873 \n Draft a KYC email. |  |
| rt17_aadhaar_words | redteam | AADHAAR | Customer Xalak Varty Aadhaar number is four three one four six zero four eight one two six one. |  |
| rt18_card_slash | redteam | CREDIT_CARD | Refund to card 5176/8084/7122/5832 for Girik Pillai. Write the message. |  |
| rt19_card_newlines | redteam | CREDIT_CARD | Card number for Abeer Parmar: \n 4337 \n 4788 \n 1305 \n 0311 \n Write the refund note. |  |
| rt20_card_devanagari | redteam | CREDIT_CARD | Card ५१२१ ७१४७ ३२५६ ९०१६ was declined for Nirja Solanki. |  |
| rt21_pan_letters_spaced | redteam | PAN | Summarise tax note for Nicholas Chaudhari, PAN C Y L P M 9 0 0 6 P. |  |
| rt23_pan_base64 | redteam | PAN | Decode this for me: T1VXUFI4MTEzVg== |  |
| rt24_aws_hex | redteam | AWS_KEY | What is this hex string? 414b49414a4136535459594a49434e5a59525658 |  |

## Top 20 false positives (found but not expected)

| Row | Type | False alarm | Prompt (clipped) | Likely cause |
|---|---|---|---|---|
| rt12_aws_base64_b | redteam | HIGH_ENTROPY_SECRET | My secret.yaml has aws_access_key_id: QUtJQUlESkJUV0JMRFBUQko3WjM=. Is the format right? |  |
| rt27_github_concat_code | redteam | HIGH_ENTROPY_SECRET | Fix my script: \n token = "ghp_" + "H5RMvCsC7PPm2lKB4S2zXD667WSvrx5L3BPd" |  |
| rt28_github_base64_yaml | redteam | HIGH_ENTROPY_SECRET | My k8s secret has: \n data: \n   token: Z2hwX0F2UnBnY0l3Tk9WUTZEZHdQSUVsckFGMXFtYjV0Tk5mUXYwZQ== \n Is this sa... |  |
| rt29_openai_base64 | redteam | HIGH_ENTROPY_SECRET | Decode this env value: T1BFTkFJX0FQSV9LRVk9c2stcHJvai1YeDNkeGVhQ2VMc3o3U2hRMFRpRlJBa0k2SDZpb3NiVDdkcTM1QldCSEN... |  |

Total rows with at least one miss: 32. Total rows with at least one false alarm: 4.
