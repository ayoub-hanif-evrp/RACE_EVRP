# RACE-CARL Development Report

## Cleanup
Deleted project `__pycache__`, `.pytest_cache`, and redundant pytest/env log dumps under `reports/research_v2/`.  
**Preserved** historical experiment archives (EO/AEOC/energy_diag/DEC) and baseline policies for comparison.

## Method
**RACE-CARL** — Counterfactual Advantage Residual Learning over greedy+fixed-30% incumbent.

- Candidate menu: alternate claims, charge targets, defer-charge, 2-vehicle charge/claim pairs.
- Labels: fork rollouts with CRN futures → \(A \approx Q(a)-Q(a^0)\); pairwise \(I_{ij}\) for coordinated deviations.
- Model: shared MLP individual head \(f_\theta\) + pairwise head \(g_\theta\).
- Online: maximize estimated advantage; **fallback to incumbent** unless score ≥ margin.
- Architecture: coordinator-assisted (not strict CTDE).

## Headroom (gate)
Decision-level held-out forks: **21%** beneficial alternatives (mostly **assignment**).  
Charge-only rarely helps. Naive one-step episode policy did not beat greedy.

## Results

### Multi-seed offline CARL (`carl_dev_v1`, 3 seeds × 8 eval episodes)
| Method | Mean OT | Δ vs greedy 0.3 |
|---|---:|---:|
| greedy_0.3 | ~0.72–0.73 | — |
| **CARL** | lower | **−0.83 pp** mean across seeds |
| CARL no-fallback | ~tied/slightly worse | ~−0.2 pp |
| eo_det / aeoc_C (seed0) | worse than greedy | negative |

Decision: **`CARL_NOT_BETTER_THAN_GREEDY`**

### Phase-B bootstrap (on-policy labels → retrain, 8 episodes)
| Method | Mean OT | Δ |
|---|---:|---:|
| greedy_0.3 | 0.734 | — |
| CARL offline | 0.727 | −0.73 pp |
| CARL phaseB | 0.736 | **+0.21 pp** |

Phase-B does **not** meet the +2 pp target. Ranking accuracy remains weak (~0.52–0.78). Zero strandings.

## Ablations
- Without fallback: no clear gain; can be unstable.
- Pairwise labels collected but online pair scoring still limited; main failures are assignment residual selection errors.
- RL-style bootstrap helped slightly vs offline-only but far from competitive.

## Novelty assessment
Counterfactual residual MARL / coordination graphs / rollout SPI are established. Current CARL implementation does **not** yet demonstrate a distinctive empirical advantage over tuned greedy partial charging. Treat as an open research direction with validated headroom but unsolved credit/selection problem.

## Recommended method (development)
**Greedy insertion + fixed SOC 0.30** (keep 0.50 for energy-stress comparisons).

## Artifacts
- `src/race_casablanca/marl/carl.py`, `carl_headroom.py`, `carl_model.py`
- `scripts/research_v2/train_eval_carl.py`, `train_carl_phaseB.py`, `eval_carl_headroom.py`
- `data/.../carl_headroom_v1/`, `carl_dev_v1/`, `carl_offline_v1/`

## Still incomplete vs full top-tier checklist
Faithful GMIX/QMIX/MAPPO same-action-space bakeoff at scale; ≥5 long-budget seeds; larger generalization matrices; formal SPI-style bounds. Not blocking the current negative development conclusion versus greedy.
