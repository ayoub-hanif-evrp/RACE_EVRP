# Energy-constraint diagnostic plan (before RACE-EO implementation)

**Status:** REGISTERED plan — execute only after pivot gate review.  
**Bank:** new development namespace `research_v2/energy_diag` (master seed TBD, **not** confirmatory 32M).  
**Pairing:** DC-C01 exogenous streams; identical init fleet hash across methods.

## 1. Why current negatives do not settle energy opportunity

- Corrective pilots set `energy_binding=False` (`eval_dev_pilot.py`).  
- Charging study Casablanca rows empty; synthetics all 100% OT.  
- V3 never exercised proactive charge-vs-commit competition (CC-02).  
- Initial SOC alone ≠ binding energy: must observe **reject / charge-miss / reserve pressure** counters.

## 2. Diagnostic factors (explicit ranges)

| Factor | Low | Mid | High | Justification |
|---|---|---|---|---|
| Initial SOC | 0.20 | 0.35 | 0.85 | Matches historical Stage 4A/5 peak SOC35; mid = prior default |
| Usable battery kWh | 28 | 40 | 40 | Mild capacity stress; keep consumption model fixed unless noted |
| Consumption Wh/km | 200 | 200 | 280 | High = binding travel energy without inventing unreal cities |
| Peak charge kW | 11 | 22 | 22 | Slower charge prolongs depot dwell |
| Request intensity | baseline | peak_stress | peak_stress×1.0 | Use existing regimes; no new confirmatory bank |
| TW tightness | baseline | tight_windows | tight_windows | Existing generator |
| Fleet size / utilization | 3/24-ish | 5/40 | 3/tight | Proportional to historical scales |
| Depot accessibility | default | default | +detour marker if available | Only if graph support exists; else disclose unlimited depot capacity |

Unrealistic “always stranded” SOC≪reserve **excluded** except as a labeled stress probe (max 2 episodes).

## 3. Bindingness metrics (required)

Per episode, log:

- `n_energy_infeasible_insertions` / `n_energy_reject_events`
- `n_charge_then_miss` (serve miss after charge dwell)
- `charge_time_s_total`, `n_charge_events`
- `min_energy_flex_kwh` over decisions; fraction of decisions with flex < threshold
- `n_commit_blocks_future` diagnostic (optional counterfactual: if deferred/charged, would later request have been served?) — only with causal samples, no realized future leak
- OT_all, served, travel_s, terminal SOC

**Binding episode definition (predeclared):** at least one of (energy reject ≥1, charge-then-miss ≥1, mean flex below reserve headroom on ≥20% of claim attempts).

## 4. Methods to compare **before** designing EO

Same scenarios, energy-active matrix:

1. Immediate feasible insertion + fixed charge targets {0.5, 0.7, 1.0}  
2. Genuine `ChargingController(mode="adaptive_headroom")` (not fixed-0.7 mislabel)  
3. Service-first RH (+ optional charge DP)  
4. Race RH / Race postdecision as **negative controls**  
5. Central full-info RH with charge menu  
6. No-comm RaceCooperative readiness (historical A)

Communication-selective methods are **secondary baselines only**.

## 5. Exact / oracle references

- Toy enum: `exact/charge_commit_enum.py` instances A–C (partial vs full; serve-before-charge).  
- Tiny line-graph energy-reversal cases already in `tiny_mechanism_suite` case 06–08.  
- Clairvoyant offline plan on ≤4 requests: **privileged diagnostic**, labeled not fair competitor.

## 6. Headroom question

Report, for binding vs non-binding strata:

- Gap between strongest existing method and clairvoyant tiny upper reference (where available).  
- Gap between fixed-0.7 and adaptive_headroom.  
- Gap between immediate insertion and SF-RH / central RH.

**Stop rule:** If binding strata are rare (<10% of planned episodes under justified ranges) or headroom vs SF-RH/central RH < 2 pp OT with overlapping CIs, do **not** claim an energy-opportunity research opportunity; revise ranges once with documented justification or return negative for EO route.

## 7. Budget (diagnostic only)

- Max **4 regimes × 6 episodes × 2 SOC × 3 charge policies × 2 delays** ≈ 288 jobs before EO code.  
- Wall-clock ceiling: one overnight run (~4 workers).  
- No MARL. No confirmatory seeds.

## 8. Deliverable after diagnostic

`ENERGY_CONSTRAINT_DIAGNOSTIC_RESULTS.md` + rows under `data/.../energy_diag_v1/` — **not** started until gate review.
