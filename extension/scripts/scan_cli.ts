// Usage:
//   npx tsx scripts/scan_cli.ts <prompts.csv> [--no-normalize] [--redact | --redact-policy]
// Prints one JSON line per row (contract C9): {"id","categories","score","ms"}
//   --redact         also adds "redacted": every detected VALUE replaced ([PAN_1], [AWS_KEY_1], ...).
//                    SOURCE_CODE and CONFIDENTIAL_MARKER describe the text rather than being values,
//                    so they are left in place.
//   --redact-policy  also adds "redacted": only categories the default policy redacts or blocks
//                    (exactly what "Redact and send" does in the extension)

import { readFileSync } from "node:fs";
import { scan } from "../src/detectors/index";
import { redactText } from "../src/content/redact";
import { redactsCategory, type Policy } from "../src/policy/index";
import policyFile from "../config/policy.json";

const policy = policyFile as unknown as Policy;

// Categories that describe the text, not a value inside it
const NOT_VALUES = new Set(["SOURCE_CODE", "CONFIDENTIAL_MARKER"]);

// Small CSV reader: handles commas, quotes and new lines inside quotes
function parseCsv(input: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let field = "";
  let inQuotes = false;

  for (let i = 0; i < input.length; i++) {
    const c = input[i];
    if (inQuotes) {
      if (c === '"') {
        if (input[i + 1] === '"') { field += '"'; i++; }
        else inQuotes = false;
      } else field += c;
    } else if (c === '"') inQuotes = true;
    else if (c === ",") { row.push(field); field = ""; }
    else if (c === "\n") { row.push(field); rows.push(row); row = []; field = ""; }
    else if (c !== "\r") field += c;
  }
  if (field !== "" || row.length > 0) { row.push(field); rows.push(row); }
  return rows;
}

const args = process.argv.slice(2);
const useNormalize = !args.includes("--no-normalize");
const redactAll = args.includes("--redact");
const redactPolicy = args.includes("--redact-policy");
const file = args.find((a) => !a.startsWith("--"));

if (!file) {
  console.error("Usage: npx tsx scripts/scan_cli.ts <prompts.csv> [--no-normalize] [--redact | --redact-policy]");
  process.exit(1);
}
if (redactAll && redactPolicy) {
  console.error("Use either --redact or --redact-policy, not both.");
  process.exit(1);
}

let content = readFileSync(file, "utf8");
if (content.charCodeAt(0) === 0xfeff) content = content.slice(1); // remove BOM if present

const rows = parseCsv(content);
const header = rows[0];
const idCol = header.indexOf("id");
const promptCol = header.indexOf("prompt");

if (idCol === -1 || promptCol === -1) {
  console.error("CSV must have 'id' and 'prompt' columns (contract C9).");
  process.exit(1);
}

for (const row of rows.slice(1)) {
  if (row.length === 1 && row[0] === "") continue; // skip empty lines
  const prompt = row[promptCol] ?? "";
  const result = scan(prompt, { normalize: useNormalize });

  const line: Record<string, unknown> = {
    id: row[idCol],
    categories: result.categories,
    score: result.score,
    ms: Math.round(result.ms * 100) / 100,
  };

  if (redactAll || redactPolicy) {
    const shouldRedact = redactAll
      ? (category: string) => !NOT_VALUES.has(category)
      : (category: string) => redactsCategory(category, "approved", policy);
    line.redacted = redactText(prompt, result.matches, shouldRedact).text;
  }

  console.log(JSON.stringify(line));
}