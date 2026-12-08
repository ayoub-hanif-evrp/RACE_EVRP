# Optimization literature and novelty v2

**Access date:** 2026-12-08. Honest access status. No originality claim for generic ADP/rollout/charging.

## 1. Critical missing work (reviewer)

### Basso, Kulcsár, Sánchez-Díaz, Qu (2022) — TRE 157:102496

- **DOI:** 10.1016/j.tre.2021.102496  
- **OA:** Chalmers fulltext PDF accessed (`research.chalmers.se/publication/527406/file/527406_Fulltext.pdf`)  
- **Problem:** DS-EVRP — dynamic stochastic requests + uncertain energy; **single** EV; depot return; charging along route.  
- **Objective:** minimize expected **energy** with **safe** depletion risk (chance constraints), not maximize on-time pickups under TW.  
- **Method:** offline MC → tabular VFA / safe Q-learning + rollout-guided training; online anticipatory routing & charging.  
- **Novelty threat:** **Direct** to “offline value + online anticipatory routing/charging for dynamic EV with stochastic demand.”  
- **Differentiation needed for RACE-EO (if any):** multi-vehicle Casablanca **pickup TW** service maximization; **depot-only nonlinear** charging; **irreversible registry commitments**; energy **opportunity vs service**, not energy-min primary. Until demonstrated experimentally, novelty **unestablished**.

## 2. Ulmer ADP line

| Paper | DOI | Access | Relevance |
|---|---|---|---|
| Offline–Online ADP | 10.1287/trsc.2017.0767 | Author PDF previously accessed | Offline VFA + online rollout — **established** |
| Budgeting Time | 10.1287/trsc.2016.0719 | DOI known / prior RACE cites | Remaining-time service capacity — **established** |

RACE postdecision already failed vs charge-aware greedy; EO must not rename these.

## 3. Balancing resources (2024)

- **DOI:** 10.1007/s00291-024-00747-1 (OR Spectrum)  
- **Access:** Springer abstract + substantial HTML abstract/body excerpts  
- **Content:** Balance efficient vs flexible initial routing; VFAs with workload features for stochastic late requests (non-EV focus).  
- **Threat:** Fleet resource / workload aggregation for dynamic requests.  
- **Gap:** Not NL charging / EV energy opportunity under TW pickups.

## 4. Two-stage battery recharge / dial-a-ride

- **PMC:** PMC8136635; PLOS ONE 10.1371/journal.pone.0251582; arXiv 2010.01541 accessed  
- **Content:** Charge scheduling + vehicle–charger assignment; charging **unavailability** / queue delays; cost/waiting minimization.  
- **Threat:** Explicit charging opportunity costs and unavailability.  
- **Gap:** Different service model (DARP), charger queues; not our depot-only NL Casablanca pickup.

## 5. Chao Wang (continued)

Still primarily **abstract-level** IEEE access this cycle. Adapt: constraint-aware scoring, charge strategy **menus**, offline→online templates. Reject: Transformers/DRL-as-mandatory.

## 6. Novelty verdict (honest)

| Statement | Status |
|---|---|
| Generic offline VFA + online rollout | **Not novel** (Ulmer) |
| Safe/anticipatory EV routing under stochastic energy | **Not novel** (Basso et al. 2022) |
| Adaptive / partial charging | **Not novel** alone (Froger/Montoya; prior RACE 4B) |
| Multi-vehicle online TW pickup + irreversible commitments + depot NL charge with **demonstrated avoidable energy-service loss** vs strong charge-aware RH/greedy | **Open empirical question** — may support a scoped contribution **if** diagnostics show headroom; otherwise novelty remains **unestablished** |

**Do not** claim originality from combining charging + online routing + value estimation without a precise gap relative to Basso + Ulmer + Wang menus.
