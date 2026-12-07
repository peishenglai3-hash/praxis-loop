# Praxis W50 E01 — synthetic probe

This package stores an offline, standard-library-only mechanism probe for W50. It does not invoke Praxis Loop, Codex, an LLM, external services, private memory, or a real task. The runtime reads only the split's `facts.jsonl` and `queries.jsonl`; evaluator answers are stored separately under `oracle/` and are not passed to `run_probe.py`.

## Run

```powershell
python -m unittest -v test_w50_e01.py
python build_dataset.py
python run_probe.py --split dev --seed 11 --sequence ABA --output results/dev/seed11-ABA.json
python evaluate.py --split dev --output results/dev-summary.json
```

The full frozen run used seeds `11, 29, 47` and mirrored sequences `ABA, BAB` for both `dev` and `heldout`. `freeze.json` records the runtime/configuration and input hashes. Once present, the runner refuses a run if those hashes change.

## Policies

- E0: objective-term overlap with stable insertion-order tie breaking.
- E1: E0 plus linear temporal accessibility decay with a 48-tick horizon.
- E2: E0 plus per-query suppression of lower-overlap situation memories. Suppression is ephemeral and does not write to the store.
- E3_TWO_HOP: transparent exact two-edge symbolic composition with source IDs.

Queries contain natural-language task objectives and situation descriptions. No answer labels or reference values are present in the runtime query/fact files. The small corpus is intentionally synthetic and supports only a mechanism demonstration.

## Isolation boundary

The workspace is separate from all product repositories, uses only synthetic files, makes no network calls, and does not write outside this directory except for the requested summary copy in the Codex workspace. The host has no configured Linux VM/container, so this is workspace/data isolation rather than an OS-enforced security sandbox. It is not evidence of hostile-code containment or real-runtime isolation.
