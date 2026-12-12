#!/usr/bin/env python3
"""Gitleaks baseline (Manishka, role C).

Gitleaks scans files, not strings, so this writes each prompt to its own small file,
runs Gitleaks ONCE over the folder, then maps every finding back to its prompt id.
Output is in the scan-CLI format (contract C9), so eval/evaluate.py can score it:

    python eval/run_gitleaks.py
    python eval/evaluate.py --pred data/predictions_gitleaks.jsonl --out results/gitleaks --name "Gitleaks"

Notes
  * Default Gitleaks rules only. No custom config, so nobody can say we tuned it badly.
  * Gitleaks finds secrets only. It has no PII, so compare.py scopes it to our 7 secret
    categories.
  * "ms" is null: one batch run over 300 files says nothing about per-prompt latency.
  * The fake prompts contain fake keys. The temporary folder is deleted at the end; it is
    also listed in .gitignore so a crash can never put it in a commit.
"""
import argparse
import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TMP_DIR = REPO / "data" / "_gitleaks_tmp"
REPORT = REPO / "data" / "_gitleaks_report.json"  # must live OUTSIDE the scanned folder

# Gitleaks rule id -> our category (contract C2). Unmapped ids are printed so you can add them.
RULE_MAP = {
    "aws-access-token": "AWS_KEY",
    "gcp-api-key": "GOOGLE_API_KEY",
    "openai-api-key": "OPENAI_KEY",
    "github-pat": "GITHUB_TOKEN",
    "github-fine-grained-pat": "GITHUB_TOKEN",
    "github-oauth": "GITHUB_TOKEN",
    "github-app-token": "GITHUB_TOKEN",
    "github-refresh-token": "GITHUB_TOKEN",
    "jwt": "JWT",
    "jwt-base64": "JWT",
    "private-key": "PRIVATE_KEY",
    "generic-api-key": "HIGH_ENTROPY_SECRET",
}


def rule_to_category(rule_id):
    r = (rule_id or "").lower()
    if r in RULE_MAP:
        return RULE_MAP[r]
    if r.startswith("aws"):
        return "AWS_KEY"
    if r.startswith("github-"):
        return "GITHUB_TOKEN"
    if r.startswith("openai"):
        return "OPENAI_KEY"
    if r.startswith("jwt"):
        return "JWT"
    return None


def run_gitleaks(exe, scan_dir, report_path):
    common = ["-f", "json", "-r", str(report_path), "--exit-code", "0", "--no-banner"]
    cmd = [exe, "dir", str(scan_dir)] + common
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    text = (proc.stderr + proc.stdout).lower()
    if proc.returncode != 0 and "unknown command" in text:  # older Gitleaks (before 8.19)
        cmd = [exe, "detect", "--no-git", "--source", str(scan_dir)] + common
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return cmd, proc


def parse_report(path):
    p = Path(path)
    if not p.exists() or p.stat().st_size == 0:
        return []
    data = json.loads(p.read_text(encoding="utf-8-sig") or "[]")
    return data or []


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", default=str(REPO / "data" / "synthetic_prompts.csv"))
    ap.add_argument("--out", default=str(REPO / "data" / "predictions_gitleaks.jsonl"))
    ap.add_argument("--gitleaks", default="gitleaks", help="path to the gitleaks program")
    ap.add_argument("--keep", action="store_true", help="keep the temporary files for debugging")
    args = ap.parse_args(argv)

    exe = shutil.which(args.gitleaks) or (args.gitleaks if Path(args.gitleaks).exists() else None)
    if not exe:
        sys.exit("Cannot find gitleaks. Close and reopen VS Code, or pass --gitleaks C:\\path\\to\\gitleaks.exe")

    with open(args.csv, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    if TMP_DIR.exists():
        shutil.rmtree(TMP_DIR)
    TMP_DIR.mkdir(parents=True)
    REPORT.unlink(missing_ok=True)

    try:
        for r in rows:
            with open(TMP_DIR / f"{r['id']}.txt", "w", encoding="utf-8", newline="") as fh:
                fh.write(r["prompt"])
        cmd, proc = run_gitleaks(exe, TMP_DIR, REPORT)
        if proc.returncode != 0:
            tail = (proc.stderr or proc.stdout or "").strip()[-1500:]
            sys.exit(f"Gitleaks failed (exit {proc.returncode}) running:\n  {' '.join(cmd)}\n{tail}")
        findings = parse_report(REPORT)
    finally:
        if not args.keep:
            shutil.rmtree(TMP_DIR, ignore_errors=True)
            REPORT.unlink(missing_ok=True)

    by_id, unmapped = {}, {}
    for fnd in findings:
        pid = Path(fnd.get("File", "")).stem
        cat = rule_to_category(fnd.get("RuleID"))
        if cat is None:
            unmapped[fnd.get("RuleID")] = unmapped.get(fnd.get("RuleID"), 0) + 1
            continue
        by_id.setdefault(pid, set()).add(cat)

    with open(args.out, "w", encoding="utf-8", newline="") as out:
        for r in rows:
            cats = sorted(by_id.get(r["id"], set()))
            out.write(json.dumps({"id": r["id"], "categories": cats,
                                  "score": 1.0 if cats else 0.0, "ms": None}) + "\n")

    print(f"Gitleaks ran: {' '.join(cmd[:2])} ... ({len(findings)} raw findings)")
    print(f"{len(by_id)} of {len(rows)} prompts had at least one mapped finding.")
    if unmapped:
        print(f"Findings with rule ids not mapped to our categories (ignored): {unmapped}")
        print("If any of these should count, add them to RULE_MAP at the top of this file.")
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
