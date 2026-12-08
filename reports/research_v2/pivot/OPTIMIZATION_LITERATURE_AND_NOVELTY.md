# Optimization literature and novelty (pivot)

**Access date:** 2026-12-08. Full IEEE HTML often paywalled; status recorded honestly. No novelty PASS on abstract-only comparison.

## 1. Chao Wang group (targeted)

| DOI | Access | Core technical content (as accessed) | Adapt / reject |
|---|---|---|---|
| 10.1109/TVT.2026.3665950 | Abstract + UK scholars abstract (Wang, Zhang, Wang; TVT 75(7):12707–12719) | Adaptive compatibility from time windows; dynamic heuristic-enhanced attention over typed nodes for EVRPTW | **Adapt:** typed constraint-aware candidate features (slack, energy, node role). **Reject:** Transformer / attention architecture |
| 10.1109/TASE.2025.3617650 | Abstract-level | Offline generalization + fast online construction under limited compute | **Adapt:** offline causal templates / opportunity tables for EO-Lookahead; runtime caps. **Reject:** empirical Casablanca demand claim |
| 10.1109/TETCI.2024.3444698 | Abstract + DOI landing (Wang, Cao, Jiang, Xiang, Zhang) | DRL selects ALNS destroy/repair **and charging strategies** from search state; strong on <100 customers | **Adapt:** discrete charging strategy menu + state-dependent operator choice without DRL. **Reject:** mandatory DRL-ALNS |
| 10.1109/TTE.2024.3443515 | Abstract/metadata | Surrogate-accelerated EA for EVRP | **Adapt later:** surrogate screening of expensive charge/route alternatives (EO-Surrogate only if lookahead earns value). **Reject** as first design |
| 10.1109/TTE.2025.3574546 | Abstract/metadata | Attention-enhanced DRL EV routing | **Reject** architecture for this pivot |

## 2. ADP / anticipatory routing (mandatory)

| Source | Access | Relevance | Threat / adaptation |
|---|---|---|---|
| Ulmer et al., offline–online ADP, TS 2017 (10.1287/trsc.2017.0767); author PDF used | Substantial methods text (post-decision VFA + rollout) | Post-decision state value; offline VFA + online rollout | **Central novelty threat** to any EO post-decision value. RACE postdecision already failed experimentally vs charge-aware greedy. EO must differ by **nonlinear depot charging + irreversible registry commitments + multi-vehicle energy opportunity**, not rename Ulmer |
| Ulmer time-budgeting ADP (10.1287/trsc.2016.0719) | Known DOI; prior RACE citations | Temporal budget VFA | Same threat family |
| Goodson et al. rollout VRPSDL | Author PDF accessed | Pre/post-decision rollout variants | EO-Lookahead must declare difference vs one-step RACE rollout (Stage 4A FAIL) |
| Route-based MDP framework (Ulmer/Goodson/Mattfeld/Thomas) | Author PDF accessed | Modeling language for dynamic routing | Use for formulation clarity; not a code transplant |

## 3. Charging / EVRP optimization

| Source | Note |
|---|---|
| Froger et al. 2019; Montoya et al. 2017 | Nonlinear charging formulations — established; use as independent charge references, not novelty |
| Dynamic EVRP with TW surveys / recent heuristics | Joint routing–charging under uncertainty is active; originality must be problem-specific (online Casablanca pickup, depot-only NL charge, local info) |

## 4. Novelty register (honest)

| Claim type | Status |
|---|---|
| Selective peer communication as primary contribution | **Suspended** (DEV_NEGATIVE_N) |
| Generic post-decision ADP | **Established** (Ulmer); RACE-PD already failed |
| Generic RH / ALNS EVRP | **Established**; RACE-RH negative control |
| Constraint-aware local scoring + discrete charge menu | **Adaptation** of Wang ideas without attention/DRL |
| Offline opportunity table → online EO-Rule/Lookahead under irreversible commitments + NL charge | **Potential original** only if diagnostics show binding energy headroom **and** method beats SF-RH / charge-aware greedy / central RH |
| EO-Surrogate / Transformers / MARL | **Out of scope** until deterministic EO earns value |

**Unresolved:** full-text Wang IEEE articles still LIMITED for fine algorithmic claims; novelty cannot be PASS until full texts or a clear experimental differentiation from Ulmer + Wang menus is shown.

## 5. What we will not claim

- That RACE-EO is novel merely by renaming postdecision or RH.  
- That attention/DRL from Wang papers is required.  
- That communication mechanisms are the primary contribution.
