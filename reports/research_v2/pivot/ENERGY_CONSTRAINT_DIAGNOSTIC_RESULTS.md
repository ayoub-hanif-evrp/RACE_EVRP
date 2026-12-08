# Energy-constraint diagnostic results

**Run:** `energy_diag_v1` (258/258 ok, 0 failed, wall ≈ 3282 s)  
**Protocol:** `ENERGY_DIAGNOSTIC_PROTOCOL_FROZEN.json`  
**Bank:** `research_v2/energy_diag` (34M)  
**Tiny cases:** 6/6 PASS (`energy_opportunity_cases.py`)  
**Decision input for:** `PIVOT_DIAGNOSTIC_GATE.json`

## 1. Matrix executed

| Block | Jobs | delay | SOC | Energy tier |
|---|---:|---|---|---|
| primary | 216 | 0 | 0.20/0.35/0.85 | nominal (200 Wh/km, 22 kW) |
| stress_overlay | 36 | 0 | 0.20 | stressed (280 Wh/km, 11 kW) |
| historical_subset | 6 | 0 | 0.35 | race_rh / postdecision / central_rh |

## 2. Scenario stress vs policy outcomes

| Block | mean OT | mean planned_energy_rej | scenario_stress flags | loose policy_bind flags |
|---|---:|---:|---:|---:|
| primary | 0.829 | 0.014 | 120/216 (ex ante score) | 3 |
| stress_overlay | 0.608 | 0.000 | 36/36 | 0 |

Hard insertion energy-rejects are **rare**. Stress mainly lowers OT via slower charge / higher consumption (time–energy), not via mass stranding.

SOC gradient (primary, all methods pooled): SOC0.20 OT **0.782** → 0.35 **0.817** → 0.85 **0.887**.

## 3. Method means (all cells containing that method)

| Method | n | mean OT | mean energy_rej |
|---|---:|---:|---:|
| imm_fixed_0.5 | 36 | **0.876** | 0 |
| race_A_readiness_0.7 | 36 | 0.850 | 0.08 |
| imm_fixed_0.7 | 48 | 0.826 | 0 |
| sf_rh_charge_0.7 | 48 | 0.816 | 0 |
| imm_fixed_1.0 | 36 | 0.750 | 0 |
| adaptive_headroom (target 1.0) | 48 | 0.686 | 0 |
| race_rh (hist n=2) | 2 | 0.913 | 0 |
| central_rh (hist n=2) | 2 | 0.900 | 0 |
| race_postdecision (hist n=2) | 2 | 0.650 | 0 |

**Privileges:** greedy/SF/central/RH/PD = full info; race_A = restricted no-comm.

## 4. Clustered paired contrasts (pp OT)

Primary, cluster = (regime, episode), average over SOC:

| Contrast | n_clusters | mean Δ | 95% CI | W/T/L |
|---|---:|---:|---|---|
| adaptive − imm_0.7 | 12 | **−8.01** | [−11.3, −4.5] | 0/4/8 |
| sf_rh − imm_0.7 | 12 | −0.97 | [−2.20, +0.07] | 1/8/3 |
| adaptive − imm_1.0 | 12 | +3.17 | [+0.86, +5.83] | 6/4/2 |
| imm_0.7 − imm_0.5 | 12 | **−1.46** | [−2.52, −0.42] | 1/5/6 |
| sf_rh − adaptive | 12 | **+7.04** | [+3.70, +10.3] | 8/4/0 |
| race_A − imm_0.7 | 12 | −1.16 | [−2.06, −0.32] | 1/6/5 |

Stress overlay (SOC 0.20 only):

| Contrast | mean Δ | 95% CI |
|---|---:|---|
| adaptive − imm_0.7 | **−31.7** | [−34.0, −29.4] |
| sf_rh − imm_0.7 | −0.90 | [−2.36, +0.42] |

Low SOC primary: adaptive − imm_0.7 = **−13.0** [−18.1, −7.4].

## 5. Practical 2 pp threshold

Charge-target choice exceeds 2 pp often (0.5 vs 0.7; 0.7 vs adaptive/full). SF-RH vs imm_0.7 does **not** clear 2 pp with CI excluding 0.

## 6. Interpretation

1. **Avoidable charging-related service loss is real:** aggressive full / adaptive-to-full charging harms OT vs fixed 0.5–0.7, especially under stress/low SOC.  
2. **Hard energy infeasibility is not the main failure mode** in this bank (rejects ≈ 0).  
3. **Existing RH / SF-RH do not dominate** competent fixed partial charging on the primary matrix.  
4. Historical PD remains weak (n=2 exploratory). Race_rh/central look strong on n=2 only — not confirmatory.

## 7. Ledger / wait notes

- `sim.ledger.peer_bid_attempted_bytes` matches `n_bid_attempted_bytes` on synthetic full-comm check.  
- Shared BID_ASSIGN wait = min over vehicle local witnesses (centralized registry timer).
