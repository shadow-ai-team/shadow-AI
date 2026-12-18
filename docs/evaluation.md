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
## v2: screenshots and cloud AI agents

Two new measurements for the gateway and the cloud scan. Everything is fake and generated on the fly.

### Screenshot black-out (`python eval/screenshot_eval.py`)

50 fake screenshots (seed 11): fake PAN, Aadhaar, card numbers, AWS and OpenAI keys, in light and dark mode at 16, 22 and 30 px, mixed with ordinary sentences. The gateway's `image_redact.py` runs on each with the default policy. We know where every word was drawn, so we measure the **output picture**: a value counts as blacked out only if every part of it is one flat colour afterwards; a clean word counts as readable if its pixels are unchanged.

| Measure | Result |
|---|---|
| Sensitive values blacked out | **93.6%** (117 of 125) |
| Clean words left readable | **100.0%** of 1088 |
| Average time per image | **1.1 s** (95th percentile 1.5 s) |

By data type: OPENAI_KEY 23/31, AWS_KEY 27/27, AADHAAR 24/24, PAN 20/20, CREDIT_CARD 23/23.
By mode and font: dark 16px 21/22, dark 22px 18/20, dark 30px 17/19, light 16px 24/25, light 22px 20/21, light 30px 17/18.

What the misses were: all 8 were long OpenAI keys. The OCR stopped reading before the end of the key, so the last few characters stayed visible. Every PAN, Aadhaar, card number and AWS key was fully hidden. That is a real gap to fix, not measurement noise; small fonts (16 px) show the most misses.

### Cloud AI agents (`python eval/cloud_eval.py`)

`python -m cloud.scan --mode fixtures` against `data/cloud_fixtures/expected_findings.json`: 12 agents, 22 planted findings. Precision **100.0%**, recall **100.0%** (false positives 0, false negatives 0). **This is on planted fixtures**, so it shows the rules do what we designed, not that they will find everything in a real AWS, Azure or GCP account.

### Limits of these two

- Screenshots are clean, machine-drawn text in one font. Real screenshots (browser chrome, compression, mixed fonts, low contrast) are harder, so expect lower numbers.
- The black-out check looks at pixels; it does not re-read the cleaned image with OCR.
- Cloud numbers come from 12 fixtures we wrote ourselves.
