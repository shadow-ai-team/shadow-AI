#!/usr/bin/env python3
"""Run the whole evaluation in one go (Manishka, role C).

From the repo root:   python eval/run_all.py

It does, in this order:
  1. runs Sweethe's scan CLI on the 300 development rows (normalizer ON)
  2. runs it again with --no-normalize
  3. runs it on the 40 red-team rows
  4. runs the red-team rows again with --no-normalize
  5. runs evaluate.py on each result

Outputs (these are the files to send to the team):
  results/metrics.md, results/misses.md            development set, normalizer on
  results/no_normalizer/                           development set, --no-normalize
  results/redteam/                                 red-team rows
  results/redteam_no_normalizer/                   red-team rows, --no-normalize

The scan output is written by Python as UTF-8, so the PowerShell '>' problem
(UTF-16 files) cannot happen here.
Use whatever detector code is currently checked out in extension/ (so switch to
the branch you want to test BEFORE running this).
"""
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
EXT = REPO / "extension"
DATA = REPO / "data"

DEV_CSV = DATA / "synthetic_prompts.csv"
RED_CSV = DATA / "redteam_prompts.csv"

# (name shown in the reports, csv, extra scan flags, prediction file, results folder)
RUNS = [
    ("Dev set (normalizer on)", DEV_CSV, [], DATA / "predictions.jsonl", REPO / "results"),
    ("Dev set (--no-normalize)", DEV_CSV, ["--no-normalize"],
     DATA / "predictions_no_normalizer.jsonl", REPO / "results" / "no_normalizer"),
    ("Red team", RED_CSV, [], DATA / "predictions_redteam.jsonl", REPO / "results" / "redteam"),
    ("Red team (--no-normalize)", RED_CSV, ["--no-normalize"],
     DATA / "predictions_redteam_no_normalizer.jsonl", REPO / "results" / "redteam_no_normalizer"),
]


def die(msg: str):
    print("\nSTOPPED: " + msg)
    sys.exit(1)


def count_rows(csv_path: Path) -> int:
    import csv
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        return sum(1 for _ in csv.DictReader(f))


HELDOUT_CSV = DATA / "heldout_prompts.csv"
HELDOUT_RESULTS = DATA / "heldout_results"  # git-ignored on purpose: Sweethe must not tune on it


def main():
    import argparse
    ap = argparse.ArgumentParser(description="Run the evaluation.")
    ap.add_argument("--heldout", nargs="?", const=str(HELDOUT_CSV), default=None, metavar="CSV",
                    help="score ONLY the held-out set (default data/heldout_prompts.csv); "
                         "results go to data/heldout_results/, which git ignores")
    args = ap.parse_args()

    runs = RUNS
    if args.heldout:
        held = Path(args.heldout)
        if not held.exists():
            die(f"{held} is missing. Make it with:  python data/generate_prompts.py "
                "--seed <your private number> --out data/heldout_prompts.csv")
        runs = [("Held-out set", held, [], DATA / "predictions_heldout.jsonl", HELDOUT_RESULTS)]
        needed = ()
    else:
        needed = (DEV_CSV, RED_CSV)
    for p in needed:
        if not p.exists():
            die(f"{p.name} is missing. Run:  python data/generate_prompts.py")
    if not (EXT / "node_modules").exists():
        die("extension/node_modules is missing. Run:  cd extension  then  npm install")
    npx = shutil.which("npx")
    if not npx:
        die("npx was not found. Install Node.js and restart VS Code.")

    summary = []
    for name, csv_path, flags, pred, out_dir in runs:
        print(f"\n=== {name} ===")
        cmd = [npx, "tsx", "scripts/scan_cli.ts", str(csv_path)] + flags
        res = subprocess.run(cmd, cwd=EXT, capture_output=True)
        if res.returncode != 0:
            die(f"the scan CLI failed on {csv_path.name}:\n" + res.stderr.decode("utf-8", "replace"))
        pred.write_bytes(res.stdout)  # raw bytes: the CLI prints UTF-8
        lines = len([l for l in res.stdout.decode("utf-8").splitlines() if l.strip()])
        want = count_rows(csv_path)
        if lines != want:
            die(f"the scan wrote {lines} lines but {csv_path.name} has {want} rows.")
        print(f"scanned {lines} rows -> {pred.relative_to(REPO)}")

        out_dir.mkdir(parents=True, exist_ok=True)
        ev = subprocess.run(
            [sys.executable, str(REPO / "eval" / "evaluate.py"), "--csv", str(csv_path),
             "--pred", str(pred), "--out", str(out_dir), "--name", name, "--top", "20"],
            capture_output=True, text=True, encoding="utf-8")
        if ev.returncode != 0:
            die("evaluate.py failed:\n" + ev.stdout + ev.stderr)
        headline = [l for l in ev.stdout.splitlines() if "precision" in l][:1]
        summary.append(headline[0] if headline else f"{name}: (no headline found)")
        print(summary[-1])
        print(f"reports -> {out_dir.relative_to(REPO)}{chr(92) if sys.platform == 'win32' else '/'}")

    print("\n================ SUMMARY ================")
    for line in summary:
        print(line)
    if args.heldout:
        print("\nHeld-out results are in data/heldout_results/ (not tracked by git).")
        print("Report them once. Do not send the misses list to Sweethe to tune on.")


if __name__ == "__main__":
    main()