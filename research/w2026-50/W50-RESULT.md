# W50 Result — Praxis loop follow-up

Date: 2026-12-07 (Asia/Shanghai)
Status: synthetic E01 complete; D1 real-task comparison `NOT_RUN`; E02/X `NO_ACTION`.

## Scope and boundary

This records a bounded W50 follow-up. It does not implement or promote changes in Praxis Runtime, Praxis Loop, TFRK, or codex-habit. It does not merge, tag, release, edit a production hook, inspect private conversation history, or touch the TFRK `local-only/` directory.

The isolated probe lives outside all project repositories in `W50-E01-20261207`. It used Python 3.11.15 and the standard library only. It ran no model, did not call the Praxis Loop CLI, used no production/private data, and made no network calls. The runtime reads the synthetic facts and queries; answer references are in a separate evaluator-only file, not in runtime inputs. This is workspace/data isolation, not an OS security sandbox: the Windows 11 Home host had no Linux VM/container. Therefore this result does not certify hostile-code containment or real-runtime behavior.

## D0 source and environment snapshot

Read-only local check at task start found:

| Project | Main snapshot | Existing work branch | State relevant to this task |
|---|---|---|---|
| praxis-runtime | `70ce838c1f14` | `codex/optimize-reflexive-core` at `bc756d747355` | Draft PR #3 and prior CI success; no change made here |
| praxis-loop | `070c538c055e` | `codex/slim-isolated-ci-20261124` at `1527f9a94933` | Draft PR #1 and prior CI success; no product code changed |
| codex-habit | `c3be4af760e8` | `codex/optimize-reflexive-memory` at `b3705bfe3f47` | Draft PR #1 and prior CI success; W45 P0 remains separate |
| TFRK | `88fd1123b137` | clean PR checkout `codex/optimize-decision-exploration` at `a268918cd9af` | Existing CI success; route contract remains unresolved |

The active Codex workspace itself is a Praxis Runtime checkout at `d58c941`, ahead of its upstream by two commits with untracked research directories. Those untracked directories were not opened, staged, changed, or pushed. The new `W50-RESULT.md` file is the only requested addition to that workspace.

D0 also found the existing environment unsuitable for a real model task: no VM/container, no verified model endpoint, and no suitable open small Loop task with an external acceptance condition. The only previously identified Loop PR is already implementing/validating the existing mechanism work; reusing it as a new natural task would fabricate D1 evidence. D1 is therefore `NOT_RUN`.

Separate known debts remain open: Habitat recovery stays `INCOMPLETE_RECOVERY/HOLD_FOR_P0` with real host state unknown; TFRK's human route remains `CONTRACT_AMBIGUITY`; Runtime C1 remains local-fixed/public-unfixed and canonical-open. This probe does not close those items. E02/X is `NO_ACTION` because no new product issue was observed.

## E01 design and protocol

- Synthetic immutable source facts and natural-language task/situation queries; no expected answer fields in the runtime inputs.
- Dev and heldout use different vocabulary and scenarios. Three deterministic paraphrase selectors (`11`, `29`, `47`) each run two mirrored schedules: `A-B-A` and `B-A-B`.
- Per run: three context-switch tasks, then a simulated 91-tick task-free interval with zero queries and zero writes, then a stable-control probe.
- E0: objective-text overlap with insertion-order ties. E1: same score with 48-tick linear age decay. E2: per-query, reversible situation-text suppression. E3: exact two-hop symbolic composition with source provenance.
- The prediction process reads only `inputs/<split>/facts.jsonl` and `queries.jsonl`; the evaluator joins outputs against `oracle/<split>.jsonl` afterward. The freeze manifest records code/config and facts/query hashes and the runner checks them before each heldout run.
- One unit suite has four contract checks: deterministic tie break, reversible suppression, immutable-store long-idle decay, and source-grounded two-hop inference.

This is a small mechanism probe. It is not a statistical generalization study, an LLM test, an online-learning test, a months-long memory test, or a Praxis Loop evaluation. Repeated runs share the same small corpus; seeds only select among three fixed paraphrases.

## Results

Each split has six runs, 24 direct/control predictions per policy, plus six repeated composition checks. The expected answers are evaluator-only. The same frozen runtime/config hash was used for both splits: `8768bf0c0bfa471fe43a1cbcfa24a130f6b1b25ff068343a649ac11fea8854c5`.

| Split | E0 | E1 | E2 | E2 revisit stable | E3 two-hop |
|---|---:|---:|---:|---:|---:|
| Dev | 15/24 correct; 0 abstentions | 9/24 correct; 6 abstentions | 24/24 correct; 0 abstentions | 6/6 same and expected | 6/6 correct with two source IDs |
| Heldout | 15/24 correct; 0 abstentions | 9/24 correct; 6 abstentions | 24/24 correct; 0 abstentions | 6/6 same and expected | 6/6 correct with two source IDs |

The E1 task-free probe returned no result in all six runs on each split; E0 and E2 returned the stable control in all six. All 12 runs report identical raw fact hashes before and after. No background operation occurred during the simulated idle interval.

Operation counts per split (24 direct/control queries per policy):

| Policy | Records scanned | Objective token checks | Situation token checks | Decay multiplies | Suppression comparisons |
|---|---:|---:|---:|---:|---:|
| E0 | 120 | 282 | 0 | 0 | 0 |
| E1 | 120 | 282 | 0 | 42 | 0 |
| E2 | 120 | 282 | 360 dev / 366 heldout | 0 | 42 |

Wall-clock nanoseconds are recorded in JSON but are host-noisy and not treated as a performance claim. The probe shows a narrow failure in the chosen E1 decay rule and a narrow success for E2's explicit context cues. It does not show that E2 will reach the same accuracy on unconstrained language or real Loop episodes.

## Findings archived for iteration

`ISSUES.md` records five follow-ups: (1) age-only decay can prefer recency and erase stable accessibility; (2) E2 needs ambiguous/missing/contradictory-context tests; (3) two-hop composition is only an exact shallow chain; (4) D1 remains untested; (5) the host lacks an OS-level sandbox. No fix was applied to a product repository based on synthetic-only evidence.

## Verification performed

- `python -m unittest -v test_w50_e01.py`: 4 passed.
- `python -m py_compile ...`: passed for probe, dataset builder, runner, evaluator, freeze script, and tests.
- Six dev runs and six heldout runs completed. All used the frozen hash and passed raw-store before/after checks.
- Evaluator confirmed per-policy counts, reversibility, source provenance, and long-idle abstentions.
- No prior Actions/test archive was rerun as part of this W50 probe.

## GitHub sync and rollback

The artifact has been synced to the separate research-only branch `codex/w50-e01-synthetic-results` in the existing Praxis Loop repository. No product files, open PRs, tags, or release refs are changed. The branch is not merged. Removal of the research branch or reverting its single commit is the rollback path; the source repositories remain unchanged.

## Next action

Keep E1 out of product use pending a context-aware decay/floor ablation. Keep E2 as a candidate only; test ambiguity and lexical drift with a fresh corpus. Perform D1 only when an actually occurring small task, independent runtime boundary, and authorized model are available. Do not treat this synthetic result as evidence that the larger loop can learn, generalize, or improve decisions over time.
