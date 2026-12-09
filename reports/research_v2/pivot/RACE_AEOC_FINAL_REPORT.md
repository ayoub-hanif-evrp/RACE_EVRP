# RACE-AEOC Final Development Report

## Verdict

**RACE-AEOC does not outperform competent fixed-target greedy charging.**  
Per the final stopping rule: stop inventing methods; recommend the strongest defensible operational method.

| Method | Mean OT | Δ vs strongest (base-clustered) | 95% CI | W/T/L | wall s |
|---|---:|---:|---|---|---:|
| **greedy_fixed_0.3** | **0.7543** | 0 | — | — | 10.3 |
| greedy_fixed_0.5 | 0.7511 | −0.0031 | [−0.012, +0.007] | 6/10/14 | 10.7 |
| **aeoc_C** | 0.7462 | −0.0081 | [−0.017, +0.002] | 4/8/18 | 58.3 |
| adaptive_headroom | 0.7019 | −0.052 | [−0.077, −0.029] | 2/13/15 | 10.4 |
| greedy_fixed_0.7 | 0.6984 | −0.056 | [−0.089, −0.025] | 9/6/15 | 10.1 |
| eo_det (prior EO) | 0.6732 | −0.081 | [−0.112, −0.052] | 1/8/21 | 15.2 |

- **30 independent base scenarios** × 3 conditions (nominal / stressed_energy / slow_charge) × 6 methods = **540/540** jobs, 0 failures, 0 strandings.
- Inference: paired differences averaged within base scenario across conditions (not 90 pseudo-independent cells).
- Target (+2 pp) **not met**. No material AEOC gain under stress/slow charge.

## Algorithm (what was tested)

**Backbone:** full-info greedy insertion (assignments unchanged).

**AEOC charging only:**

- **A:** context-adaptive target from causal features (SOC, urgency, slack, kW, consumption).
- **B:** incumbent-preserving comparison of defer vs charge targets on announced demand (Hungarian/local fleet serviceability; identical score definition).
- **C:** B + adaptive prior + CRN future scenarios (same futures for every alternative).

Incumbent = fixed 30% (validation-strongest). Replace only with estimated service advantage > margin.

## Screening (val bank)

- A worse than fixed 30%.
- B identical to fixed 30%.
- C only survivor for final (weak stressed-cell signal on screen; not confirmed at n=30).

## EO fixes applied

In `race_eo.py`: same futures for all actions; default local serviceability; optional true max-weight matching (Hungarian). Historical EO remains inferior to fixed charging.

## Condition detail (final)

- **nominal:** methods ≈ tied (~0.784); AEOC no degradation.
- **slow_charge:** fixed 30% best (0.769); AEOC 0.755.
- **stressed_energy:** fixed 50% best (0.716); fixed 30% 0.710; AEOC 0.699.

## Recommended method

**Greedy insertion + fixed SOC target 0.30**, with **0.50** retained as the energy-stress comparator / optional validation-selected alternative.

Do **not** claim AEOC/EO methodological novelty. The defensible contribution is an honest comparative study of charging policies under dynamic EVRP with nonlinear charging, showing that simple fixed partial charging dominates more elaborate opportunity controllers in this setting.

## Publication recommendation

Comparative / negative-result paper framing: charging-policy benchmark under causal online EVRP constraints; document failure modes of anticipatory/opportunity controllers vs tuned fixed targets. Independent confirmatory evaluation still required before journal claims; no Stage 03 run here.

## Artifacts

- `src/race_casablanca/policies/race_aeoc.py`
- `scripts/research_v2/eval_race_aeoc.py`, `eval_race_aeoc_final.py`
- Screen: `data/.../aeoc_screen_v1`, `aeoc_screen_v2`
- Final: `data/.../aeoc_final_v1/{protocol,rows,summary}.json`
