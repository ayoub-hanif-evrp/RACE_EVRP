# Proposed development protocol (RACE-EO pivot)

**Registered before any EO implementation or large matrix.**  
**Stop:** Independent review of pivot deliverables required before coding EO-Rule beyond stubs.

## 1. Candidates (ordered)

| ID | Method | When allowed |
|---|---|---|
| EO-Rule | Deterministic energy-opportunity controller | After gate PASS + energy diagnostic shows binding headroom |
| EO-Lookahead | Bounded causal rollout value | Only if EO-Rule earns practical gain or diagnostic proves myopic EO insufficient |
| EO-Surrogate | Offline \(\hat{V}\) approx | Only if EO-Lookahead earns gain |
| Comm-* | Historical selective/peer methods | Secondary baselines only |

Max **two** methodological revisions for EO-Rule this cycle; then stop.

## 2. Baselines (mandatory)

- Immediate feasible insertion (no-comm)  
- Fixed-target charging {0.5, 0.7, 1.0}  
- Genuine `adaptive_headroom` charging  
- Service-first RH (± charge DP)  
- Race RH (negative control)  
- Race postdecision (negative control)  
- Central full-info RH with charge menu  
- Exact/clairvoyant on tiny instances (privileged diagnostic)

## 3. Banks

| Bank | Use |
|---|---|
| `research_v2/energy_diag` | Bindingness + baseline headroom (plan) |
| `research_v2/eo_dev` | EO development (fresh; not confirmatory) |
| `research_v2/val` | Hyperparameters / \(\lambda\) only |
| Confirmatory 32M | **Forbidden** |

## 4. Metrics

- Primary: OT_all (scenario-clustered mean)  
- Secondary: served, charge_time_s, energy rejects, reserve pressure, wall_s p50/p95  
- Practical threshold: **2 pp** OT (predeclared)  
- Multiplicity: hierarchical — (1) EO vs strongest charge-aware local; (2) EO vs SF-RH; (3) EO vs central RH

## 5. Statistics

Paired differences; cluster by base scenario across delay/SOC/binding axes; bootstrap clusters; wins/ties/losses; no subgroup shopping.

## 6. Compute budget

| Phase | Cap |
|---|---|
| Energy diagnostic | ≤288 jobs (see ENERGY_CONSTRAINT_DIAGNOSTIC_PLAN) |
| EO-Rule tiny validation | ≤12 exact cases + unit tests |
| EO-Rule pilot | ≤4 regimes × 8 eps × 2 delays × ≤6 methods before revision |
| Lookahead / surrogate | Blocked until EO-Rule earns |

## 7. Stop conditions

- Energy diagnostic: no binding headroom → **negative for EO route**  
- EO-Rule fails tiny \(\arg\max\) tests → repair or negative  
- EO-Rule ≤ baselines within 2 pp on binding strata → report limitation; at most one registered revision  
- Still no gain → **DEV_NEGATIVE_N** for optimization-centered EO; do not invent another mechanism this cycle

## 8. Correctness prerequisites (this gate)

- Ledger evaluator uses `sim.ledger` (done)  
- Shared wait uses min over vehicle witnesses (done)  
- Claim ledger corrections published (done)  
- Historical failure analysis published (done)
