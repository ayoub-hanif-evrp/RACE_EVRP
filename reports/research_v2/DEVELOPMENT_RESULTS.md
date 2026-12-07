# Development results (Stage 02) — COMPLETE

**Run ID:** `stage02_dev_pilot_v1`  
**Split:** `research_v2/dev` only (seeds 30M band).  
**Staging:** causal `depot_neighbors` / `all_depot` (never legacy request snaps).  
**Jobs:** 576/576 completed, 0 failed. Wall ≈ 6224 s.  
**Artifacts:** `data/casablanca/online_results/research_v2/stage02_dev_pilot_v1/{rows,summary,paired_analysis}.json`  
**rows_sha256:** `a93a464ed2130596eb32ae04bc6a917a196674dd1d868f16add877d3b732b9f7`

## Methods (n=96 cells each = 4 regimes × 12 eps × 2 delays)

| Method | Mean OT | Mean bid bytes |
|---|---|---|
| v2_A_no_comm | 0.745 | 0 |
| v2_B_full_comm | 0.748 | 331152 |
| v2_C_random_matched | 0.745 | **0 (FAILED to send — broken calibration)** |
| v2_D_urgency_gate | 0.739 | 112078 |
| v2_E_event | 0.740 | 63868 |
| **v2_I_dec_rule** | **0.751** | **25241** |

## Paired bootstrap (10k, scenario-level)

| Contrast | Mean ΔOT | 95% CI | Bytes I/other |
|---|---|---|---|
| I − A | +0.60 pp | [−0.06, +1.30] | n/a |
| I − B | +0.35 pp | [−0.52, +1.27] | **0.162** [0.134, 0.191] |
| I − D | **+1.19 pp** | **[+0.15, +2.37]** | 0.405 [0.364, 0.447] |
| I − E | **+1.15 pp** | **[+0.29, +2.04]** | 0.470 [0.436, 0.505] |

## Stratified (conflict)

| Cell | B−A | I−A | I−B |
|---|---|---|---|
| conflict delay=0 | +0.35 pp | **−1.04 pp** (adverse) | −1.39 pp |
| conflict delay=30 | +3.13 pp | **+2.43 pp** [+0.35,+4.86] | −0.69 pp |

## Interpretation

1. **DEC-rule (I)** dominates urgency (D) and event-triggered (E) on OT with fewer bytes (development evidence).
2. Against full-comm (B): OT statistically compatible / slight point gain; **~84% peer-byte reduction**.
3. Against no-comm (A): small aggregate gain; **CI includes 0**; conflict@0 is adverse.
4. **C random_matched** invalid this run (0 bytes) — do not use as matched-budget control until fixed.
5. **No learned candidate trained** → route **L unavailable**.

## Route selection (predeclared §10 rule applied after seeing development data)

**Selected: `READY_FOR_STAGE03_R`** — rule/optimization-centered.

Primary Stage-03 claim family: DEC-rule improves OT–bytes Pareto vs strongest conventional selective gates (D/E) and preserves service vs full-comm at substantially lower attempted peer bytes.  
**Not claimed:** conflict@0 selective superiority; learning contribution; C matched-budget fairness (C broken).

Learning remains a documented **negative/not-run** ablation for Stage 03 (no J checkpoint).

> **Status of the v1 route selection above: SUPERSEDED.** Prompt 02 §10 requires the mandatory learning ablation and equal-budget comparisons before a route is chosen. Neither existed when R was selected, so the selection is withdrawn. Stage 02 is now `BLOCKED` (see `STAGE02_HANDOFF.md`). The v1 rows, summary, and tables are kept unchanged as evidence.

---

# Development results v2 (DC-01 repair of control C)

**Run ID:** `stage02_dev_pilot_v2` (merged from per-regime processes; see `scripts/research_v2/merge_dev_v2.py`).
**Split:** `research_v2/dev` only. **Jobs:** 576/576, 0 failed.
**Rows SHA-256:** `e41099de24309b10af48afd80d9d9912a55dd223c7403e9ed9d433695867d378`.
**Control C budget:** `configs/research_v2/matched_budget_registry.json` (calibrated on `research_v2/val`, `stage02_val_calibration_v1`, 160/160 jobs, 0 failed). Design change: `STAGE02_DESIGN_CHANGES.md` DC-01.

**Consistency check.** The 480 non-C rows (A, B, D, E, I) reproduce v1 exactly: 0 on-time mismatches and 0 byte mismatches. The parallel split did not change any non-C outcome.

