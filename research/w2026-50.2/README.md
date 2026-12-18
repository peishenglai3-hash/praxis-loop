# W50.2 research package

PX-W502-PLAN-001, Python 3.11+, standard library only. Run from this directory.
The package tests a small predefined binary world, not a language model or Praxis product.

```powershell
python -B -m unittest discover -s tests -v
python -B run.py verify
python -B run.py reproduce --out clean-replay
```

Construction commands (in a NEW disposable copy with generated inputs/results removed before development; never overwrite a frozen comparison):

```powershell
python -B run.py audit
python -B run.py dev
python -B run.py freeze
python -B run.py heldout
python -B run.py verify
```

`audit` expects the W50.1 archive in `../../history/research/w2026-50.1` from commit
`6d4f370ef3c484fb1947c372ccd103410ddb54b1`. Export with `git archive` into a separate directory.
The public repository is `https://github.com/peishenglai3-hash/praxis-loop`.
Historical absence does not block the new independent synthetic experiment.

Files under `inputs/` are public task/feedback streams; `sealed/` holds generator truth and probe tables.
Both are published after execution for reproducibility. They were not sent to the policy process.
`policy.py` accepts only visible record batches and current queries via stdin; it cannot see the
world ID, family, mechanism, hidden result table or future feedback. Each call returns a canonical
UTF-8 JSON state. The strategy retains no mutable global state; restart and pure replay tests check
this contract. Directory and process separation are logical isolation, not an OS security sandbox.
The same author wrote generator, predictor and evaluator; an independent scoring process checks
every main prediction and reruns metrics, not independent authorship or blind human acceptance.

All six arms run L3 at 1024/2048/4096 bytes. F replays all visible history using the same updater
without eviction; K retains a byte-bounded full event suffix and recomputes; P uses a bounded global
root summary; C uses fixed x/z cells; A dynamically picks global/x/z with root-wise leave-one-out
Brier criteria; A- computes the same structures but predicts globally. P/C/A/A- retain up to eight
root records and 32 deduplication tombstones, all included in their state bytes. Tombstone eviction
can make a sufficiently delayed repeated root look new; this remains an explicit bounded-history risk.
K includes raw event records and recomputed records in its budget. Fixed code/current input are exempt.
F is an unbounded resource reference, not an assumed best algorithm. No parameter tuning was performed:
window=8, split gain=.05, merge after two new-evidence batches with nonpositive gain. Only the simple
baseline was selected from K/P/C on dev, with the documented tie order.

Each split has six families, four base schedules per family, with four I twin pairs counted once
each: 24 schedule units, 28 episode files, 36–48 ticks. Visit schedules differ between splits.
Seeds/IDs/permutations/budgets do not increase the independent schedule count. This is combination
coverage, not a statistical population sample. L1/L2 diagnostics are developer-only separate tables.

Freeze verifies code, evaluator, tests, dev data and selected baseline before heldout generation.
Heldout data are then generated exactly once and hashed before execution. Published old W50.1
heldout data are regression evidence only. `verify` checks hashes, row matrix, probability/action,
capacity, root visibility, state hashes and independent scoring. `reproduce` performs three clean
heldout reruns from committed inputs without regeneration or parameter selection; semantic hashes
exclude resource timing. It measures harness Python allocation, not worker RSS. Runtime resource
records include worker RPC counts; logical reads/updates and persisted bytes are separately recorded.

R02's standalone provenance reference is in `provenance.py` and `results/provenance.json`; it is
unbounded and is not the same implementation as A. Its S2 scalar transition follows the old one-relation
status/confidence rule at fixed confidence .8; exact historical S2 is separately preserved in the R01
archive audit. Do not attribute A-vs-K differences solely to source de-duplication.

Raw runs are deterministic gzip JSONL. `python -B -c "from experiment import read_gz; print(read_gz('results/heldout-predictions.jsonl.gz')[0])"`
reads one example (the helper loads the complete small run). Full records include byte state,
provenance roots, revisions, probes and per-step costs. `supplements` includes four-step structure
counterfactuals, M no-merge, I twins, identity/permission mirrors, recovery censoring, and fixed-history
cost sensitivity. No synthetic candidate becomes a production action. R05 defaults NO_ACTION; D1 NOT_RUN.

The private theory handover and personal conversation are intentionally excluded from this public package.
`r02_lifecycle.py` and its two additional tests are post-freeze developer regressions for scoped
retraction/revisit and typed quote/rewrite/adoption/corroboration events. They do not modify the
main frozen implementation or provide independent heldout efficacy evidence. Run `python -B r02_lifecycle.py`.
The local `.gitattributes` disables line-ending normalization within this evidence directory so
Git preserves the exact bytes committed by the freeze manifests, including Windows-generated JSON.
