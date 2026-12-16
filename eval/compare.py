#!/usr/bin/env python3
"""Our tool vs Presidio vs Gitleaks (Manishka, role C).

Builds results/comparison.md from the prediction files. It reuses evaluate.py, so the
numbers match your other tables exactly.

    python eval/compare.py

Each baseline is judged only on what it is built to find:
    Presidio -> the 8 PII categories      Gitleaks -> the 7 secret categories
SOURCE_CODE and CONFIDENTIAL_MARKER are covered by neither, so they are listed as
"ours only" with no comparison. Never claim a win on a category a baseline does not try to detect.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate as ev  # noqa: E402

REPO = Path(__file__).resolve().parent.parent

PII = ["AADHAAR", "PAN", "CREDIT_CARD", "EMAIL", "PHONE_IN", "IFSC", "BANK_ACCOUNT", "PASSPORT_IN"]
SECRETS = ["AWS_KEY", "GOOGLE_API_KEY", "OPENAI_KEY", "GITHUB_TOKEN", "JWT", "PRIVATE_KEY",
           "HIGH_ENTROPY_SECRET"]
OURS_ONLY = ["SOURCE_CODE", "CONFIDENTIAL_MARKER"]


def pct(x):
    return f"{100 * x:.1f}%"


def scoped(rows, preds, scope):
    """Precision/recall/F1 over only the categories in `scope`, plus the clean false-alarm rate."""
    res = ev.evaluate(rows, preds)
    tp = sum(res["per_category"][c]["tp"] for c in scope)
    fp = sum(res["per_category"][c]["fp"] for c in scope)
    fn = sum(res["per_category"][c]["fn"] for c in scope)
    m = ev.prf(tp, fp, fn)
    clean = [r for r in rows if r["type"] == "clean"]
    s = set(scope)
    alarms = sum(1 for r in clean if preds.get(r["id"], {"categories": set()})["categories"] & s)
    m["fp100"] = 100.0 * ev.safe_div(alarms, len(clean))
    m["per_category"] = {c: res["per_category"][c] for c in scope}
    return m


def table(rows, tools, scope, title):
    results = [(name, scoped(rows, preds, scope)) for name, preds in tools]
    out = [f"## {title}", "",
           "| Tool | Precision | Recall | F1 | False alarms / 100 clean prompts |", "|---|---|---|---|---|"]
    for name, m in results:
        out.append(f"| {name} | {pct(m['precision'])} | {pct(m['recall'])} | {pct(m['f1'])} | {m['fp100']:.1f} |")
    out += ["", "Per category (recall / precision):", "",
            "| Category | " + " | ".join(n for n, _ in results) + " |",
            "|---|" + "---|" * len(results)]
    for c in scope:
        cells = []
        for _, m in results:
            pc = m["per_category"][c]
            cells.append(f"{pct(pc['recall'])} / {pct(pc['precision'])}")
        out.append(f"| {c} | " + " | ".join(cells) + " |")
    out.append("")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", default=str(REPO / "data" / "synthetic_prompts.csv"))
    ap.add_argument("--ours", default=str(REPO / "data" / "predictions.jsonl"))
    ap.add_argument("--presidio", default=str(REPO / "data" / "predictions_presidio.jsonl"))
    ap.add_argument("--presidio-india", default=str(REPO / "data" / "predictions_presidio_india.jsonl"))
    ap.add_argument("--gitleaks", default=str(REPO / "data" / "predictions_gitleaks.jsonl"))
    ap.add_argument("--out", default=str(REPO / "results" / "comparison.md"))
    args = ap.parse_args(argv)

    rows = ev.load_labels(Path(args.csv))
    def maybe(label, path):
        p = Path(path)
        if p.exists():
            return (label, ev.load_predictions(p))
        print(f"skipping {label}: {p} not found")
        return None

    ours = maybe("Our tool", args.ours)
    if ours is None:
        sys.exit("Need our own predictions first (data/predictions.jsonl).")
    pres = maybe("Presidio (as shipped)", args.presidio)
    pres_in = maybe("Presidio + India recognizers", args.presidio_india)
    gl = maybe("Gitleaks", args.gitleaks)

    n_clean = sum(1 for r in rows if r["type"] == "clean")
    md = ["# Comparison with existing tools", "",
          f"Same {len(rows)} synthetic prompts for every tool ({n_clean} clean prompts). "
          "Each baseline is scored only on the categories it is designed to find.", ""]
    pii_tools = [ours] + [t for t in (pres, pres_in) if t]
    if len(pii_tools) > 1:
        md += table(rows, pii_tools, PII, "Personal data (Presidio's job)")
    sec_tools = [ours] + ([gl] if gl else [])
    if len(sec_tools) > 1:
        md += table(rows, sec_tools, SECRETS, "Secrets (Gitleaks' job)")

    md += ["## Categories no baseline covers", "",
           "Source code and confidential markers are not detected by Presidio or Gitleaks, so there is "
           "nothing to compare. Our own numbers for them:", "",
           "| Category | Our recall | Our precision |", "|---|---|---|"]
    mine = ev.evaluate(rows, ours[1])["per_category"]
    for c in OURS_ONLY:
        md.append(f"| {c} | {pct(mine[c]['recall'])} | {pct(mine[c]['precision'])} |")

    md += ["", "## How to read this fairly", "",
           "- Presidio ran on raw text with a minimum confidence score (see the value used in run_presidio.py). "
           "Out of the box it has no Aadhaar, PAN or passport recognizer, so low recall there is a missing "
           "feature, not a bug. The India row shows what it does once those are switched on.",
           "- Presidio entity names were mapped to our categories by hand (ENTITY_MAP in run_presidio.py). "
           "BANK_ACCOUNT uses US_BANK_NUMBER and IBAN_CODE, which is a loose match for Indian account numbers.",
           "- Gitleaks ran with its default rules only, one file per prompt.",
           "- Our fake keys only copy the shape of real ones. If a baseline scores 0% on a key type, check "
           "whether the generated key matches that tool's pattern before concluding it is weak.",
           "- Our detector was tuned on these same 300 prompts (Day 9); Presidio and Gitleaks were not. "
           "Read the 'Our tool' columns as after-tuning numbers, not as a fair head-to-head. For an honest "
           "number use the held-out set (docs/evaluation.md).",
           "- Synthetic data, 300 prompts: treat small differences as noise.", ""]
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text("\n".join(md), encoding="utf-8")
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())