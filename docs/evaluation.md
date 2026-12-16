# Evaluation

How we measure the detector, how to reproduce every number, and what the numbers do and do not show.
Written by Manishka (Dashboard, Data and Evaluation). All data is synthetic: fake names from Faker, fake keys in the right format, no real personal data.

## What is measured

For every prompt the test file says which categories are really in it (contract C9: `id, prompt, type, expected_categories`). The scan CLI reports what the detector found. `eval/evaluate.py` compares the two, per category:

- **TP** found and expected, **FP** found but not expected, **FN** expected but missed.
- **Precision** = TP / (TP + FP): of what we flagged, how much was right.
- **Recall** = TP / (TP + FN): of what was there, how much we found.
- **F1** combines the two. **FP per 100 clean prompts** counts false alarms on prompts with nothing sensitive. **p50 / p95** are scan times in milliseconds.

## The test sets

| Set | File | Rows | Purpose |
|---|---|---|---|
| Development | `data/synthetic_prompts.csv` | 300 (100 clean, 120 sensitive, 40 obfuscated, 40 borderline) | Used while building and tuning the detector. Seed 42. |
| Red team | `data/redteam_prompts.csv` | 40 | Tricks meant to hide data: other-script digits, encodings, split or spelled-out values, look-alike letters. Seed 50. |
| Held-out | `data/heldout_prompts.csv` (not in git) | 300, same mix as development | Used once for the final numbers. The seed is private, and the detector was never tuned on it. |

The CSV files are generated, not stored in git. Regenerate them with the commands below.

## How to reproduce

From the repo root, with the root `.venv` active and `npm install` done once in `extension/`:

```
python data/generate_prompts.py                      # development set + red-team set
python eval/run_all.py                               # development (normalizer on and off), red team (on and off)
python data/generate_prompts.py --seed <private number> --out data/heldout_prompts.csv
python eval/run_all.py --heldout                     # held-out set only; results go to data/heldout_results/
git restore results                                  # drop regenerated reports unless you mean to commit them
```

`run_all.py` uses whatever detector code is checked out in `extension/`, so switch to the branch you want to test first. The default `generate_prompts.py` run is byte-identical to earlier versions; a different `--seed` never overwrites the development file.

## Results (detector on `main`, after the Day 9 fixes)

| Set | Precision | Recall | F1 | FP per 100 clean |
|---|---|---|---|---|
| Development, normalizer on | 100.0% | 100.0% | 100.0% | 0.0 |
| Red team, normalizer on | 100.0% | 100.0% | 100.0% | n/a (no clean rows) |
| **Held-out (private seed)** | **98.2%** | **99.4%** | **98.8%** | **0.0** |

**Read this carefully.** The development and red-team sets were used while tuning, so their 100% is an "after tuning" number and not evidence of how the tool behaves on new data. The held-out result is the one to quote. Even that set uses the same sentence templates as the development set (only the random values change), so it is still somewhat optimistic.

### How the numbers improved

| Detector version | Development P / R / F1 | Red team P / R / F1 |
|---|---|---|
| Day 4 (first scan CLI) | 91.4% / 89.2% / 90.3% | 25.0% / 5.0% / 8.3% |
| After PR #13 (normalizer, PAN variants, base64, Indian digits) | 91.5% / 90.4% / 91.0% | 84.0% / 52.5% / 64.6% |
| After PR #15 (Day 9 fixes) | 100.0% / 100.0% / 100.0% | 100.0% / 100.0% / 100.0% |

### What the normalizer does for us

The normalizer removes zero-width characters, applies NFKC, maps look-alike letters, and joins digits split by a space, dot or dash. It does not decode text. Running the same sets with it switched off (`--no-normalize`):

| Set | Normalizer | Precision | Recall | F1 |
|---|---|---|---|---|
| Development | on | 100.0% | 100.0% | 100.0% |
| Development | off | 100.0% | 82.0% | 90.1% |
| Red team | on | 100.0% | 100.0% | 100.0% |
| Red team | off | 66.7% | 20.0% | 30.8% |

On the development set, the 40 obfuscated rows go from 40/40 items caught to 10/40 without it. The 120 plain sensitive rows are unaffected (127/127 either way).

### Comparison with Presidio and Gitleaks

`results/comparison.md` compares our tool with Presidio (personal data) and Gitleaks (secrets) on the same 300 prompts. **Those tables were made with the Day 4 detector, before the fixes above**, so "our tool" there is the earlier, weaker version. Regenerate them with `python eval/compare.py` (it needs the Presidio and Gitleaks prediction files in `data/`) before using them in the report. Comparing a tuned detector with untouched baselines on the data it was tuned on is not a fair contest; say so wherever the table appears.

## Limits

- Synthetic data only. Real prompts are messier, so expect lower numbers.
- Templates are shared across the development, red-team and held-out sets. A truly independent test needs sentences written by someone who has not seen the detector rules.
- Fake keys copy the shape of real ones, not the exact alphabet. For example, only some fake AWS keys use the real base-32 alphabet. A baseline that scores low on a key type may be reacting to that.
- 300 prompts is small. Differences of a point or two are noise.
- Redaction quality (how much sensitive text is left after redaction, and how useful the text stays) is not measured yet. It needs a `--redact` option in the scan CLI.