## Means over 96 keys (4 regimes × 12 episodes × 2 delays)

| Method | Mean OT | Mean bid bytes |
|---|---|---|
| v2_A_no_comm | 0.7454 | 0 |
| v2_B_full_comm | 0.7479 | 331,152 |
| v2_C_random_matched (byte-matched to I) | 0.7405 | 25,808 |
| v2_D_urgency_gate | 0.7395 | 112,078 |
| v2_E_event | 0.7398 | 63,868 |
| **v2_I_dec_rule** | **0.7514** | **25,241** |

C now sends: C/I byte ratio = 1.02 (ratio of sums). The v1 zero-send failure is fixed.

## Paired contrasts, I minus X (scenario-key bootstrap, 10,000 resamples)

| Contrast | Mean ΔOT | 95% CI | Reading |
|---|---|---|---|
| I − A (no comm) | +0.60 pp | [−0.06, +1.30] | **not significant** |
| I − B (full comm) | +0.35 pp | [−0.52, +1.27] | not significant |
| I − C (byte-matched random) | **+1.09 pp** | **[+0.32, +1.88]** | selectivity helps at equal bytes |
| I − D (urgency) | +1.19 pp | [+0.15, +2.37] | D uses 4.4× I's bytes |
| I − E (event) | +1.15 pp | [+0.29, +2.04] | E uses 2.5× I's bytes |

## Byte estimands (two are reported, they differ)

| Estimand | I / B |
|---|---|
| Ratio of sums (total bytes) | **0.076** |
| Mean of per-key ratios (the v1 and Stage 03 `0.16` figure) | 0.162 |

The v1 `0.16` is a mean of per-key ratios, not a total-byte ratio. Any byte claim must name its estimand. The 0.16 figure is not wrong as a per-key mean, but it is not a total reduction.

## Breakdown (`scripts/research_v2/dev_v2_breakdown.py`, `breakdown.json`)

| Regime | I−A | I−B | I−C | I−D | I−E |
|---|---|---|---|---|---|
| baseline | −0.35 | +2.08 | +0.35 | +3.47 [+0.35, +7.29] | +2.08 |
| conflict_dense | +0.69 | −1.04 | +0.52 | 0.00 | +0.87 |
| peak_stress | +0.52 | +0.63 | +1.56 | +1.15 | +1.67 [0.00, +3.44] |
| tight_windows | **+1.53 [+0.56, +2.64]** | −0.28 | **+1.94 [+0.69, +3.19]** | +0.14 | 0.00 |

By delay: at delay 0, I−B = −0.78 and I−C = +0.12 (neither significant). At delay 30, I−B = +1.48 [+0.02, +3.00], I−C = +2.07 [+0.99, +3.18], I−D = +2.99 [+1.27, +4.93], I−E = +2.92 [+1.60, +4.31].

Per-regime CIs use 24 keys each and are exploratory. They are not multiplicity-corrected.

## What this changes

1. **Selectivity is supported at matched bytes.** I beats the byte-matched random control C overall (+1.09 pp, CI > 0), and in tight_windows and at delay 30. This is the first fair equal-budget comparison, and it is positive.
2. **Value of communication over no communication is not established.** I−A = +0.60 pp, CI includes 0. The earlier "I beats A" framing must not be claimed.
3. **I−D and I−E compare at unequal bytes.** D and E send 4.4× and 2.5× I's bytes. Their OT gap is therefore not a budget-matched result. A matched D/E sweep (`configs/research_v2/method_registry.json` budget grid) is still required.
4. **Conflict_dense does not favour I over full comm.** I−B = −1.04 pp (CI includes 0). The earlier "conflict@0 adverse" note is retained.
5. **Learning is still absent.** No J checkpoint exists, so any route claim about whether learning adds value is untested.

## Not yet done in Stage 02 (open items)

- DEC-learned (J) not trained. Learned-gate ablations K and L not run.
- Matched-budget sweep for D and E (budget grid 0–100%).
- Exact tiny-instance suite (§2.3) and charging study (§3.3) not run.
- Central RH/ALNS reference (M) and the prior-art baselines (CBBA, AC-DMTA, ETCNet) not implemented.
- Stage 02 route selection is withdrawn pending the learning ablation (see `STAGE02_HANDOFF.md`).

---

# Development results — DEC-learned candidate J (DC-02 / DC-02a)

