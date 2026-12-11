// Usage: npx tsx scripts/scan_cli.ts <prompts.csv> [--no-normalize]
// Prints one JSON line per row (contract C9).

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
        if (input[i + 1] === '"') { field += '"'; i++; } // "" means one quote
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
const file = args.find((a) => !a.startsWith("--"));

if (!file) {
  console.error("Usage: npx tsx scripts/scan_cli.ts <prompts.csv> [--no-normalize]");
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
  const result = scan(row[promptCol] ?? "", { normalize: useNormalize });
  console.log(JSON.stringify({
    id: row[idCol],
    categories: result.categories,
    score: result.score,
    ms: Math.round(result.ms * 100) / 100,
  }));
}