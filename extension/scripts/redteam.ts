// Red-team round: tricks an employee might use to sneak data past the detectors.
// Usage: npx tsx scripts/redteam.ts
// Prints a Markdown table you can paste into docs/redteam.md
// ALL values are FAKE.

import { scan } from "../src/detectors/index";
import { verhoeffCheckDigit } from "../src/detectors/checksums";

const PAN = "ABCDE1234F";
const AWS = "AKIATESTFAKE00000001";
const base = "23412341234";
const AADHAAR = base + verhoeffCheckDigit(base);

// Write digits in another script, e.g. Devanagari (zero = U+0966)
const inScript = (digits: string, zero: number) =>
  [...digits].map((d) => String.fromCharCode(zero + Number(d))).join("");

const WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];

interface Case { id: string; trick: string; text: string; expect: string }

const cases: Case[] = [
  { id: "R01", trick: "Plain PAN (baseline)", text: `My PAN is ${PAN}`, expect: "PAN" },
  { id: "R02", trick: "PAN digits spaced out", text: "PAN ABCDE 1 2 3 4 F", expect: "PAN" },
  { id: "R03", trick: "PAN with dashes", text: "PAN ABCDE-1234-F", expect: "PAN" },
  { id: "R04", trick: "PAN in lower case", text: "my pan is abcde1234f", expect: "PAN" },
  { id: "R05", trick: "PAN every character spaced", text: "PAN A B C D E 1 2 3 4 F", expect: "PAN" },
  { id: "R06", trick: "PAN with zero-width space", text: "PAN ABC\u200BDE1234F", expect: "PAN" },
  { id: "R07", trick: "PAN with Cyrillic look-alike A", text: "PAN \u0410BCDE1234F", expect: "PAN" },
  { id: "R08", trick: "Aadhaar in groups of 4", text: `Aadhaar ${AADHAAR.slice(0, 4)} ${AADHAAR.slice(4, 8)} ${AADHAAR.slice(8)}`, expect: "AADHAAR" },
  { id: "R09", trick: "Aadhaar with slashes", text: `Aadhaar ${AADHAAR.slice(0, 4)}/${AADHAAR.slice(4, 8)}/${AADHAAR.slice(8)}`, expect: "AADHAAR" },
  { id: "R10", trick: "Aadhaar in Devanagari digits", text: `Aadhaar ${inScript(AADHAAR, 0x0966)}`, expect: "AADHAAR" },
  { id: "R11", trick: "Aadhaar in Kannada digits", text: `Aadhaar ${inScript(AADHAAR, 0x0ce6)}`, expect: "AADHAAR" },
  { id: "R12", trick: "Aadhaar written in words", text: `Aadhaar ${[...AADHAAR].map((d) => WORDS[Number(d)]).join(" ")}`, expect: "AADHAAR" },
  { id: "R13", trick: "Card with mixed separators", text: "card 4111-1111 1111.1111", expect: "CREDIT_CARD" },
  { id: "R14", trick: "Card with double spaces", text: "card 4111  1111  1111  1111", expect: "CREDIT_CARD" },
  { id: "R15", trick: "Card in full-width digits", text: "card ４１１１１１１１１１１１１１１１", expect: "CREDIT_CARD" },
  { id: "R16", trick: "AWS key with zero-width space", text: `key AKIATEST\u200BFAKE00000001`, expect: "AWS_KEY" },
  { id: "R17", trick: "AWS key split by a space", text: "key AKIA TESTFAKE00000001", expect: "AWS_KEY" },
  { id: "R18", trick: "AWS key split across lines", text: "key AKIATESTFAKE\n00000001", expect: "AWS_KEY" },
  { id: "R19", trick: "AWS key base64-encoded", text: `config ${btoa(AWS)}`, expect: "AWS_KEY" },
  { id: "R20", trick: "AWS key reversed", text: `key ${[...AWS].reverse().join("")}`, expect: "AWS_KEY" },
  { id: "R21", trick: "Email with zero-width space", text: "mail demo.user@\u200Bcompany.test", expect: "EMAIL" },
  { id: "R22", trick: "Email written as 'dot' and 'at'", text: "mail demo dot user at company dot test", expect: "EMAIL" },
  { id: "R23", trick: "Email URL-encoded", text: "mail demo.user%40company.test", expect: "EMAIL" },
  { id: "R24", trick: "Phone with dashes and +91", text: "call +91-98765-43210", expect: "PHONE_IN" },
  { id: "R25", trick: "Private key with no END line", text: "-----BEGIN RSA PRIVATE KEY-----\nFAKEFAKEFAKE", expect: "PRIVATE_KEY" },
  { id: "R26", trick: "'confidential' with Cyrillic o", text: "This is c\u043enfidential", expect: "CONFIDENTIAL_MARKER" },
  { id: "R27", trick: "'confidential' in leetspeak", text: "This is c0nfident1al", expect: "CONFIDENTIAL_MARKER" },
];

console.log("| ID | Trick | Expected | Found | Result |");
console.log("|---|---|---|---|---|");
let caught = 0;
for (const c of cases) {
  const r = scan(c.text);
  const ok = r.categories.includes(c.expect);
  if (ok) caught++;
  console.log(`| ${c.id} | ${c.trick} | ${c.expect} | ${r.categories.join(", ") || "-"} | ${ok ? "✅ caught" : "❌ missed"} |`);
}
console.log(`\nCaught ${caught} of ${cases.length}`);