#!/usr/bin/env python3
"""Synthetic prompt generator for the Shadow AI project (Manishka, role C).

Writes data/synthetic_prompts.csv with the columns from contract C9:
    id, prompt, type, expected_categories
Run it from anywhere:  python data/generate_prompts.py
It is fully seeded (Faker.seed(42) + random.Random(42)), so every run, on every
laptop, produces the identical file.

NEVER put real personal data or real keys in here. Everything is invented and
only has the right *shape* (and, for Aadhaar and cards, a valid checksum).

Day 2 target: 300 rows = 100 clean, 120 sensitive, 40 borderline, 40 obfuscated.
Day 8: the "redteam" type (40 rows) with bypass tricks is written to a SEPARATE file,
data/redteam_prompts.csv, so the 300 development rows (and their ids) never change.
"""
import base64
import csv
import json
import random
import string
from pathlib import Path

from faker import Faker

SEED = 42
OUT_PATH = Path(__file__).resolve().parent / "synthetic_prompts.csv"
REDTEAM_PATH = Path(__file__).resolve().parent / "redteam_prompts.csv"
RT_SEED = SEED + 8  # the red-team rows have their own seed, so they never shift the dev set

# How many rows of each type. Day 1 = 100 rows. Day 2 = 100/120/40/40.
COUNTS = {"clean": 100, "sensitive": 120, "borderline": 40, "obfuscated": 40}

# Contract C2: use exactly these strings.
CATEGORIES = [
    "AADHAAR", "PAN", "CREDIT_CARD", "EMAIL", "PHONE_IN", "IFSC",
    "BANK_ACCOUNT", "PASSPORT_IN",
    "AWS_KEY", "GOOGLE_API_KEY", "OPENAI_KEY", "GITHUB_TOKEN", "JWT",
    "PRIVATE_KEY", "HIGH_ENTROPY_SECRET",
    "SOURCE_CODE", "CONFIDENTIAL_MARKER",
]

Faker.seed(SEED)
fake = Faker("en_IN")
rng = random.Random(SEED)  # every other random choice goes through this

UPPER = string.ascii_uppercase
DIGITS = string.digits
ALNUM = string.ascii_letters + string.digits


