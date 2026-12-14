"""Run with:  pytest eval/test_evaluate.py -q
Tiny hand-made dataset, so every expected number can be checked by hand."""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate as ev  # noqa: E402

ROWS = [  # id, type, expected
    ("p1", "sensitive", "PAN"),
    ("p2", "sensitive", "PAN|AWS_KEY"),
    ("p3", "sensitive", "EMAIL"),
    ("p4", "clean", ""),
    ("p5", "clean", ""),
    ("p6", "obfuscated", "AADHAAR"),
]
PREDS = {  # id -> (categories, ms)
    "p1": (["PAN"], 1.0),                 # PAN: TP
    "p2": (["PAN"], 2.0),                 # PAN: TP, AWS_KEY: FN
    "p3": (["PHONE_IN"], 3.0),            # EMAIL: FN, PHONE_IN: FP
    "p4": ([], 4.0),                      # clean, correct
    "p5": (["EMAIL"], 5.0),               # clean with a false alarm: EMAIL FP
    "p6": ([], 6.0),                      # AADHAAR: FN
}


def build(tmp_path):
    csv_path, pred_path = tmp_path / "t.csv", tmp_path / "p.jsonl"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "prompt", "type", "expected_categories"])
        for i, t, e in ROWS:
            w.writerow([i, f"prompt {i}", t, e])
    with open(pred_path, "w", encoding="utf-8") as f:
        for i, (c, ms) in PREDS.items():
            f.write(json.dumps({"id": i, "categories": c, "score": 0.5, "ms": ms}) + "\n")
    return csv_path, pred_path


def test_counts_and_rates(tmp_path):
    csv_path, pred_path = build(tmp_path)
    r = ev.evaluate(ev.load_labels(csv_path), ev.load_predictions(pred_path))
    pc = r["per_category"]
    assert (pc["PAN"]["tp"], pc["PAN"]["fp"], pc["PAN"]["fn"]) == (2, 0, 0)
    assert (pc["AWS_KEY"]["tp"], pc["AWS_KEY"]["fn"]) == (0, 1)
    assert (pc["EMAIL"]["tp"], pc["EMAIL"]["fp"], pc["EMAIL"]["fn"]) == (0, 1, 1)
    assert pc["PHONE_IN"]["fp"] == 1
    assert pc["AADHAAR"]["fn"] == 1
    assert pc["PAN"]["precision"] == 1.0 and pc["PAN"]["recall"] == 1.0
    o = r["overall_micro"]               # TP=2, FP=2 (PHONE_IN, EMAIL), FN=3
    assert (o["tp"], o["fp"], o["fn"]) == (2, 2, 3)
    assert abs(o["precision"] - 0.5) < 1e-9 and abs(o["recall"] - 0.4) < 1e-9
    assert r["fp_per_100_clean"] == 50.0  # 1 of 2 clean prompts raised an alarm
    assert r["p50_ms"] == 3.5             # median of 1..6
    assert r["by_type"]["obfuscated"]["caught"] == 0


def test_missing_prediction_counts_as_nothing_found(tmp_path):
    csv_path, pred_path = build(tmp_path)
    preds = ev.load_predictions(pred_path)
    del preds["p1"]
    r = ev.evaluate(ev.load_labels(csv_path), preds)
    assert r["missing_predictions"] == ["p1"]
    assert r["per_category"]["PAN"]["fn"] == 1


def test_outputs_are_written(tmp_path):
    csv_path, pred_path = build(tmp_path)
    out = tmp_path / "res"
    assert ev.main(["--csv", str(csv_path), "--pred", str(pred_path), "--out", str(out)]) == 0
    for name in ("metrics.csv", "metrics.md", "misses.md"):
        assert (out / name).read_text(encoding="utf-8").strip()
