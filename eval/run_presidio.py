#!/usr/bin/env python3
"""Presidio baseline (Manishka, role C).

Runs Microsoft Presidio over data/synthetic_prompts.csv and writes predictions in
the same format as Sweethe's scan CLI (contract C9), so eval/evaluate.py can score it:

    python eval/run_presidio.py                                   # Presidio as it ships
    python eval/run_presidio.py --india --out data/predictions_presidio_india.jsonl

Two honest variants for the report:
  * default   : what a company gets from `AnalyzerEngine()` with no extra work.
                On your laptop this has NO Aadhaar / PAN / passport recognizer.
  * --india   : also switches on Presidio's own India recognizers, if the installed
                version has them (the script prints which ones it found).

Presidio does not detect API keys, source code or confidential markers. Zero recall
there is expected, not a flaw in the baseline: compare.py scopes the comparison so
you never claim a win on categories Presidio does not try to cover.

Presidio gets the raw prompt text. We do NOT normalize it first: that is our tool's job.
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# Presidio entity name -> our category (contract C2). Anything not listed is ignored
# (PERSON, LOCATION, DATE_TIME, URL ... are not in our 17 categories). Edit if you
# disagree with a mapping, and say so in the report.
ENTITY_MAP = {
    "CREDIT_CARD": "CREDIT_CARD",
    "EMAIL_ADDRESS": "EMAIL",
    "PHONE_NUMBER": "PHONE_IN",
    "IN_AADHAAR": "AADHAAR",
    "IN_PAN": "PAN",
    "IN_PASSPORT": "PASSPORT_IN",
    "US_BANK_NUMBER": "BANK_ACCOUNT",
    "IBAN_CODE": "BANK_ACCOUNT",
}

INDIA_RECOGNIZERS = ("InAadhaarRecognizer", "InPanRecognizer", "InPassportRecognizer")


def add_india_recognizers(analyzer):
    """Register Presidio's India recognizers if this version ships them."""
    added, missing = [], []
    try:
        from presidio_analyzer import predefined_recognizers as pr
    except ImportError:
        return added, list(INDIA_RECOGNIZERS)
    for name in INDIA_RECOGNIZERS:
        cls = getattr(pr, name, None)
        if cls is None:
            missing.append(name)
            continue
        analyzer.registry.add_recognizer(cls())
        added.append(name)
    return added, missing


def scan_text(analyzer, text, entities, min_score):
    """Return (sorted list of our categories, best score) for one prompt."""
    results = analyzer.analyze(text=text, language="en", entities=entities,
                               score_threshold=min_score)
    cats, best = set(), 0.0
    for r in results:
        cat = ENTITY_MAP.get(r.entity_type)
        if cat and r.score >= min_score:
            cats.add(cat)
            best = max(best, float(r.score))
    return sorted(cats), best


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", default=str(REPO / "data" / "synthetic_prompts.csv"))
    ap.add_argument("--out", default=str(REPO / "data" / "predictions_presidio.jsonl"))
    ap.add_argument("--min-score", type=float, default=0.4,
                    help="ignore Presidio findings below this confidence (default 0.4). "
                         "Report the value you used.")
    ap.add_argument("--india", action="store_true", help="also enable Presidio's India recognizers")
    args = ap.parse_args(argv)

    try:
        from presidio_analyzer import AnalyzerEngine
    except ImportError:
        sys.exit("presidio-analyzer is not installed in this environment. "
                 "Activate .venv and run: pip install presidio-analyzer spacy")

    analyzer = AnalyzerEngine()
    if args.india:
        added, missing = add_india_recognizers(analyzer)
        print(f"India recognizers added: {added or 'none'}")
        if missing:
            print(f"Not available in this Presidio version: {missing}")

    supported = set(analyzer.get_supported_entities())
    entities = sorted(e for e in ENTITY_MAP if e in supported)
    if not entities:
        sys.exit("None of the mapped Presidio entities are supported. Check the installation.")
    covered = sorted({ENTITY_MAP[e] for e in entities})
    print(f"Presidio will look for: {entities}")
    print(f"That covers {len(covered)} of our 17 categories: {covered}")

    with open(args.csv, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    analyzer.analyze(text="warm up", language="en", entities=entities)  # first call is slow; not timed

    found_rows = 0
    with open(args.out, "w", encoding="utf-8", newline="") as out:
        for r in rows:
            t0 = time.perf_counter()
            cats, score = scan_text(analyzer, r["prompt"], entities, args.min_score)
            ms = (time.perf_counter() - t0) * 1000.0
            found_rows += int(bool(cats))
            out.write(json.dumps({"id": r["id"], "categories": cats,
                                  "score": round(score, 3), "ms": round(ms, 3)}) + "\n")

    print(f"Scanned {len(rows)} prompts at min-score {args.min_score}; "
          f"{found_rows} had at least one finding.")
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
