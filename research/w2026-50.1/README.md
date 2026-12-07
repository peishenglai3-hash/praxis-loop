# Praxis W2026-50.1 research bundle

This is a reproducible, research-only synthetic experiment package for the W50.1 plan. It does not modify Praxis Loop, praxis-runtime, TFRK, codex-habit, model weights, hooks, or user memory. No model calls or real Loop tasks were run.

## Environment and limits

- Python 3.11.15; standard library only.
- Executed on Windows 11 in a separate local research directory with synthetic inputs. This is directory separation, not an operating-system security sandbox. No untrusted code or private history was run.
- E01-R and E02 predictors read synthetic event/input records; their evaluators read the separate oracle files. E03 has no correctness oracle.
- E02 parses and hashes one JSONL record at a time. The claim is that later records are not parsed into a prediction step before they become visible; ordinary buffered file I/O is not a security boundary.
- E03 `generation_ops` is a capped logical work-unit counter for the listed graph/ledger scans and comparisons. It is not total CPU time, memory use, or wall-clock cost. C uses a synchronous virtual idle clock, not a real background worker.

## Reproduce

Run from this directory. Use a disposable copy if you plan to regenerate inputs or overwrite results.

```powershell
python -B -m unittest -v test_e01r.py test_e02.py test_e03.py
```

The committed results were produced in this order:

```powershell
# E01-R
python -B run_e01r.py --split dev
python -B evaluate_e01r.py --split dev --output results/e01r/dev-summary.json
python -B freeze_e01r.py
python -B run_e01r.py --split heldout
python -B evaluate_e01r.py --split heldout --output results/e01r/heldout-summary.json

# E02
python -B run_e02.py --split dev
python -B evaluate_e02.py --split dev
python -B verify_e02_replay.py --split dev
python -B freeze_e02.py
python -B run_e02.py --split heldout
python -B evaluate_e02.py --split heldout
python -B verify_e02_replay.py --split heldout

# E03 (requires completed E02 heldout evaluation and replay)
python -B build_e03_data.py
python -B run_e03.py --split dev
python -B evaluate_e03.py --split dev
python -B freeze_e03.py
python -B run_e03.py --split heldout
python -B evaluate_e03.py --split heldout
```

The freeze scripts fail closed on required inventory or digest mismatches. To regenerate the E01-R/E02 synthetic datasets, run `python -B build_data.py` and `python -B build_e02_data.py` before running their dev stages; then recreate each freeze in the order above. Do not regenerate data between a freeze and its heldout run.

## Bundle map

- `W50.1-RESULT.md`: findings, per-work-package status, evidence limits, and next-step recommendation.
- `ISSUE-REGISTER.md`: corrected defects, observed failures, and unresolved boundaries.
- `inputs/`, `protocol/`: synthetic predictor inputs and trajectory definitions.
- `oracle/`: evaluator-only expected outputs, separate from predictor inputs.
- `results/`: raw runs, ledgers, replays, and per-split summaries.
- `freeze*.json`: content hashes and dev-before-heldout attestations.
- `test_*.py` and the top-level Python modules: implementation and regression tests.
- `SHA256SUMS.txt`: hashes for the archived text artifacts, excluding itself.
