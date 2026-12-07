# W50 E01 issue archive

These are follow-up findings from a synthetic probe, not confirmed defects in the Praxis Loop product. No product code was changed.

## W50-E01-001 — Age-only decay prefers recency over context

- **Observed:** E1 produced 9/24 expected outputs on dev and heldout, with 6/24 abstentions in each split. It returned the newer conflicting record on reversed scenes and abstained on every stable-control probe after the simulated 91-tick idle interval.
- **Cause in probe:** the score is objective overlap multiplied by `max(0, 1 - age/48)`; no contextual term or minimum accessibility floor exists.
- **Disposition:** archive for algorithm review; do not promote this E1 rule.
- **Next experiment:** compare decay with context-conditioned accessibility and a conservative floor, using fresh examples and an explicit stale-but-still-valid control. Keep raw facts append-only and expiry separate from truth.
- **Limits:** the horizon is synthetic ticks, not a calibrated real duration.

## W50-E01-002 — E2 success is limited to clean lexical cues

- **Observed:** E2 returned 24/24 expected outputs on both splits and revisited the same context consistently in 6/6 mirrored sequences.
- **Risk:** each case was constructed with a distinct situation vocabulary; there were no ambiguous, missing, contradictory, or adversarial cues. The result validates only this narrow reversible-filter mechanism.
- **Disposition:** retain as a candidate mechanism, not a default product behavior.
- **Next experiment:** hold out paraphrases, overlapping context vocabulary, omitted cues, contradiction, and near-ties. Measure false suppression and fallback behavior.

## W50-E01-003 — Two-hop composition is a shallow exact-chain check

- **Observed:** the composer returned a source-grounded intermediate for 6/6 repeated runs per split.
- **Risk:** each graph contained exactly one two-edge path; there were no competing paths or contradictions. This says nothing about open-ended association or innovation.
- **Disposition:** archive as a basic provenance contract only.
- **Next experiment:** include no-chain, branch ambiguity, stale edges, contradictory evidence, and equal-budget control candidates before making any broader claim.

## W50-E01-004 — Real task and product-loop behavior remain untested

- **Observed:** D1 had no suitable unresolved natural task with external acceptance criteria. No Linux VM/container or verified model endpoint was available. This probe did not execute Praxis Loop or a model.
- **Disposition:** `NOT_RUN` for D1; keep the test plan synthetic-only until a valid task and runtime boundary are available.
- **Next step:** choose a naturally occurring small task, use separate worktrees and comparable budgets, and record one implementation plus at most one repair. Do not relabel this offline probe as real task practice.

## W50-E01-005 — Security sandbox boundary is weaker than a VM

- **Observed:** files and writes were isolated to a dedicated non-repository directory, but execution occurred on the Windows host. No OS-level VM/container sandbox was available.
- **Disposition:** report as workspace/data isolation only.
- **Next step:** before executing untrusted code or production-derived inputs, require a real isolated runtime. This synthetic standard-library probe makes no network calls and consumes no private data.
