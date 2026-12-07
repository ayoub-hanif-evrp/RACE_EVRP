# STAGE03_HANDOFF

## Verdict
**SCOPE-DOWN.** Registered H1–H3 passed numerically, but the strongest comparator (no communication) is not beaten and the Stage-02 practical threshold (≥ 2 pp) is not met; no mechanism evidence supports communication value. See `PUBLICATION_DECISION.md`.

## Key numbers (confirmatory, 800 jobs, 0 failures, rows SHA-256 `16f8586d…21ce4`)
| Contrast | Estimate | 95% CI |
| --- | --- | --- |
| I − B (H1) | +1.11 pp | [+0.35, +1.91] |
| bytes I/B (H2, peer-bid only) | 0.163 | [0.141, 0.187] |
| I − D (H3) | +1.11 pp | [+0.29, +1.97] |
| I − E (H3) | +1.01 pp | [+0.15, +1.89] |
| I − A (exploratory) | +0.51 pp | [−0.05, +1.08] |
| B − A (exploratory) | −0.60 pp | [−1.35, +0.11] |

Exploratory (dev bank): sending-disabled placebo I − I_nosend = −0.49 pp [−1.58, +0.61] (48 cells); staging ablation B − A +5.2 pp (legacy) vs +0.5 pp (causal) (8 episodes).

## What was done in Stage 03
1. Internal freeze committed (`16d6f13`, manifest `fcd5000`), then confirmatory run (8429 s).
2. Registered analysis, independent pure-Python cross-check, scenario-cluster bootstrap sensitivity.
3. Replay-lite sample (72 jobs, bit-identical, 0 violations) and clean-environment subset (24 jobs).
4. Exploratory mechanism placebo and staging ablation.
5. Tables/figures from script; manuscript, supplement, claim ledger, data card, NOTICE, CITATION.cff (placeholders), REPRODUCE_FINAL.
6. Full test suite: 279 passed, 1 xfailed (superseded historical G3 gate). One stale curriculum test updated.

## Open items / blockers
- Message ledger not wired into `OnlineSimulator`; bytes are peer-bid payload only.
- Full event-level replay not run; rows hold aggregates.
- No learned candidate; no matched-budget sweep; no scaling/charging/loss/transfer; no external benchmark.
- Registered design omitted the comparison against no communication; the registration cannot be amended post hoc. A new registered study needs a new seed bank (the current confirmatory bank is spent).
- `pip install -e ".[dev]"` fails because `marl` imports torch; use `[dev,marl]` (consider lazy import).
- No LICENSE file, authors, archive, or verified Mendeley/HCP terms.

## Working tree
Branch `research_v2/correctness-foundations`, HEAD `fcd5000`. Uncommitted: Stage-03 results, reports, paper draft, scripts, two test edits, README/NOTICE/CITATION/REPRODUCE_FINAL. Nothing pushed; no release, upload or submission made.

## Response to original review findings
See `FINAL_REVIEW.md` section A (each finding: fix, test, evidence, residual, disposition).