**Run IDs:** `stage02_dec_learned_v1` (prepare + train + select); `stage02_dev_J_v1` (development evaluation).
**Design:** `STAGE02_DESIGN_CHANGES.md` DC-02 and DC-02a.
**Training:** 5 seeds, lock-step; 40 REINFORCE updates × 8 episodes = **320 learned episodes per seed** (compute-limited; Prompt 02 target is ≥2000). Behaviour-cloning init from the DEC rule's own decisions (8822 gate decisions, send rate 0.505). Validation checkpoints at iterations 0, 20, 40 on the first 10 episodes per regime of `research_v2/val` (80 items). Selection rule: max validation mean reward; ties to fewer bytes, then earlier iteration. Confirmatory bank not touched.

## Training diagnostics

| Seed | Selected it | Val OT | Val bytes | Val reward |
|---|---|---|---|---|
| 0 | 40 | 0.7518 | 11,847 | 0.7494 |
| 1 | 20 | 0.7518 | 11,847 | 0.7494 |
| 2 | 40 | 0.7518 | 11,847 | 0.7494 |
| 3 | 0 | 0.7518 | 12,171 | 0.7493 |
| 4 | 0 | 0.7518 | 11,847 | 0.7494 |

- Behaviour-cloning accuracy vs the rule's gate decisions: ≈ 0.78 (ceiling expected: the rule's hash-based 1-in-3 fallback is not recoverable from the features).
- Weight L2 change from BC init to it 40 (seed 0): **0.19**. Greedy OT is identical across all checkpoints; only a few hundred bytes move.
- Across-seed SD of development OT: **0.00023**. The five seeds collapse to essentially the same policy. Independence of training seeds is weak under this bootstrap BC init.

**Conclusion on learning:** REINFORCE did not improve the gate. Selected checkpoints are the BC greedy approximation of the rule, with at most a tiny byte change.

## Development evaluation (`stage02_dev_J_v1`, 5 seeds × 96 keys = 480 rows)

Rows SHA-256: `3ac71b1df31c648b83638bfb87bb0001e93aa423a69200e57dc3bc44f34db09d`.
Analysis: crossed bootstrap over (seeds, keys), 10,000 draws, seed 0 (`analyze_dev_J.py`).

| Method | Mean OT | Mean bytes |
|---|---|---|
| J (pooled over 5 seeds) | 0.7473 | 12,391 |
| I (DEC-rule) | 0.7514 | 25,241 |
| A | 0.7454 | 0 |
| B | 0.7479 | 331,152 |
| C (matched to I) | 0.7405 | 25,808 |
| D | 0.7395 | 112,078 |
| E | 0.7398 | 63,868 |

## Paired contrasts, J minus X (crossed bootstrap)

| Contrast | Mean ΔOT | 95% CI | Reading |
|---|---|---|---|
| J − I (DEC-rule) | **−0.41 pp** | **[−0.90, +0.04]** | learning does not beat the rule |
| J − A | +0.19 pp | [−0.47, +0.90] | not significant |
| J − B | −0.06 pp | [−0.87, +0.78] | indistinguishable on OT |
| J − C | +0.69 pp | [−0.02, +1.42] | CI includes 0; C was matched to I's bytes, not J's |
| J − D | +0.78 pp | [−0.15, +1.89] | CI includes 0; unequal bytes |
| J − E | +0.75 pp | [−0.04, +1.58] | CI includes 0; unequal bytes |

## What this changes for route selection

1. **Route L is closed.** Learning does not add value over the DEC-rule. The learned gate is a near-identical BC greedy approximation that loses ≈ 0.4 pp OT while using about half of I's bytes (because the hash-based 1-in-3 fallback is replaced by a deterministic threshold, not because of REINFORCE).
2. **Route R remains the only non-negative candidate path**, supported by the earlier I vs matched-bytes C result (+1.09 pp). Limitations remain: D and E are not budget-matched; prior-art baselines are missing; tiny-instance suite and charging study are missing; J training is compute-limited; training seeds are nearly identical.
3. **Route N** would apply if I vs C were withdrawn. It is not.

## Artifacts

- `data/casablanca/online_results/research_v2/stage02_dec_learned_v1/{train_rule_cache,bc_dataset.npz,train_seed0..4,selected_checkpoints}.json`
- `data/casablanca/online_results/research_v2/stage02_dev_J_v1/{rows,analysis}.json`
- Logs: `reports/research_v2/logs/dec_learned_{prepare,train,dev}.log`
