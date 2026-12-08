# Development protocol (registered BEFORE corrective jobs)

**Registered:** 2026-12-07, before any `research_v2/corrective_dev` episode generation.

## Namespace

- Bank: `research_v2/corrective_dev` seeds **33,000,000–33,999,999** (new; never confirmatory).
- Run id: `corrective_dev_pilot_v1`
- Not confirmatory. Not Stage03. Historical Stage02/03 rows remain historical.

## Primary estimand (predeclared)

- Unit: base scenario (regime, episode_index), averaging paired delays.
- Primary metric: `on_time_rate_all` (mean over keys).
- Bytes: attempted peer-bid bytes (`n_bid_bytes`); report ratio-of-sums and mean-of-ratios separately.
- Practical threshold retained: 2 pp OT; noninferiority δ=0.02 vs full-comm.

## Primary comparisons

1. `v2_I_dec_value` vs `v2_A_no_comm` (communication usefulness).
2. `v2_I_dec_rule_causal` vs `v2_I_legacy_fixed_wait` (wait-hook correction effect).
3. `v2_I_dec_value` vs `v2_I_dec_rule_causal` (VOI vs rule).
4. `v2_I_dec_value` / causal vs `v2_D_urgency_gate`, `v2_E_event`, `v2_B_full_comm`.
5. Init fleet hash must match across methods for each (scenario, delay).

## Matrix (compute-limited Stage-1)

| Axis | Levels |
|---|---|
| Regimes | baseline, conflict_dense, peak_stress, tight_windows |
| Episodes | 6 per regime (staged; expand to 12+ if effect warrants) |
| Delays | 0, 30 s |
| Methods | A, B, D, E, I_legacy, I_causal, I_value |
| Vehicles / SOC | 3 / 0.35 |
| Loss | 0 (nonzero loss in a later cell if budget allows) |

Planned jobs: 4×6×2×7 = **336**. Cost ceiling: ~2 h wall on 4 workers.

## Explicitly deferred this pilot (NOT_RUN, not PASS)

- Matched C/D/E budget grid under corrected seeds (needs val recalibration after DC-C01).
- Delay 120 s; packet loss 0.1; fleet scaling; charging study cells.
- Central RH/ALNS; CBBA-inspired; full AC-DMTA-inspired baseline.
- Learned DEC-value (conditional; only if deterministic VOI shows signal).

## Seed streams (DC-C01)

- `scenario_seed` = episode bank seed
- `staging_seed` = f(bank, scenario_id, mode, replicate=0) — **no method, no delay**
- `sim_seed` = f(scenario_seed, delay, loss) — **no method**
- Abort analysis if `init_fleet_hash` differs across methods for the same key.

## Analysis

Paired bootstrap over base scenarios (cluster delays); 10,000 resamples; seed 0.
No multiplicity correction beyond predeclared hierarchy: (1) value vs A, (2) value vs causal, (3) causal vs legacy.