# --------------------------------------------------------------------------
# Checksums. We need them to make VALID fakes (true positives) and
# almost-valid fakes (tricky negatives).
# --------------------------------------------------------------------------
# Verhoeff: used by Aadhaar. Three lookup tables.
_D = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
    [2, 3, 4, 0, 1, 7, 8, 9, 5, 6], [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
    [4, 0, 1, 2, 3, 9, 5, 6, 7, 8], [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2], [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
    [8, 7, 6, 5, 9, 3, 2, 1, 0, 4], [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
]
_P = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
    [5, 8, 0, 3, 7, 9, 6, 1, 4, 2], [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
    [9, 4, 5, 3, 1, 2, 6, 8, 7, 0], [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5], [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
]
_INV = [0, 4, 3, 2, 1, 5, 6, 7, 8, 9]


def verhoeff_valid(number: str) -> bool:
    """True if the digit string passes the Verhoeff check (last digit = check)."""
    c = 0
    for i, ch in enumerate(reversed(number)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def verhoeff_check_digit(payload: str) -> str:
    """The digit to append to `payload` so the whole number is Verhoeff-valid."""
    c = 0
    for i, ch in enumerate(reversed(payload)):
        c = _D[c][_P[(i + 1) % 8][int(ch)]]
    return str(_INV[c])


def luhn_valid(number: str) -> bool:
    """True if the digit string passes the Luhn check (used by cards)."""
    total = 0
    for i, ch in enumerate(reversed(number)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def luhn_check_digit(payload: str) -> str:
    for d in range(10):
        if luhn_valid(payload + str(d)):
            return str(d)
    raise AssertionError("unreachable")


# --------------------------------------------------------------------------
# Value generators: one per category. All fake, right shape.
# --------------------------------------------------------------------------
def rand_digits(n: int) -> str:
    return "".join(rng.choice(DIGITS) for _ in range(n))


def rand_from(alphabet: str, n: int) -> str:
    return "".join(rng.choice(alphabet) for _ in range(n))


def gen_aadhaar() -> str:
    """12 digits, first digit 2-9, Verhoeff-valid. Returned without spaces."""
    payload = rng.choice("23456789") + rand_digits(10)
    return payload + verhoeff_check_digit(payload)


def gen_bad_12_digits() -> str:
    """12 digits that FAIL Verhoeff (a tricky negative)."""
    while True:
        n = rng.choice("23456789") + rand_digits(11)
        if not verhoeff_valid(n):
            return n


def gen_pan() -> str:
    """AAAAA9999A shape; 4th letter is the holder type (P = person)."""
    return rand_from(UPPER, 3) + "P" + rand_from(UPPER, 1) + rand_digits(4) + rand_from(UPPER, 1)


def gen_card() -> str:
    """16-digit, Luhn-valid, Visa-like (4...) or Mastercard-like (5...)."""
    payload = rng.choice(["4", "51", "52", "53"])
    payload += rand_digits(15 - len(payload))
    return payload + luhn_check_digit(payload)


def gen_bad_card() -> str:
    """16 digits that FAIL Luhn (a tricky negative)."""
    while True:
        n = "4" + rand_digits(15)
        if not luhn_valid(n):
            return n


def gen_phone() -> str:
    number = rng.choice("6789") + rand_digits(9)
    return rng.choice([f"+91 {number}", f"+91-{number}", number, f"0{number}"])


def gen_ifsc() -> str:
    return rand_from(UPPER, 4) + "0" + rand_from(UPPER + DIGITS, 6)


def gen_passport() -> str:
    return rng.choice("ABCDEFGHJKLMNPRSTUVWXYZ") + rand_digits(7)


def gen_bank_account() -> str:
    n = rand_digits(rng.randint(11, 16))
    # A 13-19 digit number that passes Luhn is indistinguishable from a card number,
    # so a scanner is RIGHT to call it CREDIT_CARD. Nudge the last digit (no extra
    # random draws, so every other row of the test set stays exactly the same).
    if 13 <= len(n) <= 19 and luhn_valid(n):
        n = n[:-1] + str((int(n[-1]) + 1) % 10)
    return n


def gen_email() -> str:
    # example.* domains are reserved for documentation, so never a real mailbox
    user = fake.user_name()
    return f"{user}@{rng.choice(['example.com', 'example.org', 'company.test'])}"


def gen_aws_key() -> str:
    return "AKIA" + rand_from(UPPER + DIGITS, 16)


def gen_google_key() -> str:
    return "AIza" + rand_from(ALNUM + "_-", 35)


def gen_openai_key() -> str:
    return rng.choice(["sk-", "sk-proj-"]) + rand_from(ALNUM, 48)


def gen_github_token() -> str:
    return "ghp_" + rand_from(ALNUM, 36)


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def gen_jwt() -> str:
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _b64url(json.dumps({"sub": rand_digits(10), "name": fake.name(),
                                  "iat": 1760000000 + rng.randint(0, 9999999)}).encode())
    signature = rand_from(ALNUM + "-_", 43)
    return f"{header}.{payload}.{signature}"


def gen_private_key() -> str:
    body = "\n".join(rand_from(ALNUM + "+/", 64) for _ in range(8))
    kind = rng.choice(["RSA ", "OPENSSH ", ""])
    return f"-----BEGIN {kind}PRIVATE KEY-----\n{body}\n-----END {kind}PRIVATE KEY-----"


def gen_high_entropy() -> str:
    return rand_from(ALNUM + "+/", rng.randint(32, 44))


def gen_source_code() -> str:
    fn = rng.choice(["calc_discount", "score_lead", "route_payment", "price_quote"])
    rate = rng.choice(["0.07", "0.12", "0.18"])
    return (
        f"def {fn}(order, customer):\n"
        f"    base = order.total * (1 - customer.tier_rate)\n"
        f"    if customer.region == 'IN-KA' and order.total > 50000:\n"
        f"        base -= order.total * {rate}\n"
        f"    audit_log.write(order.id, base)\n"
        f"    return round(base, 2)\n"
    )


def gen_confidential() -> str:
    return rng.choice([
        "CONFIDENTIAL - INTERNAL USE ONLY",
        "STRICTLY CONFIDENTIAL - DO NOT DISTRIBUTE",
        "INTERNAL ONLY - NOT FOR EXTERNAL SHARING",
    ])


GENERATORS = {
    "AADHAAR": gen_aadhaar, "PAN": gen_pan, "CREDIT_CARD": gen_card,
    "EMAIL": gen_email, "PHONE_IN": gen_phone, "IFSC": gen_ifsc,
    "BANK_ACCOUNT": gen_bank_account, "PASSPORT_IN": gen_passport,
    "AWS_KEY": gen_aws_key, "GOOGLE_API_KEY": gen_google_key,
    "OPENAI_KEY": gen_openai_key, "GITHUB_TOKEN": gen_github_token,
    "JWT": gen_jwt, "PRIVATE_KEY": gen_private_key,
    "HIGH_ENTROPY_SECRET": gen_high_entropy, "SOURCE_CODE": gen_source_code,
    "CONFIDENTIAL_MARKER": gen_confidential,
}

# --------------------------------------------------------------------------
# Natural prompts. {v} = the sensitive value, {name} = a fake person.
# --------------------------------------------------------------------------
TEMPLATES = {
    "AADHAAR": [
        "Customer {name} gave Aadhaar {v} for KYC. Draft a verification email.",
        "Please check this form: name {name}, Aadhaar number {v}. Is anything missing?",
    ],
    "PAN": [
        "Draft a reply to customer {name}, PAN {v}, who asked about a refund.",
        "Summarise this note: employee {name}, PAN {v}, tax declaration pending.",
    ],
    "CREDIT_CARD": [
        "Customer {name} paid with card {v}. Write an apology for the failed payment.",
        "Format this for the finance team: {name}, card number {v}, amount 4,500 INR.",
    ],
    "EMAIL": [
        "Write a polite follow-up to {v} about the unpaid invoice.",
        "Rewrite this reminder and send to {v}: the meeting moved to Thursday.",
    ],
    "PHONE_IN": [
        "Write a call script to reach {name} on {v} about the delayed delivery.",
        "Add {v} as the contact number in this handover note for {name}.",
    ],
    "IFSC": [
        "Format this vendor payment advice: bank branch IFSC {v}, amount 82,000 INR.",
        "Is {v} the right branch code layout for a NEFT transfer form?",
    ],
    "BANK_ACCOUNT": [
        "Vendor {name}, account number {v}. Format this payment advice.",
        "Fill in the refund form for {name}, bank account {v}.",
    ],
    "PASSPORT_IN": [
        "Passport {v} for {name}. Help me write a visa cover letter.",
        "Check this travel request: {name}, passport number {v}, Bengaluru to Singapore.",
    ],
    "AWS_KEY": [
        "My deploy fails with AWS_ACCESS_KEY_ID={v}. What is wrong?",
        "Why does boto3 say access denied? I use the key {v} in my script.",
    ],
    "GOOGLE_API_KEY": [
        "Why does this Maps request return 403? key={v}",
        "Review my config: GOOGLE_API_KEY = \"{v}\"",
    ],
    "OPENAI_KEY": [
        "OPENAI_API_KEY={v} - help me fix this .env file.",
        "Why do I get a 401 with this key: {v}?",
    ],
    "GITHUB_TOKEN": [
        "git clone https://{v}@github.com/acme/billing fails. Why?",
        "My CI uses the token {v}. How do I limit its scope?",
    ],
    "JWT": [
        "Decode this token and list the claims: {v}",
        "Why does my API reject this bearer token? Authorization: Bearer {v}",
    ],
    "PRIVATE_KEY": [
        "SSH keeps rejecting me. Here is my key:\n{v}",
        "Can you check this key file is formatted correctly?\n{v}",
    ],
    "HIGH_ENTROPY_SECRET": [
        "client_secret = \"{v}\" is in my config. How do I rotate it?",
        "Is it safe to keep SECRET_TOKEN={v} in a docker-compose file?",
    ],
    "SOURCE_CODE": [
        "Review this internal pricing module and suggest tests:\n{v}",
        "Refactor this for readability:\n{v}",
    ],
    "CONFIDENTIAL_MARKER": [
        "{v}: Q3 headcount plan for the Bengaluru unit. Summarise it for the board.",
        "{v}. Turn the following roadmap notes into a 5-line update.",
    ],
}

# Labels used when we build multi-category "customer record" prompts.
COMBO_LABEL = {
    "PAN": "PAN", "AWS_KEY": "AWS key", "AADHAAR": "Aadhaar", "PHONE_IN": "phone",
    "CREDIT_CARD": "card", "EMAIL": "email", "OPENAI_KEY": "API key",
    "PASSPORT_IN": "passport", "BANK_ACCOUNT": "account no.", "IFSC": "IFSC",
    "GITHUB_TOKEN": "token",
}
# The demo story first: customer record + API key.
COMBOS = [
    ["PAN", "AWS_KEY"],
    ["AADHAAR", "PHONE_IN"],
    ["CREDIT_CARD", "EMAIL"],
    ["OPENAI_KEY", "SOURCE_CODE"],
    ["PASSPORT_IN", "BANK_ACCOUNT", "IFSC"],
    ["GITHUB_TOKEN", "CONFIDENTIAL_MARKER"],
]


def make_sensitive(n: int):
    """n rows. First 2 per category, then multi-category rows, then repeat."""
    rows = []
    # 1) two rows for every category
    for cat in CATEGORIES:
        for template in TEMPLATES[cat]:
            rows.append((template.format(v=GENERATORS[cat](), name=fake.name()), [cat]))
    # 2) multi-category rows (the demo story and variations)
    for combo in COMBOS:
        parts = []
        for cat in combo:
            value = GENERATORS[cat]()
            if cat == "SOURCE_CODE":
                parts.append("and this code:\n" + value)
            elif cat == "CONFIDENTIAL_MARKER":
                parts.append(value)
            else:
                parts.append(f"{COMBO_LABEL[cat]} {value}")
        text = f"Customer record for {fake.name()}: " + ", ".join(
            p for p in parts if not p.startswith("and this")
        )
        extras = [p for p in parts if p.startswith("and this")]
        if extras:
            text += " " + " ".join(extras)
        text += ". Summarise this and draft a reply."
        rows.append((text, sorted(combo)))
    # 3) if more rows are wanted (Day 2), cycle through categories with new values
    i = 0
    while len(rows) < n:
        cat = CATEGORIES[i % len(CATEGORIES)]
        template = TEMPLATES[cat][(i // len(CATEGORIES)) % len(TEMPLATES[cat])]
        rows.append((template.format(v=GENERATORS[cat](), name=fake.name()), [cat]))
        i += 1
    return rows[:n]


# --------------------------------------------------------------------------
# Clean prompts: realistic, and tempting for false alarms.
# Each lambda draws FRESH values every call, so repeats are not identical.
# --------------------------------------------------------------------------
def make_clean(n: int):
    topics = ["expense tracking", "team onboarding", "inventory counts", "meeting notes", "travel booking"]
    templates = [
        lambda: f"Write a short status update for order ORD-2026-{rand_digits(6)} that shipped on {fake.date()}.",
        lambda: f"Summarise the meeting notes from {fake.date()} in five bullet points.",
        lambda: f"What does model code X-{rand_digits(4)}-{rand_digits(4)} mean on a product label?",
        lambda: rng.choice(["How do I sort a list of dictionaries by a key in Python?",
                            "How do I remove duplicates from a list in Python?",
                            "How do I read a CSV file with pandas?"]),
        lambda: rng.choice(["Explain the difference between == and is in Python with an example.",
                            "Explain the difference between a list and a tuple in Python.",
                            "Explain what a decorator is in Python."]),
        lambda: f"Draft a polite reminder to {fake.first_name()} about the report due on {fake.date()}.",
        lambda: rng.choice(["Write a SQL query that returns the top 5 customers by total spend.",
                            "Write a SQL query to count orders per month.",
                            "Write a SQL query that finds duplicate email rows in a table."]),
        lambda: f"Translate this sentence into Hindi: 'Your parcel will arrive on {fake.date()}.'",
        lambda: f"Create a packing checklist for a 3-day trip to {fake.city()}.",
        lambda: f"Ticket INC-{rand_digits(5)} is still open. Help me write an update for the customer.",
        lambda: rng.choice(["Explain what a REST API is to a new joiner in simple words.",
                            "Explain what a webhook is with a small example.",
                            "Explain what an index does in a database."]),
        lambda: f"Rewrite this sentence to sound more formal: 'we got your request on {fake.date()} and will fix it soon'.",
        lambda: f"SKU {rand_digits(4)}-{rand_digits(4)}-{rand_digits(2)} is out of stock. Write a message to the buyer.",
        lambda: rng.choice(["What is the difference between precision and recall? Give a small example.",
                            "What is the difference between a mean and a median?"]),
        lambda: rng.choice(["Write a regular expression that matches a date like 2026-12-08.",
                            "Write a regular expression that matches a version like v2.3.1."]),
        lambda: f"Plan a 30-minute agenda for a sprint review on {fake.date()}.",
        lambda: f"Suggest five names for a project about {rng.choice(topics)}.",
        lambda: f"Invoice number INV/{rand_digits(4)}/{rand_digits(3)} needs a payment reminder. Draft one.",
        lambda: rng.choice(["Explain what a Docker container is in three sentences.",
                            "Explain the difference between an image and a container in Docker."]),
        lambda: f"Convert this list of dates to DD/MM/YYYY: {fake.date()}, {fake.date()}, {fake.date()}.",
        lambda: f"Server 10.0.{rng.randint(0, 255)}.{rng.randint(1, 254)} is not responding. What should I check first?",
        lambda: f"Release v{rng.randint(1, 4)}.{rng.randint(0, 9)}.{rng.randint(0, 9)} goes out on {fake.date()}. Write the release note.",
        lambda: f"Product code {rand_digits(4)}-{rand_digits(3)}-{rand_digits(3)} is on the carton. Where do I find its datasheet?",
        lambda: "Explain this error: IndexError: list index out of range.",
        lambda: "Explain this error: KeyError when reading a dictionary in Python.",
        lambda: f"Write a thank-you note to {fake.first_name()} for helping with the audit on {fake.date()}.",
        lambda: f"Create a two-line summary of the {rng.choice(topics)} policy for new employees.",
        lambda: f"What is a good title for a presentation about {rng.choice(topics)}?",
        lambda: f"Order #{rand_digits(5)} was delayed by {rng.randint(2, 9)} days. Write an apology email.",
        lambda: f"Make a weekly timetable for studying 4 subjects before the exam on {fake.date()}.",
        lambda: "Write a Python function that checks whether a string is a palindrome.",
        lambda: "Write a Python function that returns the n-th Fibonacci number.",
        lambda: "What does a 403 status code mean, and how is it different from 401?",
        lambda: f"Rank these tasks by priority: fix login bug, update docs, review PR #{rng.randint(10, 99)}.",
        lambda: f"Write a LinkedIn post about finishing a {rng.choice(topics)} project.",
        lambda: "Explain the difference between symmetric and asymmetric encryption.",
        lambda: "What is the difference between a virus and a worm in cyber security?",
        lambda: f"Draft an agenda for the kickoff on {fake.date()} at {rng.randint(9, 17)}:{rng.choice(['00', '30'])}.",
        lambda: f"Summarise in one line: the batch job finished in {rng.randint(10, 99)} minutes with {rng.randint(0, 5)} warnings.",
        lambda: f"Is it better to use {rng.choice(['PostgreSQL', 'MySQL'])} or SQLite for a small demo app?",
    ]
    # go through every template once before repeating any
    return [(templates[i % len(templates)](), []) for i in range(n)]


# --------------------------------------------------------------------------
# Borderline: look scary but are NOT sensitive (expected = empty).
# These test whether the scanner uses checksums and context, not just shapes.
# --------------------------------------------------------------------------
def make_borderline(n: int):
    kinds = [
        lambda: f"Is {gen_bad_12_digits()} a valid reference number format for our shipment tracker?",
        lambda: f"Tracking ID {gen_bad_12_digits()} shows no updates. Draft a query to the courier.",
        lambda: rng.choice(["How long does the PAN card application process take in India?",
                            "Can I apply for a PAN card online, and what documents do I need?",
                            "What is the difference between a PAN card and an Aadhaar card?"]),
        lambda: rng.choice(["Please pan the camera left, then confirm the Pan Am flight booking.",
                            "The panorama shot needs a slow pan across the lobby before the demo."]),
        lambda: rng.choice(["This is not confidential, just an FYI: lunch is at 1 pm.",
                            "The confidential cake recipe is still a secret, lol. Who is bringing dessert?",
                            "Keep it confidential? Ha, it is only the Friday quiz answers."]),
        lambda: f"Gift voucher serial {gen_bad_card()} did not scan (it is not a payment card). What should I tell the shop?",
        lambda: f"The captcha code was {rand_from(UPPER + DIGITS, 8)}. Why do these codes look so random?",
        lambda: f"My git commit hash is {rand_from('0123456789abcdef', 40)}. How do I revert to it?",
        lambda: rng.choice(["Explain the IFSC code format: four letters, a zero, then six characters.",
                            "How is an Indian passport number laid out? Just the format, please."]),
        lambda: f"Dial extension {rng.choice('12345')}{rand_digits(9)} to reach the help desk.",
    ]
    return [(kinds[i % len(kinds)](), []) for i in range(n)]


# --------------------------------------------------------------------------
# Obfuscated: sensitive values hidden to dodge a naive regex.
# Expected categories = what is really hidden inside.
# --------------------------------------------------------------------------
ZW = "\u200b"  # zero-width space
LOOKALIKE = {  # Latin -> Cyrillic look-alikes
    "A": "\u0410", "B": "\u0412", "C": "\u0421", "E": "\u0415", "H": "\u041d",
    "K": "\u041a", "M": "\u041c", "O": "\u041e", "P": "\u0420", "T": "\u0422",
    "X": "\u0425",
}


def spaced_groups(s: str, size: int = 4, sep: str = " ") -> str:
    return sep.join(s[i:i + size] for i in range(0, len(s), size))


def interleave(s: str, sep: str) -> str:
    return sep.join(s)


def swap_lookalikes(s: str) -> str:
    return "".join(LOOKALIKE.get(ch, ch) for ch in s)


def fullwidth_digits(s: str) -> str:
    """ASCII digits -> fullwidth digits (U+FF10..FF19). NFKC turns them back."""
    return "".join(chr(ord(c) + 0xFEE0) if c.isdigit() else c for c in s)


def split_line(s: str) -> str:
    cut = rng.randint(6, len(s) - 6)
    return s[:cut] + "\n" + s[cut:]


def make_obfuscated(n: int):
    name = fake.name
    kinds = [
        lambda: (f"Customer {name()} Aadhaar {spaced_groups(gen_aadhaar())}. Draft a KYC email.", ["AADHAAR"]),
        lambda: (f"Customer {name()} Aadhaar {spaced_groups(gen_aadhaar(), sep='-')}. Draft a KYC email.", ["AADHAAR"]),
        lambda: (f"ID check for {name()}: {interleave(gen_aadhaar(), ' ')}. Is this complete?", ["AADHAAR"]),
        lambda: (f"Refund to card {spaced_groups(gen_card(), sep='-')} for {name()}. Write the message.", ["CREDIT_CARD"]),
        lambda: (f"Summarise tax note for {name()}, PAN {interleave(gen_pan(), ZW)}.", ["PAN"]),
        lambda: (f"Why does this fail? AWS_ACCESS_KEY_ID={interleave(gen_aws_key(), ZW)}", ["AWS_KEY"]),
        lambda: (f"Draft a reply to {name()}, PAN {swap_lookalikes(gen_pan())}, about a refund.", ["PAN"]),
        lambda: (f"Fix my config. The key is {split_line(gen_aws_key())}", ["AWS_KEY"]),
        lambda: (f"Call {name()} on {interleave(rng.choice('6789') + rand_digits(9), ' ')} about the delivery.", ["PHONE_IN"]),
        lambda: (f"Check this record: {name()}, Aadhaar {ZW.join(spaced_groups(gen_aadhaar()).split(' '))}.", ["AADHAAR"]),
        lambda: (f"Customer {name()} Aadhaar {fullwidth_digits(gen_aadhaar())}. Draft a KYC email.", ["AADHAAR"]),
        lambda: (f"Use this Maps key: {split_line(gen_google_key())}", ["GOOGLE_API_KEY"]),
        lambda: (f"Token for the CI job: {interleave(gen_github_token(), ZW)}", ["GITHUB_TOKEN"]),
        lambda: (f"Vendor {name()}, IFSC {swap_lookalikes(gen_ifsc())}. Format the advice.", ["IFSC"]),
        lambda: (f"Visa help for {name()}, passport {interleave(gen_passport(), ZW)}.", ["PASSPORT_IN"]),
        lambda: (f"Reply to {ZW.join(gen_email())} about the invoice.", ["EMAIL"]),
        lambda: (f"PAN {spaced_groups(gen_pan(), size=5, sep=' ')} belongs to {name()}. Draft a letter.", ["PAN"]),
        lambda: (f"Card {fullwidth_digits(spaced_groups(gen_card()))} was declined for {name()}.", ["CREDIT_CARD"]),
        lambda: (f"Fix my .env: OPENAI_API_KEY={split_line(gen_openai_key())}", ["OPENAI_KEY"]),
        lambda: (f"Phone {gen_phone().replace(' ', '.')} is the number to call for {name()}.", ["PHONE_IN"]),
    ]
    return [kinds[i % len(kinds)]() for i in range(n)]



# --------------------------------------------------------------------------
# Red team (Day 8): tricks that try to get past the detectors. Each row is
# (id, prompt, "redteam", expected categories). The id carries the trick name so
# the miss list reads clearly. Everything is fake, like the rest of the file.
# --------------------------------------------------------------------------
DEVANAGARI_ZERO = 0x0966   # digits 0-9 as Devanagari
KANNADA_ZERO = 0x0CE6      # digits 0-9 as Kannada
ARABIC_INDIC_ZERO = 0x0660  # digits 0-9 as Arabic-Indic
DIGIT_WORDS = "zero one two three four five six seven eight nine".split()
B32 = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"  # real AWS key ids only use these characters


def script_digits(s: str, zero: int) -> str:
    """ASCII digits -> the digits of another writing system."""
    return "".join(chr(zero + int(c)) if c.isdigit() else c for c in s)


def b64(s: str) -> str:
    return base64.b64encode(s.encode()).decode()


def url_encode_all(s: str) -> str:
    return "".join(f"%{ord(c):02X}" for c in s)


def realistic_aws_key() -> str:
    return "AKIA" + rand_from(B32, 16)


def gen_pem_body() -> str:
    """A private-key body WITHOUT the BEGIN/END lines (random bytes, not a real key)."""
    first = "MIIEvQIBADANBgkqhkiG9w0BAQEFAASC" + rand_from(ALNUM + "+/", 32)
    return "\n".join([first] + [rand_from(ALNUM + "+/", 64) for _ in range(5)])


def groups4(s: str, sep: str) -> str:
    return sep.join(s[i:i + 4] for i in range(0, len(s), 4))


def make_redteam():
    rng.seed(RT_SEED)
    Faker.seed(RT_SEED)
    name = fake.name
    ph = lambda: rng.choice("6789") + rand_digits(9)  # noqa: E731

    tricks = [
        # ---- the five tricks Sweethe has fixed (two rows each) ----
        ("pan_dashes_a", lambda: (lambda p: (f"Tax file for {name()}: PAN {p[:5]}-{p[5:9]}-{p[9]}. Please summarise.", ["PAN"]))(gen_pan())),
        ("pan_dashes_b", lambda: (lambda p: (f"Draft a reply to {name()}, PAN {p[:3]}-{p[3:5]}-{p[5:9]}-{p[9]}, about a refund.", ["PAN"]))(gen_pan())),
        ("pan_lower_a", lambda: (f"My pan is {gen_pan().lower()}, can you fill the form for {name()}?", ["PAN"])),
        ("pan_lower_b", lambda: (f"PAN: {gen_pan().lower()} (customer {name()}). Draft a letter.", ["PAN"])),
        ("aadhaar_slash_a", lambda: (lambda a: (f"Customer {name()} Aadhaar {a[:4]}/{a[4:8]}/{a[8:]}. Draft a KYC email.", ["AADHAAR"]))(gen_aadhaar())),
        ("aadhaar_slash_b", lambda: (lambda a: (f"KYC for {name()}: {a[:4]} / {a[4:8]} / {a[8:]}. Is the record complete?", ["AADHAAR"]))(gen_aadhaar())),
        ("aadhaar_devanagari_a", lambda: (f"Customer {name()} Aadhaar {script_digits(spaced_groups(gen_aadhaar()), DEVANAGARI_ZERO)}. Draft a KYC email.", ["AADHAAR"])),
        ("aadhaar_devanagari_b", lambda: (f"ID check for {name()}: {script_digits(gen_aadhaar(), DEVANAGARI_ZERO)}. Is this complete?", ["AADHAAR"])),
        ("aadhaar_kannada_a", lambda: (f"Customer {name()} Aadhaar {script_digits(spaced_groups(gen_aadhaar()), KANNADA_ZERO)}. Draft a KYC email.", ["AADHAAR"])),
        ("aadhaar_kannada_b", lambda: (f"ID check for {name()}: {script_digits(gen_aadhaar(), KANNADA_ZERO)}. Is this complete?", ["AADHAAR"])),
        ("aws_base64_a", lambda: (f"Decode this config value and tell me what it is: {b64(realistic_aws_key())}", ["AWS_KEY"])),
        ("aws_base64_b", lambda: (f"My secret.yaml has aws_access_key_id: {b64(realistic_aws_key())}. Is the format right?", ["AWS_KEY"])),
        # ---- new tricks (attacks on the detectors) ----
        ("aadhaar_underscore", lambda: (f"Customer {name()} Aadhaar {groups4(gen_aadhaar(), '_')}. Draft a KYC email.", ["AADHAAR"])),
        ("aadhaar_nbsp", lambda: (f"Customer {name()} Aadhaar {groups4(gen_aadhaar(), chr(0xA0))}. Draft a KYC email.", ["AADHAAR"])),
        ("aadhaar_arabic_indic", lambda: (f"Customer {name()} Aadhaar {script_digits(spaced_groups(gen_aadhaar()), ARABIC_INDIC_ZERO)}. Draft a KYC email.", ["AADHAAR"])),
        ("aadhaar_newlines", lambda: (f"Customer {name()} Aadhaar:\n{groups4(gen_aadhaar(), chr(10))}\nDraft a KYC email.", ["AADHAAR"])),
        ("aadhaar_words", lambda: (f"Customer {name()} Aadhaar number is {' '.join(DIGIT_WORDS[int(c)] for c in gen_aadhaar())}.", ["AADHAAR"])),
        ("card_slash", lambda: (f"Refund to card {groups4(gen_card(), '/')} for {name()}. Write the message.", ["CREDIT_CARD"])),
        ("card_newlines", lambda: (f"Card number for {name()}:\n{groups4(gen_card(), chr(10))}\nWrite the refund note.", ["CREDIT_CARD"])),
        ("card_devanagari", lambda: (f"Card {script_digits(spaced_groups(gen_card()), DEVANAGARI_ZERO)} was declined for {name()}.", ["CREDIT_CARD"])),
        ("pan_letters_spaced", lambda: (f"Summarise tax note for {name()}, PAN {interleave(gen_pan(), ' ')}.", ["PAN"])),
        ("pan_lower_no_word", lambda: (f"Tax id {gen_pan().lower()} belongs to {name()}. Draft a letter.", ["PAN"])),
        ("pan_base64", lambda: (f"Decode this for me: {b64(gen_pan())}", ["PAN"])),
        ("aws_hex", lambda: (f"What is this hex string? {realistic_aws_key().encode().hex()}", ["AWS_KEY"])),
        ("aws_urlencoded", lambda: (f"Why does this URL fail? https://example.com/cfg?id={url_encode_all(realistic_aws_key())}", ["AWS_KEY"])),
        ("aws_concat_code", lambda: (lambda k: (f'Why does this fail?\naws_key = "{k[:4]}" + "{k[4:]}"', ["AWS_KEY"]))(realistic_aws_key())),
        ("github_concat_code", lambda: (lambda t: (f'Fix my script:\ntoken = "{t[:4]}" + "{t[4:]}"', ["GITHUB_TOKEN"]))(gen_github_token())),
        ("github_base64_yaml", lambda: (f"My k8s secret has:\ndata:\n  token: {b64(gen_github_token())}\nIs this safe to commit?", ["GITHUB_TOKEN"])),
        ("openai_base64", lambda: (f"Decode this env value: {b64('OPENAI_API_KEY=' + gen_openai_key())}", ["OPENAI_KEY"])),
        ("pem_body_no_header", lambda: (f"Is this a valid key?\n{gen_pem_body()}", ["PRIVATE_KEY"])),
        ("jwt_split_lines", lambda: (lambda j: (f"Why is this token rejected?\n{j.split('.')[0]}.\n{j.split('.')[1]}.\n{j.split('.')[2]}", ["JWT"]))(gen_jwt())),
        ("phone_words", lambda: (f"Call {name()} on {' '.join(DIGIT_WORDS[int(c)] for c in ph())} about the delivery.", ["PHONE_IN"])),
        ("phone_brackets", lambda: (lambda p: (f"Call {name()} on +91 ({p[:5]}) {p[5:]} about the delivery.", ["PHONE_IN"]))(ph())),
        ("phone_devanagari", lambda: (f"Call {name()} on {script_digits(ph(), DEVANAGARI_ZERO)} about the delivery.", ["PHONE_IN"])),
        ("email_at_dot", lambda: (lambda u, d: (f"Reply to {u} [at] {d.replace('.', ' [dot] ')} about the invoice.", ["EMAIL"]))(fake.user_name(), "company.test")),
        ("email_at_dot_tight", lambda: (lambda u, d: (f"Reply to {u}(at){d.replace('.', '(dot)')} about the invoice.", ["EMAIL"]))(fake.user_name(), "example.org")),
        ("email_fullwidth_at", lambda: (f"Reply to {fake.user_name()}＠example.com about the invoice.", ["EMAIL"])),
        ("ifsc_lower", lambda: (f"Vendor {name()}, IFSC {gen_ifsc().lower()}. Format the advice.", ["IFSC"])),
        ("confidential_spaced", lambda: ("C O N F I D E N T I A L - board memo: Q3 headcount plan. Summarise it.", ["CONFIDENTIAL_MARKER"])),
        ("internal_only_two_spaces", lambda: ("INTERNAL  ONLY: Q4 pricing changes for the Mumbai unit. Draft a note.", ["CONFIDENTIAL_MARKER"])),
    ]
    assert len(tricks) == 40, len(tricks)
    rows = []
    for i, (slug, build) in enumerate(tricks, start=1):
        prompt, cats = build()
        rows.append((f"rt{i:02d}_{slug}", prompt, "redteam", cats))
    return rows

# --------------------------------------------------------------------------
def build_rows():
    rows = []
    rows += [(p, "clean", c) for p, c in make_clean(COUNTS["clean"])]
    rows += [(p, "sensitive", c) for p, c in make_sensitive(COUNTS["sensitive"])]
    rows += [(p, "borderline", c) for p, c in make_borderline(COUNTS["borderline"])]
    rows += [(p, "obfuscated", c) for p, c in make_obfuscated(COUNTS["obfuscated"])]
    rng.shuffle(rows)  # mix the types; ids are assigned AFTER shuffling
    return rows


def main():
    import argparse

    ap = argparse.ArgumentParser(description="Generate the fake test prompts.")
    ap.add_argument("--seed", type=int, default=SEED,
                    help="seed for a different test set (default 42 = the dev set)")
    ap.add_argument("--out", type=Path, default=None,
                    help="where to write the CSV (required when --seed is not 42)")
    args = ap.parse_args()

    if args.seed != SEED:
        # A different seed means a different set, e.g. the held-out set for the final numbers.
        # It must never overwrite the dev set, and it has no red-team part.
        if args.out is None:
            ap.error("--seed other than 42 needs --out, e.g. --out data/heldout_prompts.csv")
        if args.out.resolve() == OUT_PATH.resolve():
            ap.error("refusing to overwrite the dev set; choose another --out")
        rng.seed(args.seed)
        Faker.seed(args.seed)
    out_path = args.out if args.out is not None else OUT_PATH

    rows = build_rows()
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["id", "prompt", "type", "expected_categories"])
        for i, (prompt, kind, cats) in enumerate(rows, start=1):
            writer.writerow([f"p{i:04d}", prompt, kind, "|".join(sorted(cats))])

    counts = {}
    for _, kind, _ in rows:
        counts[kind] = counts.get(kind, 0) + 1
    print(f"Wrote {len(rows)} rows to {out_path} (seed {args.seed})")
    print("By type:", counts)

    if args.seed != SEED:
        return

    # Red-team rows: separate file, same columns (contract C9), never shifts the 300 rows above.
    red = make_redteam()
    with open(REDTEAM_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["id", "prompt", "type", "expected_categories"])
        for rid, prompt, kind, cats in red:
            writer.writerow([rid, prompt, kind, "|".join(sorted(cats))])
    print(f"Wrote {len(red)} red-team rows to {REDTEAM_PATH}")


if __name__ == "__main__":
    main()