"""Cloud AI-agent scan vs the planted answers (brief 6.4).

    python eval/cloud_eval.py          # writes results/cloud_eval.json

Runs the same scan as `python -m cloud.scan --mode fixtures` and compares every finding code
for every agent with data/cloud_fixtures/expected_findings.json.
  precision = found and expected / everything found     (no false alarms)
  recall    = found and expected / everything expected  (nothing missed)
IMPORTANT: this is measured on PLANTED fixtures (fake agents we built the answers for), so 100%
shows the rules work as designed, not that they will catch everything in a real cloud account.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from cloud.scan import run                                   # noqa: E402


def main():
    expected = json.loads((ROOT / "data" / "cloud_fixtures" / "expected_findings.json").read_text(encoding="utf-8"))
    found = {r.id: sorted(f.code for f in r.findings) for r in run("fixtures")}
    tp = fp = fn = 0
    wrong = []
    for agent in sorted(set(expected) | set(found)):
        e, f = set(expected.get(agent, [])), set(found.get(agent, []))
        tp += len(e & f); fp += len(f - e); fn += len(e - f)
        if e != f:
            wrong.append({"agent": agent, "missed": sorted(e - f), "extra": sorted(f - e)})
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    out = {"agents_scanned": len(found), "findings_expected": tp + fn, "true_positives": tp,
           "false_positives": fp, "false_negatives": fn,
           "precision_pct": round(100 * precision, 1), "recall_pct": round(100 * recall, 1),
           "disagreements": wrong,
           "note": "Measured on planted fixtures, not a real cloud account."}
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "cloud_eval.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
