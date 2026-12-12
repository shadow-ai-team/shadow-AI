#!/usr/bin/env python3
"""Evaluation harness (Manishka, role C).

Joins the labelled test set with a predictions file (from Sweethe's scan CLI,
from Presidio, or from Gitleaks) and turns them into numbers.

    python eval/evaluate.py
    python eval/evaluate.py --pred data/predictions_presidio.jsonl --name presidio --out results/presidio

Inputs (contract C9):
    data/synthetic_prompts.csv    id, prompt, type, expected_categories ("PAN|AWS_KEY")
    data/predictions.jsonl        {"id": "p0001", "categories": ["PAN"], "score": 0.6, "ms": 1.8}

Outputs (in --out, default results/):
    metrics.csv   one row per category + an OVERALL row
    metrics.md    the same as a markdown table, plus headline numbers
    misses.md     top false negatives and false positives (give this to Sweethe)

Definitions
    TP  category was expected AND predicted      (a real catch)
    FP  category was predicted but NOT expected  (a false alarm)
    FN  category was expected but NOT predicted  (a miss)
    precision = TP / (TP + FP)   of what we flagged, how much was truly sensitive
    recall    = TP / (TP + FN)   of all sensitive items, how much we caught
    F1        = 2 * precision * recall / (precision + recall)
    False-positive rate per 100 clean prompts =
        100 * (clean prompts where ANY category was predicted) / (number of clean prompts)
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

# Contract C2. Anything predicted outside this list is reported separately.
CATEGORIES = [
    "AADHAAR", "PAN", "CREDIT_CARD", "EMAIL", "PHONE_IN", "IFSC",
    "BANK_ACCOUNT", "PASSPORT_IN",
    "AWS_KEY", "GOOGLE_API_KEY", "OPENAI_KEY", "GITHUB_TOKEN", "JWT",
    "PRIVATE_KEY", "HIGH_ENTROPY_SECRET",
    "SOURCE_CODE", "CONFIDENTIAL_MARKER",
]

REPO = Path(__file__).resolve().parent.parent


def split_cats(text: str) -> set:
    return {c for c in (text or "").split("|") if c}


def load_labels(path: Path) -> list:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["expected"] = split_cats(r["expected_categories"])
    return rows


def load_predictions(path: Path) -> dict:
    preds = {}
    # Windows PowerShell's ">" often saves UTF-16 (or UTF-8 with a BOM). Accept all three.
    raw = Path(path).read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16")
    else:
        text = raw.decode("utf-8-sig")
    for line_no, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as e:
            sys.exit(f"{path}: line {line_no} is not valid JSON ({e}). "
                     "Did the scan CLI print anything besides JSON lines?")
        preds[obj["id"]] = {
            "categories": set(obj.get("categories", [])),
            "score": obj.get("score"),
            "ms": obj.get("ms"),
        }
    return preds


def safe_div(a: float, b: float) -> float:
    return a / b if b else 0.0


def prf(tp: int, fp: int, fn: int) -> dict:
    p, r = safe_div(tp, tp + fp), safe_div(tp, tp + fn)
    return {"tp": tp, "fp": fp, "fn": fn, "precision": p, "recall": r,
            "f1": safe_div(2 * p * r, p + r)}


def evaluate(rows: list, preds: dict) -> dict:
    """Return a dict with everything the report needs."""
    missing = [r["id"] for r in rows if r["id"] not in preds]
    extra = [i for i in preds if i not in {r["id"] for r in rows}]

    counts = {c: {"tp": 0, "fp": 0, "fn": 0} for c in CATEGORIES}
    unknown_predicted = {}
    fn_rows, fp_rows = [], []
    by_type = {}
    clean_alarms = clean_total = 0
    border_alarms = border_total = 0
    latencies = []

    for r in rows:
        pred = preds.get(r["id"], {"categories": set(), "score": None, "ms": None})
        expected, got = r["expected"], pred["categories"]

        for c in got - set(CATEGORIES):
            unknown_predicted[c] = unknown_predicted.get(c, 0) + 1
        for c in CATEGORIES:
            if c in expected and c in got:
                counts[c]["tp"] += 1
            elif c in got and c not in expected:
                counts[c]["fp"] += 1
            elif c in expected and c not in got:
                counts[c]["fn"] += 1

        missed = sorted(expected - got)
        false_alarm = sorted((got & set(CATEGORIES)) - expected)
        if missed:
            fn_rows.append({"id": r["id"], "type": r["type"], "missed": missed,
                            "expected": sorted(expected), "got": sorted(got), "prompt": r["prompt"]})
        if false_alarm:
            fp_rows.append({"id": r["id"], "type": r["type"], "false_alarm": false_alarm,
                            "expected": sorted(expected), "got": sorted(got), "prompt": r["prompt"]})

        # recall by prompt type (sensitive / obfuscated / redteam): did we catch all expected?
        if expected:
            t = by_type.setdefault(r["type"], {"items": 0, "caught": 0, "rows": 0, "rows_ok": 0})
            t["items"] += len(expected)
            t["caught"] += len(expected & got)
            t["rows"] += 1
            t["rows_ok"] += int(expected <= got)

        if r["type"] == "clean":
            clean_total += 1
            clean_alarms += int(bool(got))
        if r["type"] == "borderline":
            border_total += 1
            border_alarms += int(bool(got))
        if pred["ms"] is not None:
            latencies.append(float(pred["ms"]))

    per_cat = {c: prf(**counts[c]) for c in CATEGORIES}
    tp = sum(v["tp"] for v in counts.values())
    fp = sum(v["fp"] for v in counts.values())
    fn = sum(v["fn"] for v in counts.values())
    overall = prf(tp, fp, fn)
    macro_f1 = float(np.mean([v["f1"] for k, v in per_cat.items()
                              if counts[k]["tp"] + counts[k]["fn"] > 0] or [0.0]))

    return {
        "per_category": per_cat,
        "overall_micro": overall,
        "macro_f1": macro_f1,
        "fp_per_100_clean": 100.0 * safe_div(clean_alarms, clean_total),
        "fp_per_100_borderline": 100.0 * safe_div(border_alarms, border_total),
        "clean_total": clean_total,
        "borderline_total": border_total,
        "p50_ms": float(np.percentile(latencies, 50)) if latencies else None,
        "p95_ms": float(np.percentile(latencies, 95)) if latencies else None,
        "by_type": by_type,
        "missing_predictions": missing,
        "extra_predictions": extra,
        "unknown_predicted": unknown_predicted,
        "fn_rows": fn_rows,
        "fp_rows": fp_rows,
    }


def pct(x) -> str:
    return f"{100 * x:.1f}%"


def fmt_ms(x) -> str:
    return "n/a" if x is None else f"{x:.2f} ms"


def write_outputs(result: dict, out_dir: Path, name: str, top: int = 10) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    # metrics.csv
    with open(out_dir / "metrics.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["category", "tp", "fp", "fn", "precision", "recall", "f1"])
        for c in CATEGORIES:
            m = result["per_category"][c]
            w.writerow([c, m["tp"], m["fp"], m["fn"],
                        f"{m['precision']:.4f}", f"{m['recall']:.4f}", f"{m['f1']:.4f}"])
        o = result["overall_micro"]
        w.writerow(["OVERALL", o["tp"], o["fp"], o["fn"],
                    f"{o['precision']:.4f}", f"{o['recall']:.4f}", f"{o['f1']:.4f}"])

    # metrics.md
    o = result["overall_micro"]
    lines = [f"# Evaluation: {name}", "",
             "## Headline numbers", "",
             f"- Overall precision: **{pct(o['precision'])}**, recall: **{pct(o['recall'])}**, "
             f"F1: **{pct(o['f1'])}** (micro-averaged over all categories)",
             f"- Macro F1 (average over categories that appear in the test set): **{pct(result['macro_f1'])}**",
             f"- False positives per 100 clean prompts: **{result['fp_per_100_clean']:.1f}** "
             f"(over {result['clean_total']} clean prompts)",
             f"- False positives per 100 borderline prompts: **{result['fp_per_100_borderline']:.1f}** "
             f"(over {result['borderline_total']} borderline prompts)",
             f"- Scan time: p50 **{fmt_ms(result['p50_ms'])}**, p95 **{fmt_ms(result['p95_ms'])}**", ""]
    if result["missing_predictions"]:
        lines += [f"> WARNING: {len(result['missing_predictions'])} prompts had no prediction "
                  "and were counted as 'nothing found'.", ""]
    if result["unknown_predicted"]:
        lines += [f"> NOTE: categories outside contract C2 were predicted and ignored: "
                  f"{result['unknown_predicted']}", ""]
    lines += ["## Per category", "",
              "| Category | TP | FP | FN | Precision | Recall | F1 |",
              "|---|---|---|---|---|---|---|"]
    for c in CATEGORIES:
        m = result["per_category"][c]
        lines.append(f"| {c} | {m['tp']} | {m['fp']} | {m['fn']} | "
                     f"{pct(m['precision'])} | {pct(m['recall'])} | {pct(m['f1'])} |")
    lines.append(f"| **OVERALL** | {o['tp']} | {o['fp']} | {o['fn']} | "
                 f"{pct(o['precision'])} | {pct(o['recall'])} | {pct(o['f1'])} |")
    if result["by_type"]:
        lines += ["", "## Recall by prompt type", "",
                  "| Type | Items caught | Recall (items) | Rows fully caught |",
                  "|---|---|---|---|"]
        for t, v in sorted(result["by_type"].items()):
            lines.append(f"| {t} | {v['caught']}/{v['items']} | "
                         f"{pct(safe_div(v['caught'], v['items']))} | {v['rows_ok']}/{v['rows']} |")
    (out_dir / "metrics.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # misses.md: the list you hand to Sweethe (Day 5, step 3)
    def clip(s: str, n: int = 110) -> str:
        s = s.replace("\n", " \\n ")
        return s if len(s) <= n else s[:n] + "..."

    ml = [f"# Misses for {name}", "",
          "Fill in the last column by hand: a one-line guess at the cause.", "",
          f"## Top {top} false negatives (expected but not found)", "",
          "| Row | Type | Missed | Prompt (clipped) | Likely cause |", "|---|---|---|---|---|"]
    for r in result["fn_rows"][:top]:
        ml.append(f"| {r['id']} | {r['type']} | {', '.join(r['missed'])} | {clip(r['prompt'])} |  |")
    ml += ["", f"## Top {top} false positives (found but not expected)", "",
           "| Row | Type | False alarm | Prompt (clipped) | Likely cause |", "|---|---|---|---|---|"]
    for r in result["fp_rows"][:top]:
        ml.append(f"| {r['id']} | {r['type']} | {', '.join(r['false_alarm'])} | {clip(r['prompt'])} |  |")
    ml += ["", f"Total rows with at least one miss: {len(result['fn_rows'])}. "
               f"Total rows with at least one false alarm: {len(result['fp_rows'])}."]
    (out_dir / "misses.md").write_text("\n".join(ml) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", default=str(REPO / "data" / "synthetic_prompts.csv"))
    ap.add_argument("--pred", default=str(REPO / "data" / "predictions.jsonl"))
    ap.add_argument("--out", default=str(REPO / "results"))
    ap.add_argument("--name", default="our tool")
    ap.add_argument("--top", type=int, default=10)
    args = ap.parse_args(argv)

    rows = load_labels(Path(args.csv))
    preds = load_predictions(Path(args.pred))
    result = evaluate(rows, preds)
    write_outputs(result, Path(args.out), args.name, args.top)

    o = result["overall_micro"]
    print(f"{args.name}: precision {pct(o['precision'])}, recall {pct(o['recall'])}, F1 {pct(o['f1'])}, "
          f"FP/100 clean {result['fp_per_100_clean']:.1f}, p50 {fmt_ms(result['p50_ms'])}, p95 {fmt_ms(result['p95_ms'])}")
    if result["missing_predictions"]:
        print(f"WARNING: {len(result['missing_predictions'])} rows have no prediction.", file=sys.stderr)
    print(f"Wrote metrics.csv, metrics.md, misses.md to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
