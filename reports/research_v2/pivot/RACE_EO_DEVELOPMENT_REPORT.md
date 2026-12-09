# RACE-EO Development Report

**Commit context:** method implementation after diagnostic gate `0cd6a74`.  
**Scope:** development only. No Stage 03. No confirmatory bank. No MARL.

## Executive verdict

RACE-EO was implemented and evaluated against strong charging-aware baselines on fresh `research_v2/eo_dev` scenarios.

**It does not meet the 2pp on-time improvement target over the strongest competently tuned baseline.**

| Method | Mean OT | Δ vs strongest | 95% paired CI | W/T/L |
|---|---:|---:|---|---|
| **greedy_fixed_0.3 (strongest)** | **0.8486** | 0 | — | — |
| greedy_fixed_0.5 | 0.8475 | -0.0011 | [-0.0086, +0.0083] | 2/23/5 |
| eo_ablate_local | 0.8453 | -0.0033 | [-0.0075, 0.0000] | 0/27/3 |
| eo_det | 0.8375 | -0.0111 | [-0.0197, -0.0028] | 0/24/6 |
| eo_ant | 0.8369 | -0.0117 | [-0.0272, +0.0028] | 3/18/9 |
| sf_rh / central_rh | 0.8228 | -0.0258 | [-0.0514, -0.0033] | 5/16/9 |
| race_postdecision | 0.7953 | -0.0533 | [-0.0895, -0.0175] | 3/17/10 |
| adaptive_headroom | 0.7900 | — | — | — |

Matrix: 6 base scenarios × 5 energy conditions × 12 methods = **360/360 jobs**, 0 failures, 0 strandings.  
Primary metric: on-time service rate. Charge metrics taken from `EpisodeMetrics` (`n_charges`, `charge_duration_s`).

**Recommended operational method on this development evidence:** validation-tuned **fixed-target greedy insertion** (here 30%, with 50% nearly tied; include 50% under energy stress).  
**Recommended research candidate:** keep EO as a negative/near-tie result under fair testing — do not claim novelty yet.

## Final mathematical formulation

Centralized event-driven decisions. After action \(a\), post-decision fleet readiness \(s^x(a)\) records each vehicle’s projected `(ready_time, node, battery, commitments)`.

\[
Q(s,a)=|C(s^x(a))|+\widehat{M}\big(s^x(a),\mathcal{R}^{\mathrm{free}}(a)\big)
\]

- \(C\): committed requests after \(a\) (each request once).
- \(\mathcal{R}^{\mathrm{free}}\): announced uncommitted requests not locked by \(a\).
- \(\widehat{M}\): maximum-weight bipartite matching between readiness and free requests (optional depth-2 residual sequences). Edge weight ≈ 1 for feasible on-time service, plus small travel/slack tie-break; future synthetic requests use weight \(0.25\) and are used **only when scoring charge actions** in EO-Anticipatory.
- No separate immediate pickup reward for COMMIT (avoids double counting).
- No extra time penalties beyond the effect of readiness time on \(\widehat{M}\).

Action set: claim insertions, charge-to-target (nonlinear duration), noop.  
Charge menu: \(\{0.3,\ldots,1.0\}\) + curve breakpoints + minimum useful energy SOC; demand-time cap \(0.60\) (raised if SOC critical); dominated durations removed; charge accepted only if \(Q\) exceeds best non-charge by margin \(0.08\).

## Pseudocode

```
on_decision(sim):
  R <- project_fleet_readiness(sim)
  A <- {noop} ∪ screened_claims ∪ screened_charges(R)
  futures <- sample_CRN_futures() if anticipatory else [[]]
  for a in A within time_budget:
      score[a] <- |committed(post(R,a))| + match(post(R,a), free_requests(a), futures_if_charge)
  choose argmax with claim preference; charges need improvement margin
  execute chosen action
  if not charge: greedy_fill remaining claims
```

## Ablations (what creates value?)

| Ablation | Mean OT | Interpretation |
|---|---:|---|
| eo_det (full det.) | 0.8375 | Base EO |
| eo_ant (+futures on charges) | 0.8369 | No overall gain; helpful in some stressed cells only |
| eo_ablate_local (no fleet matching) | **0.8453** | Matching did **not** help; local score nearly best EO |
| eo_ablate_no_adapt_target (fixed 0.5) | 0.8047 | Adaptive targets matter |
| Historical post-decision | 0.7953 | Remains weak vs fixed charging |

Joint fleet matching is **not** supported as the distinctive gain. Adaptive partial targets help versus a frozen 0.5 target, but fixed 0.3/0.5 greedy already captures most of that benefit more stably.

## Condition highlights

- **stressed_energy:** best is greedy_fixed_0.5 (0.7986); eo_ant close (0.7958); eo_det weaker.
- **slow_charge:** greedy_fixed_0.3 best (0.8333); EO does not beat it.
- **nominal:** methods mostly tied near 0.85; no material EO degradation beyond noise in aggregate, but paired EO-det still slightly negative vs 0.3.
- Larger fleet / high demand: most methods saturate near each other.

## Runtime

| Method | Mean wall-clock s / episode |
|---|---:|
| greedy fixed | ~2.1 |
| eo_det | ~6.6 |
| eo_ant | ~13.6 |
| sf_rh / central_rh | ~12.4 |
| race_postdecision | ~29.6 |

EO is practical online, but slower than greedy without beating it.

## Successes

1. Implemented demand-aware fleet serviceability EO (det + anticipatory) with endogenous multi-target charging.
2. Fixed charge instrumentation (metrics/`replay_events`, not `event_trace`).
3. Fair baselines include fixed 30–100%, min-required, headroom, SF-RH, central RH, post-decision.
4. Mechanism unit tests pass; zero physical strandings in the 360-job matrix.
5. Reproduced prior lesson: sophisticated anticipatory/post-decision methods can lose to simple fixed charging.

## Failures / limits

1. No ≥2pp paired improvement over strongest baseline.
2. Fleet matching ablation outperforms full EO → matching formulation not yet valuable.
3. EO-ant over-charges (mean 17.7 events / 22.9ks) with unstable gains.
4. Novelty vs Basso/Ulmer/Wang remains **unestablished**; results do not support a contribution claim.

## Recommended final method

- **Deploy/compare baseline:** greedy insertion + best fixed SOC from validation (30% on this bank; keep 50% in energy-stress reporting).
- **Research:** stop claiming EO superiority. If continuing optimization research, the open weakness is **avoidable charge-timing error under slow/stressed energy**, not fleet matching per se. Any next method must beat fixed 0.3/0.5 on paired stressed cells with ablations proving the new component — within one further bounded revision, or accept a negative optimization result.

## Artifacts

- Code: `src/race_casablanca/policies/race_eo.py`
- Eval: `scripts/research_v2/eval_race_eo_dev.py`, `eval_race_eo_lean.py`
- Tests: `tests/research_v2/test_race_eo_mechanism.py`
- Pilot: `data/.../eo_dev_pilot/`, `eo_dev_pilot_v2/`
- Full: `data/.../eo_dev_full_v3/{protocol,rows,summary}.json`
