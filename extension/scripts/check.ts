// Compares scan() results with the expected answers in a test CSV (contract C9 columns).
// Usage (from extension/):
//   npx tsx scripts/check.ts ../data/redteam_prompts.csv
//   npx tsx scripts/check.ts ../data/synthetic_prompts.csv --type clean
// Shows only the rows that are wrong: MISSED = expected but not found, EXTRA = found but not expected.

import { readFileSync } from "node:fs";
import { scan } from "../src/detectors/index";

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
const file = args.find((a) => !a.startsWith("--"));
const typeIndex = args.indexOf("--type");
const onlyType = typeIndex >= 0 ? args[typeIndex + 1] : null;

if (!file) {
  console.error("Usage: npx tsx scripts/check.ts <file.csv> [--type clean|sensitive|borderline|obfuscated|redteam]");
  process.exit(1);
}

let content = readFileSync(file, "utf8");
if (content.charCodeAt(0) === 0xfeff) content = content.slice(1); // remove BOM

const rows = parseCsv(content);
const header = rows[0];
const col = (name: string) => header.indexOf(name);
const ID = col("id"), PROMPT = col("prompt"), TYPE = col("type"), EXPECTED = col("expected_categories");

if (ID < 0 || PROMPT < 0 || EXPECTED < 0) {
  console.error("CSV needs columns: id, prompt, expected_categories (and optionally type)");
  process.exit(1);
}

let checked = 0;
let correct = 0;
const problems: string[] = [];

for (const row of rows.slice(1)) {
  if (row.length === 1 && row[0] === "") continue;
  const type = TYPE >= 0 ? row[TYPE] : "";
  if (onlyType && type !== onlyType) continue;

  const expected = (row[EXPECTED] ?? "").split("|").map((s) => s.trim()).filter(Boolean);
  const found = scan(row[PROMPT] ?? "").categories;
  const missed = expected.filter((c) => !found.includes(c));
  const extra = found.filter((c) => !expected.includes(c));

  checked++;
  if (missed.length === 0 && extra.length === 0) {
    correct++;
    continue;
  }

  const preview = (row[PROMPT] ?? "").replace(/\s+/g, " ").slice(0, 70);
  problems.push(
    `${row[ID]} [${type}]` +
    (missed.length ? `  MISSED: ${missed.join(", ")}` : "") +
    (extra.length ? `  EXTRA: ${extra.join(", ")}` : "") +
    `\n    "${preview}${(row[PROMPT] ?? "").length > 70 ? "…" : ""}"`
  );
}

console.log(problems.join("\n\n"));
console.log(`\n${correct} of ${checked} rows exactly right${onlyType ? ` (type = ${onlyType})` : ""}.`);