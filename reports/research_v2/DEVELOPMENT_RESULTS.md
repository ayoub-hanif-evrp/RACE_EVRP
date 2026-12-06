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
