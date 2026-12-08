# Development protocol v2 — registered before continuation jobs

**Registered:** 2026-12-07 (Prompt 04 mandatory continuation)  
**Supersedes for new jobs:** exploratory `corrective_dev_pilot_v1` remains labeled exploratory evidence.

## Design (fixed before execution)

| Item | Choice |
|---|---|
| Split | `research_v2/corrective_dev` (33M bank); never confirmatory |
| Pairing | DC-C01: staging/sim seeds independent of method; init_fleet_hash must match within cell |
| Primary estimand | Mean OT_all per base scenario; cluster (regime, episode_index) across delays |
| Practical threshold | 2 pp OT (predeclared) |
| Multiplicity | Hierarchy: (1) V2−V1 / value−A communication; (2) causal−legacy timing; (3) value−causal; (4) matched C/D/E |
| Mechanism first | V0–V4 + placebo/nosend on tiny + diagnostic Casablanca before broad matrix |
| Precision extension | One fixed extension only if mechanism diagnostic cannot separate ≥2 pp from 0: **4 regimes × 8 episodes × delays {0,30} × methods {A, C_matched, causal, value, cbba, ac_dmta, periodic, central_rh}** = 512 jobs. Stop after this; no sequential sample inflation. |
| Matched budgets | Val-only registry `configs/research_v2/matched_budget_registry.json` (rebuilt from DC-C01 val rows if available) |
| Charging | Separate synthetic enum + fixed-target sweep; no RL |

## Jobs in this registration

1. `corrective_mechanism_v1` — V0–V4 (+ablations) tiny + 2×baseline Casablanca diagnostic  
2. `corrective_charging_v1` — enum + synthetic fixed/adaptive/V3  
3. `corrective_baselines_v1` — bounded fair comparators (if launched)  
4. Clustered reanalysis of `corrective_dev_pilot_v1` (no new scenarios)

## Stop rules

- If real peer vs placebo/nosend shows 0 OT gain and assignment changes do not improve service → do not claim communication value.  
- If causal−legacy remains the only ≥~1 pp effect and value≈causal → optimization/timing note, not communication.  
- Learning route remains closed unless DEC-Value shows incremental value.
