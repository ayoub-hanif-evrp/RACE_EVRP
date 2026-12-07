# FINAL_REVIEW — hostile-but-fair self-review

This is a **self-audit by the same agent that produced the work**, not an independent external review.

## A. Disposition of the original findings

| ID | Original finding | Corrected code / test | Evidence in final runs | Residual limitation | Disposition |
| --- | --- | --- | --- | --- | --- |
| P0A-1/2/4 | F-method cert filter and fleet sends used cross-fleet global state (oracle) | `cert_filter_mode="local"` primary; oracle isolated; `tests/research_v2/test_research_v2_information_contract.py` | Confirmatory methods are native `RaceCooperativePolicy` and `DECRulePolicy` through the restricted observation interface; the DEC-rule raises if it can reach `get_simulator()` | The confirmatory run did not use the MARL `env.py` path at all, so the fixed MARL filter is not exercised in Stage 03 | Closed for code; **not exercised by final evidence** |
| P0A-3 | Comm wave ordered by private travel time | Public `sorted(vehicle_id)` | same test | idem | Closed |
| P0A-5 | Staging from future request snap nodes | `marl/staging.py` (`depot_neighbors`, `all_depot`, SHA-256 seeds) | Confirmatory runs use causal staging; exploratory ablation shows legacy staging inflated B − A from +0.5 to +5.2 pp | Staging family is narrow (depot neighborhood); other depot placements untested | Closed, and it **overturns the historical conflict claim** |
| P0B-1 | PPO logprob of executed, not proposed, comm action | buffer stores proposed action/logprob; `tests/research_v2/test_research_v2_ppo_likelihood.py` | No learned method in Stage 03 | MARL `collect()` still resets at chunk start; no learned claim | Closed for code; learning route not exercised |
| P0B-2 | BC NaN serialized | `allow_nan=False`, `None`+reason; `tests/research_v2/test_research_v2_bc_finiteness.py` | `rows.json` of all runs dumped with `allow_nan=False` (800 rows, no NaN) | none | Closed |
| LIT-ENERGY | "concave" charging wording | energy.py docstring | n/a | charging not binding here | Closed |
| Ledger | Bytes counted only as attempted peer-bid payload | `sim/message_ledger.py` written and unit-tested | **Not wired into `OnlineSimulator` send path**; H2 is peer-bid-only | Total coordination cost unknown | **OPEN** |
| Replay | No independent validator | `sim/trace_replay.py` + `scripts/research_v2/replay_subset.py` | Replay-lite sample 72/72 deterministic, 0 violations | Event-level replay of the full run NOT run | **PARTIAL** |

## B. Independent verification checklist (what I actually did)

| Check | Result |
| --- | --- |
| Actor/gate/mask/tie-break cannot read peer private or future state | Test-covered (24 tests, 1 skipped in `tests/research_v2`); DEC-rule has a runtime guard. Not formally proven; peer information flows only through `peer_bids` in `RestrictedObservation`. |
| All coordination costs metered | **No**: peer-bid bytes only. |
| PPO likelihood matches sampled actions | Unit-tested; not exercised in Stage 03. |
| Operational freeze is real | Partially: clean-tree check, manifest commit before data, seed bank refuses to generate without the manifest. Internal only; the analysis script and diagnostics were untracked when the run executed (they did not affect the run). No blind custodian. |
| No NaNs / no seed confusion | Verified: 80 distinct confirmatory seeds, 0 overlap with dev, 0 scenario-id overlap. |
| Final bank unseen before freeze | By construction (manifest gate); the pilot used a disjoint dev bank. |
| Exact hashes | `rows.json` SHA-256 matches `summary.json` and independent hash. |
| Reproducibility subset | Replay-lite: 72 jobs re-executed, bit-identical. Clean-checkout reproduction: see `FINAL_REPRODUCIBILITY.md`. |

## C. Reviewer attacks I cannot rebut

1. **"Your significant result is against a straw man."** True. B is dominated by A. The only registered comparators where I wins by CI are communicating baselines that perform at or below no communication.
2. **"Your own placebo shows messages do nothing."** Exploratory, n = 48, but the point estimate is the wrong sign for the mechanism.
3. **"The historical headline was an artifact."** The staging ablation (exploratory, n = 8) supports this; the code-level fix is verified, the quantitative size is imprecise.
4. **"The registered practical threshold was not met."** Correct (+1.0 to +1.1 pp vs ≥ 2 pp).
5. **"Stage 02 should have stopped."** The dev pilot already showed I − A with a CI including 0 and B ≈ A; selecting route R and registering a family without A was a design error on my part. It is recorded here and in `FINAL_STATISTICAL_AUDIT.md`; gates were not altered after unblinding.
6. **"Tuning asymmetry."** I's constants have development history; D/E do not.
7. **"Tiny, synthetic, one city."** Agreed; stated as the primary external-validity limitation.

## D. Prior-art / novelty (F7)

Selective, deadline/energy-triggered bid communication is not claimed as novel: AC-DMTA, ETCNet and CBBA address selective/event-triggered or consensus-based assignment communication. Their full texts were not accessed (MDPI blocked fetch), so no technical comparison beyond the closest-work pointers in `NOVELTY_MATRIX.md` is claimed. The contribution that survives is the leakage-corrected benchmark protocol and the negative/scoped empirical finding.

## E. Verdict

SCOPE-DOWN. Evidence supports a reproducible, honestly scoped benchmark-plus-negative-result package; it does not support a method-superiority headline.
