# FINAL_RESULTS — Stage 03 confirmatory evaluation (route R)

Status labels: **CONFIRMATORY** = frozen before data existed (registered in `CONFIRMATORY_PROTOCOL.md`); **EXPLORATORY** = not registered, not used for any gate.

## Execution record

| Item | Value |
| --- | --- |
| Run id | `stage03_confirmatory_R_v1` |
| Freeze | `configs/research_v2/final_freeze_manifest.json`, git_head `16d6f130e0aa08ccefdff747a9b05068a67afffc` (manifest committed as `fcd5000`), internal freeze only |
| Jobs | 800 planned / 800 completed / 0 failed (4 regimes x 20 episodes x 2 delays x 5 methods) |
| rows.json SHA-256 | `16f8586d3aff33e5464a4749f34aff9f52e4b409c30fa9fd6f218b4589d21ce4` (matches `summary.json`, re-verified with an independent hash) |
| Wall time | 8429 s on one i7-13700 / 15.7 GB (see `hardware_snapshot.txt`) |
| Unit of analysis | (regime, episode, delay) cell, n = 160, paired across methods |
| Uncertainty | paired bootstrap, 10,000 resamples |

## Registered hypotheses (CONFIRMATORY)

| Hyp. | Estimate | 95% CI | Rule | Result |
| --- | --- | --- | --- | --- |
| H1 noninferior vs B (I − B, OT) | +1.11 pp | [+0.35, +1.91] | lower > −2 pp | PASS |
| H2 bytes I/B (mean of per-cell ratios) | 0.163 | [0.141, 0.187] | upper < 0.75 | PASS |
| H3a I − D (urgency gate) | +1.11 pp | [+0.29, +1.97] | lower > 0 | PASS |
| H3b I − E (event-triggered) | +1.01 pp | [+0.15, +1.89] | lower > 0 | PASS |

Gatekeeping H1 → H2 → H3: all three passed (`analyze_confirmatory.py`; reproduced by an independent pure-Python re-implementation and by `make_final_tables_figures.py`; scenario-cluster bootstrap in `FINAL_STATISTICAL_AUDIT.md`).

**Practical-effect check (Stage-02 plan threshold: ≥ 2 pp vs the strongest matched baseline):** I − D = +1.1 pp and I − E = +1.0 pp are statistically positive but **below** the 2 pp practical threshold, and the strongest comparator, no-communication (A), was not part of the registered family (below).

## Per-method summary (CONFIRMATORY; `paper/research_v2/tables/by_method.csv`)

| Method | OT (95% CI) | Peer-bid bytes / episode |
| --- | --- | --- |
| A no-comm | 0.7477 [0.711, 0.783] | 0 |
| B full comm | 0.7417 [0.706, 0.777] | 338,941 |
| D urgency gate | 0.7417 [0.706, 0.777] | 125,504 |
| E event-triggered | 0.7428 [0.707, 0.778] | 66,788 |
| I DEC-rule | 0.7528 [0.717, 0.788] | 26,234 |

Ratio of total bytes I / B = 0.077; mean of per-cell ratios = 0.163 (the registered estimand). Bytes count **attempted peer-bid payload only** (registry claims and control traffic are not metered; see `COMMUNICATION_ACCOUNTING.md`).

## Contrasts not in the registered family (EXPLORATORY, reported in full)

| Contrast | Mean | 95% CI | W / T / L |
| --- | --- | --- | --- |
| I − A (no comm) | +0.51 pp | [−0.05, +1.08] | 44 / 83 / 33 |
| B − A | −0.60 pp | [−1.35, +0.11] | 40 / 79 / 41 |
| D − A | −0.60 pp | [−1.43, +0.19] | 42 / 79 / 39 |
| E − A | −0.49 pp | [−1.35, +0.30] | 42 / 81 / 37 |

**The no-communication baseline matches or beats every communicating method except I, and I beats it by an interval that includes zero.** Full communication is nominally worse than no communication.

## Per-stratum effects (EXPLORATORY; `strata_regime_delay.csv`, `fig4_strata_heatmap`)

| Regime | Delay | I − A (pp) | I − B | B − A |
| --- | --- | --- | --- | --- |
| baseline | 0 | −1.67 (CI [−3.3, −0.4], 0/16/4 W/T/L) | −1.67 | 0.00 |
| baseline | 30 | 0.00 | +1.67 | −1.67 |
| conflict_dense | 0 | +1.25 [−0.8, +3.5] | +0.62 | +0.62 |
| conflict_dense | 30 | 0.00 [−1.5, +1.5] | +0.83 | −0.83 |
| peak_stress | 0 | +2.63 [+1.0, +4.4] | −0.37 | +3.00 |
| peak_stress | 30 | +1.37 [−0.1, +3.0] | +5.00 | −3.62 |
| tight_windows | 0 | +0.50 | −1.50 | +2.00 |
| tight_windows | 30 | 0.00 | +4.33 | −4.33 |

Adverse stratum: baseline @ 0 s, where I is significantly below A and below B (point estimates −1.7 pp). The positive I − B result is concentrated in 30 s-delay cells where B itself falls below A.

## Replay-lite audit (sample, request/vehicle-level)

`scripts/research_v2/replay_subset.py`: 72 confirmatory jobs (first 3 episodes per regime, both delays, methods A/B/I) re-executed with the frozen seeds. 72/72 bit-identical to the frozen rows (OT and bytes); 0 invariant violations (owner present, no premature service, on-time recomputed from raw request state, OT identity, zero reserve/exhaustion/payload violations). This is a **sample**, not full coverage, and not an event-level trace replay.

## Exploratory dev-bank diagnostics (NOT confirmatory; seed bank `research_v2/dev`)

1. **Mechanism placebo** (`stage03_diag_mechanism_v1`, 4 regimes x 6 ep x 2 delays = 48 cells): DEC-rule with sending disabled (`max_local_sends_per_task=0`, everything else identical).
   - I − I_nosend = −0.49 pp [−1.58, +0.61]; I − A = −0.82 pp [−2.08, +0.40]; B − A = −2.10 pp [−4.57, +0.05].
   - The rule's messages show **no measurable service benefit**.
2. **Staging ablation** (`stage03_diag_staging_v1`, conflict_dense, delay 0, 8 episodes): native B − A = **+5.2 pp with legacy request-snap staging** (positive in 7 of 8 episodes, one zero; per-episode values recomputed from `stage03_diag_staging_v1/rows.json`) vs **+0.5 pp with causal staging**. The historical conflict-regime communication advantage depended on the leaky initial placement.

## Not run (explicitly)

Learned candidate / training-seed replication, learning attribution, charging-target sensitivity, fleet-scaling runtime curves, geographic/demand transfer, delay/loss grids beyond {0, 30 s}, packet loss, matched-budget sweeps (Pareto curves), external-benchmark conversion. See `stage03_gate.json` for per-item status.
