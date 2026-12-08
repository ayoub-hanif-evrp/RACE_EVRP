# Historical method failure analysis (RACE-EVRP)

**Repository:** `RACE` (Casablanca online electric pickup)  
**Git HEAD referenced:** `bf83a5aa5a735848e80354f74a35f0faed3de561`  
**Draft role:** Evidence inventory for `research_v2` pivot — honest negatives only; no fabricated numbers.

## How to read this document

| Source class | Location | Note |
| --- | --- | --- |
| **Live code** | `src/race_casablanca/…` | Describes what each method *computes today*. |
| **Corrective reports (present)** | `reports/research_v2/corrective/`, `reports/research_v2/FINAL_MECHANISM_AND_FAILURE_ANALYSIS.md` | Prompt 04 continuation; paired seed/wait fixes. |
| **Stage / MARL reports (archived)** | Removed from working tree in commit `75d8394` | Restore: `git show 75d8394^:reports/<FILE>.md`. README still indexes outcomes. |
| **Frozen metrics** | `data/casablanca/online_results/…`, `data/.../research_v2/corrective_*` | Preferred over memory when CSV/JSON exist. |

**Stage table (README, superseded where corrective conflicts):** 3C FAIL (inverse-slack); 4A FAIL (post-decision); 4B PARTIAL (charging gap); 5 PARTIAL (RACE-RH); 5.1 decision **B** (no RH advantage); 6 negative for RACE-RH; 7 provisional comm go **later overturned** by research_v2 confirmatory/corrective; 8.x MARL historical invalid for superiority claims; 8.3 PARTIAL ceiling ~0.63 vs native ~0.82.

---

## 1. RACE post-decision value estimation (`race_postdecision`)

### 1.1 What it computes

| Piece | Path / symbol |
| --- | --- |
| Policy | `src/race_casablanca/policies/race_postdecision.py` — `RacePostDecisionPolicy` |
| Future model | `src/race_casablanca/demand/synthetic_futures.py` — `SyntheticFutureModel.from_training()` |
| Lookahead | `src/race_casablanca/sim/lookahead.py` — `clone_sim_state`, `score_action`, `CandidateAction` |
| Runner | `scripts/run_stage4a_pilot.py` |
| Tests | `tests/test_stage4a_postdecision.py` |

**Mechanism:** On each full-info decision (not `message`), sample `K` synthetic continuations (CRN across candidates) from training-only empirical request attributes. Generate candidates: `noop`, up to 8 `claim(v,r,pos)`, up to 3 idle `charge(v)`. Score each by sample-average future on-time service after applying the candidate, then myopic greedy fill + `ChargingController(base_charge_mode)` (default `adaptive_headroom`). Lexicographic pick: maximize mean on-time, then served, then travel/energy.

**Information:** Full-info only (`RestrictedObservation` returns immediately). Anti-leakage: forks strip `UNRELEASED` eval requests before rollout (`lookahead._strip_eval_futures`).

### 1.2 Why it failed / was rejected

| Evidence | Detail |
| --- | --- |
| Decision | **FAIL** — `75d8394^:reports/STAGE4A_RESEARCH_DECISION.md` |
| Pilot metrics | `75d8394^:reports/STAGE4A_EXPERIMENT_RESULTS.md`, config `data/casablanca/online_results/stage4a_experiment_config.json` |

**Peak stress SOC 35% (served / 40):** greedy always-on **33** > postdecision joint charge **29** ≈ adaptive **29**; one-step rollout **29**; postdecision no-charge **18** (charging coupling). **Full SOC peak:** one-step rollout **38** vs postdecision **37** vs greedy adaptive **37**.

**Interpretation (report):** Charging rule dominates low-SOC peak; after claim bugs fixed, postdecision ≈ adaptive greedy; no durable edge vs conventional rollout; ~20–30 s lookahead CPU per stress episode without service gain.

### 1.3 Failure type

**Experimental** (no reproducible OT advantage vs strong charge-aware greedy and rollout) plus **structural** (objective is generic one-step MC service capacity — not differentiated from Ulmer-style rollout; charging endogeneity still dominated by reactive rules).

### 1.4 Components that remain useful

- Fork-isolated lookahead with ledger/replay isolation on forks (`lookahead.clone_sim_state`).
- Training-only `SyntheticFutureModel` + anti-leakage strip pattern.
- Negative control implementation for any new anticipatory method.
- Stage 4A tests for leakage and smoke paths.

### 1.5 How a new energy-opportunity candidate must differ

- Must beat **discrete-target charge-to-0.7** and **service-first RH+0.7** under equalized charging — not merely match adaptive greedy (`Stage 4B/5.1` evidence).
- Must separate **charge timing** from generic service-capacity reweighting; endogenous charge in MC did not beat always-on at peak SOC35.
- If using synthetic futures, need calibrated **energy-binding** regimes and held-out validation — not peak-only pilots with `K=2`.

---

## 2. RACE rolling-horizon (`race_rh`)

### 2.1 What it computes

| Piece | Path / symbol |
| --- | --- |
| Policy | `src/race_casablanca/policies/race_rh.py` — `RaceRollingHorizonPolicy` |
| Inner charge DP | `optimize_charge_schedule` in `src/race_casablanca/optimization/charge_label_dp.py` |
| Incumbent | Greedy assignment + charge-to-target plans via per-fleet `_fleet_ok` |
| Readiness | `ReadinessChargingController.apply` after reopt |
| Runner | `scripts/run_stage5_race_rh.py`, `scripts/run_stage5_1_decision.py`, `scripts/run_stage6_final_comparison.py` |

**Mechanism:** On `request_release` (or when `reoptimize_every_s` elapsed), spend `time_budget_s` on service-first construction over movable requests, neighborhood moves, each feasibility check using charge-label DP on fixed pickup order. Compare to **incumbent** (greedy fill + DP at `incumbent_charge_soc` default 0.70). Commit best lexicographic score `(n_served, -travel, -charge_energy)`. Log `decision_sources`; timeouts keep incumbent.

### 2.2 Why it failed / was rejected

| Evidence | Detail |
| --- | --- |
| Stage 5 train | `75d8394^:reports/STAGE5_BASELINE_COMPARISON.md` — peak SOC35: **greedy_charge_07 37/40** vs **race_rh 33/40**; tight: **sf_rh_07 22/30** vs **race_rh 19/30** |
| Stage 5.1 decision B | `75d8394^:reports/STAGE5_1_FINAL_METHOD_DECISION.md` — peak SOC35 race_rh **33** vs greedy_07 **36**; readiness +3 vs no-ready but gap remains |
| Stage 6 frozen | `75d8394^:reports/STAGE6_FINAL_COMPARISON.md` — SOC35 mean OT **0.839** greedy→70% vs **0.829** RACE-RH; paired Δ **−0.010** [−0.019, −0.002]; **opt. chosen 0.0**; mean runtime **22.9 s**, timeouts **21.6** |

**Withdraw reason:** Implementable and safe, but **no service or compute advantage** over greedy charge-to-0.7; optimizer almost always commits incumbent; documented as **negative control** (`README`, Stage 5.1).

### 2.3 Failure type

**Experimental** (dominated baselines) + **computational** (budget overruns, timeouts, DP per candidate without OT return).

### 2.4 Components that remain useful

- `charge_label_dp` as fixed-route reference.
- Incumbent/safety fallback pattern and locked-leg semantics (`tests/test_stage5_race_rh.py`).
- `ReadinessChargingController` shared with SF-RH (fairness).
- Stage 6 evaluation ensemble for paired comparisons.

### 2.5 How a new energy-opportunity candidate must differ

- Cannot be “RH + inner DP” on full-info assignment alone — that path is empirically closed on Casablanca train/eval_v1.
- Any new method must show **strict OT gain** at comparable wall-clock or a **certified** optimality gap — not incumbent-equivalent reoptimization.
- If partial information is the claim, must beat **registry-assisted no-comm** (`corrective` evidence), not full-info RH.

---

## 3. Service-first rolling horizon (`ServiceFirstRollingHorizonPolicy`)

### 3.1 What it computes

| Piece | Path |
| --- | --- |
| Policy | `src/race_casablanca/policies/service_first_rh.py` |
| Baseline RH (travel-first) | `src/race_casablanca/policies/rolling_horizon.py` — `RollingHorizonPolicy` |

**Mechanism:** Periodic reoptimization: greedily insert released requests to **maximize feasible assignment count**, then minimize travel (LNS-style within budget). Optional `optimize_charges`: post-hoc `optimize_charge_schedule` on each vehicle’s editable pickup sequence; else `ChargingController`. `enable_readiness` wires `ReadinessChargingController`.

### 3.2 Why it failed / was rejected as *novel method*

Service-first RH is **not withdrawn** — it is the **strong operational reference** (especially `sf_rh_07` / charge-aware).

| Evidence | Reading |
| --- | --- |
| Stage 4A diagnosis | `75d8394^:reports/STAGE4A_FAILURE_DIAGNOSIS.md` — travel-min RH can **lose service** vs greedy on tight suites; service-first RH required as credible baseline |
| Stage 4B gap | `75d8394^:reports/STAGE4B_CHARGING_DECISION_GAP.md` — **sf_rh_07 35/40** peak SOC35 (best equalized arm); greedy_charge_07 **34/40** |
| Stage 6 | SF-RH→70% mean OT **0.844** vs greedy **0.839** (+0.005 Δ, CI crosses 0) |
| Corrective | `reports/research_v2/corrective/DEVELOPMENT_RESULTS.md` — central full-info RH **0.743** mean OT vs A **0.726** (0 peer bytes) |

**Rejection sense:** SF-RH **does not support a new scientific claim** (established centralized reoptimization + discrete charging). It **defeats** RACE-RH and inverse-slack heuristics as the bar any new method must clear.

### 3.3 Failure type

**Structural** as a *contribution* (competence reference, not novelty) — not an implementation failure.

### 3.4 Components that remain useful

- Registered as `v2_M_service_first_rh` in `configs/research_v2/method_registry.json`.
- Charge DP attachment pattern `_attach_charge_schedules`.
- Primary benchmark for energy-opportunity and communication studies.

### 3.5 How a new energy-opportunity candidate must differ

- Must exceed **SF-RH charge-to-0.7** under same simulator generation (Stage 5.1/6) or document a **different information regime** (partial observability) where central RH is unavailable — with **paired** evidence.
- Replacing travel-primary scoring in `task_bids.py` is an explicit pivot axis (`research_prompts/04_…`); SF-RH already captures much of “service-first + discrete target” without new mathematics.

---

## 4. Readiness charging (`ReadinessChargingController`)

### 4.1 What it computes

| Piece | Path |
| --- | --- |
| Controller | `src/race_casablanca/policies/readiness_charging.py` — `ReadinessChargingController` |
| Cooperative integration | `RaceCooperativePolicy` (`enable_readiness_charge`, `charge_target_soc`) |
| RH integration | `race_rh.py`, `service_first_rh.py` |

**Mechanism:** For each idle vehicle with empty plan (no pickup, no depot leg), if SOC < `target_soc - min_soc_gap` (default target **0.70**) and no **urgent** feasibly insertable released work within 30 min, `request_return_depot(..., target_soc=tgt)`.

### 4.2 Why it failed / was rejected as *method core*

| Evidence | Detail |
| --- | --- |
| Stage 5.1 audit | `75d8394^:reports/STAGE5_1_STATE_AND_CHARGING_AUDIT.md` (cited in handoff) — readiness **+3** peak pickups vs `race_rh_no_ready` but **does not** close gap to greedy_07 |
| Ablations | `75d8394^:reports/STAGE5_METHOD_ABLATION.md` — `race_rh_fixed_07` vs readiness variants |
| Fast-track / FINAL ablations | `reports/FINAL_CAUSAL_ABLATIONS.md` — disabling readiness charge collapses OT (~60%) across comm treatments — **operationally material**, not a distinct novelty |

**Rejection:** Readiness is a **shared engineering control**, not a publishable mechanism (same rule across A/B/D/E/I in confirmatory design).

### 4.3 Failure type

**Experimental** as standalone contribution; **operational** success as infrastructure.

### 4.4 Components that remain useful

- Fair cross-policy charging layer for any online experiment.
- Exact tests in `tests/test_stage5_1_exact_crosscheck.py` (idle low SOC → enables later pickup).

### 4.5 How a new energy-opportunity candidate must differ

- Must not conflate “proactive depot charge to 0.7” with **energy opportunity cost** — 4B shows **target choice** explains most low-SOC gains.
- “Adaptive readiness” must mean **state-dependent target/menu**, not relabeling fixed 0.7 (see reviewer bug below).

---

## 5. One-step rollout (`one_step_rollout`)

### 5.1 What it computes

| Piece | Path |
| --- | --- |
| Policy | `src/race_casablanca/policies/one_step_rollout.py` — `OneStepRolloutPolicy` |
| Engine | Wraps `RacePostDecisionPolicy` with `enable_charge_actions=False`, `max_charge_candidates=0` |
| Post-score charging | `ChargingController(mode="adaptive_headroom")` |

**Mechanism:** Same synthetic-continuation sample-average ranking over **claim candidates only**; then reactive adaptive charging.

### 5.2 Why it failed / was rejected

| Evidence | Detail |
| --- | --- |
| Stage 4A | **FAIL** collectively with postdecision line — rollout **+1** full SOC peak vs greedy (38 vs 37) but **no** consistent edge; SOC35 **29** ≈ postdecision |
| Decision text | `75d8394^:reports/STAGE4A_RESEARCH_DECISION.md` — cannot claim novelty vs classical rollout |

**Role:** **Comparison reference** (Ulmer-style), not RACE contribution.

### 5.3 Failure type

**Experimental** (sparse +1 gains) + **structural** (established baseline).

### 5.4 Components that remain useful

- Clean separation of “anticipatory claim” vs “reactive charge” for ablations.
- Same lookahead/fork stack as postdecision.

### 5.5 How a new energy-opportunity candidate must differ

- Must outperform **one-step rollout + adaptive** under **equalized** charge menus — not tie at 29/40 peak SOC35.
- Claim-only rollout already captures most MC value; joint charge-timing needs **different state features** (reserve, nonlinear duration, commitment slack), not the same `SyntheticFutureModel`.

---

## 6. Commitment optimization / inverse-slack (`race_commitment`)

### 6.1 What it computes

| Piece | Path |
| --- | --- |
| Policy | `src/race_casablanca/policies/race_commitment.py` — `RaceCommitmentPolicy` |
| Score | `_shadow_prices` + `_score_candidate`: travel + μ_E ΔΦ_E + μ_T ΔΦ_T |
| Modes | `pricing_mode`: `inverse_slack` (default) or `fixed_weight`; ablations `use_flexibility_pricing`, `allow_reassign` |
| Runner | `scripts/run_stage3c_race.py` |

**Inverse-slack prices (code):**

```text
μ_E = α_E / (ε + Φ_E / E_typ)
μ_T = β_T · T_typ / (ε·T_typ + Φ_T)
```

Φ_E, Φ_T from feasibility check baselines vs post-insertion energy flexibility and deadline slack.

### 6.2 Why it failed / was rejected

| Evidence | Detail |
| --- | --- |
| Decision | **FAIL** — `75d8394^:reports/STAGE3C_RESEARCH_DECISION.md` |
| Ablation | `75d8394^:reports/STAGE3C_MECHANISM_ABLATION.md` |

**Headline:** Pricing **does** change (v,p) vs min-travel, but **small inconsistent** service gains after adaptive charging equalized; **B alone** sometimes beats full **D** (reassign coupling undoes pricing). Examples: peak2 full SOC greedy/A **37**, RH **38**, B/D **36**; peak2 SOC35 A **29**, B **28**, D **30**; tight3 full RH **24** vs greedy **26**.

**Explicit withdraw:** “**Heuristic scarcity weights, not optimization duals**”; do **not** train neural imitation (`STAGE3C_RESEARCH_DECISION.md`).

### 6.3 Failure type

**Mathematical** (prices are not duals; arbitrary scales; collapse after charging) + **experimental** + **structural** (marginal insertion + charging equalization absorbs story).

### 6.4 Components that remain useful

- Conservative `_vehicle_candidates` / `evaluate_insertion` gate shared with all policies.
- Reassignment instrumentation (`decision_traces`) for diagnostics.
- `fixed_weight` mode as ablation control.

### 6.5 How a new energy-opportunity candidate must differ

- Cannot be another **static reweighting** of ΔΦ_E, ΔΦ_T with hand-tuned α, β (fixed_weight tied inverse-slack in ablations).
- Needs **priced irreversible commitment** under **partial information** — Stage 3C was full-info assignment scoring.
- Must connect to **opportunity cost of energy for future service**, not inverse functions of current slack only.

---

## 7. Future-demand anticipation (synthetic futures + Stage 3B scope)

### 7.1 What it computes

| Piece | Path |
| --- | --- |
| Empirical sampler | `SyntheticFutureModel` — training CSV marginals |
| Use site | Postdecision / lookahead rollouts (Stage 4A) |
| Explicit non-claim | `75d8394^:reports/STAGE3B_RACE_FORMULATION.md` — Φ features “**not forecasts of future demand**” |

Early limited-info `decision_triggered` messaging (`limited_info.py`) uses **peer snapshot** thresholds, not demand forecasts.

### 7.2 Why it failed / was rejected

Bundled into **4A FAIL** — synthetic continuations did not yield robust OT gains; charging dominated. No separate Stage for “future-demand anticipation” passed.

**Corrective:** DEC-value `w_demand` term is a **tiny** normalization of `n_announced` (not a generative demand model) — still **no OT gain** (`MECHANISM_AND_FAILURES.md`).

### 7.3 Failure type

**Experimental** + **structural** (low-K, myopic fill terminal; no peer information).

### 7.4 Components that remain useful

- Training-only demand prior construction.
- Prompt 04 requirement: beliefs from **train-only** episodes — reuse sampler discipline.

### 7.5 How a new energy-opportunity candidate must differ

- Must model **energy opportunity cost of commitments** when future demand is **uncertain**, with **calibrated** samples and **held-out** scoring — not peak-pilot `K=2`.
- If communication is in scope, anticipation must be about **peer counterfactuals**, not only extra synthetic pickups in full-info fork (`research_prompts/04_…`).

---

## 8. Nonlinear charging, `charge_label_dp`, and `g5_nl_charge`

### 8.1 What it computes

| Piece | Path |
| --- | --- |
| Physics | `src/race_casablanca/sim/energy.py` — nonlinear duration `T(soc_to)-T(soc_from)` |
| Route DP | `src/race_casablanca/optimization/charge_label_dp.py` — targets `{0.50, 0.70, 1.00}` |
| Exact reference | `src/race_casablanca/exact/charge_commit_enum.py` |
| MARL gate | `src/race_casablanca/marl/g5_nl_charge.py`, `scripts/eval_g5_nl_charge.py` |
| Docs | `reports/NONLINEAR_CHARGING.md`, top-tier `data/.../phase4/g5_nl_charge.json` (if present) |

**g5_nl_charge:** Compares partial target **0.70** vs always-full on **energy-binding** procedural episodes + exact instance `C_partial_better`.

### 8.2 Why it failed / was rejected as *paper centerpiece*

| Evidence | Detail |
| --- | --- |
| Stage 4B exact | `75d8394^:reports/STAGE4B_EXACT_SMALL_INSTANCE_BENCHMARK.md` — partial vs full timing is **real** on toys |
| Online 4B | Target **0.7** dominates always-full on tight SOC35; nonlinear physics necessary but **not sufficient** for novel algorithm |
| research_v2 | `FINAL_MECHANISM_AND_FAILURE_ANALYSIS.md` — **energy_binding=False**, SOC 0.35 in confirmatory/replay; charging claims **untested** in that experiment |
| Corrective charging | `data/.../corrective_charging_v1/summary.json` — enum shows partial beats full; **synthetic sweep 100% OT** for all targets 0.5–1.0 on two-line scenarios; **`casablanca_rows`: []** (no Casablanca rows unless `--include-casablanca` run) |

**g5 gate (historical top-tier):** Partial beat full on binding tiers — **PASS** as physics/regime diagnostic (`reports/TOP_TIER_MARL_PLAN.md` slice 5), **not** a fleet communication or assignment method win.

### 8.3 Failure type

**Experimental** (confirmatory non-binding energy) + **structural** (charging for known order is prior art — Froger/Montoya cited in `corrective/LITERATURE_AND_ADAPTATION.md`).

### 8.4 Components that remain useful

- `charge_label_dp` / `charge_commit_enum` cross-check (`exact/dp_crosscheck.py`).
- Discrete target menu for fair baselines (greedy_07, sf_rh_07).
- `g5_nl_charge` as stress/regime filter for **energy-binding** pilots.

### 8.5 How a new energy-opportunity candidate must differ

- Must demonstrate OT/energy tradeoffs on **Casablanca energy-binding** suites (`energy_binding=True`, low SOC, documented violations) — not only toys or 100%-OT synthetic lines.
- Charging menu alone is **closed** as novelty; opportunity must integrate **assignment timing** and **information**.

---

## 9. DEC-Value / causal mechanism (corrective `dec_value`, `dec_mechanism_core`)

### 9.1 What it computes

| Piece | Path |
| --- | --- |
| VOI policy | `src/race_casablanca/policies/dec_value.py` — `DECValuePolicy._q_values`, `_should_send` |
| Same-core variants | `src/race_casablanca/policies/dec_mechanism_core.py` — V0–V4, placebo/nosend |
| Causal wait | `dec_rule_causal.py` + `AssignWaitContext` in `environment.py` |
| Reports | `reports/research_v2/corrective/MECHANISM_AND_FAILURES.md`, `CORRECTIVE_HANDOFF.md`, `P0_AUDIT.md` |

**DEC-value:** Myopic \(\hat S\) from slack/flex/peers/demand; compare `COMMIT`, `WAIT`, `SEND`, `CHARGE`, `DEFER`; send if `Q_SEND` beats commit and wait.

### 9.2 Why it failed / was rejected

| Evidence | Detail |
| --- | --- |
| Gate | **`DEV_NEGATIVE_N`** — `CORRECTIVE_HANDOFF.md`, `corrective_gate.json` |
| Same-core OT | All mechanism diagnostic variants **mean OT 0.944**; **ΔOT = 0** for V2−V1, V4−V2, placebo vs real peer (`MECHANISM_AND_FAILURES.md`) |
| Clustered pilot | value−causal **+0.05 pp** CI through 0; B−A **−1.55 pp** (harm); causal−A +1.13 pp **cross-core** (different policy class) |
| Baselines v1 | A/V0/V1 **0.726**; central RH **0.743**; no peer comm win |

Historical **Stage 02/03** positive communication claims **discredited** for seed pairing (`P0_AUDIT.md` DC-C01) and staging (`FINAL_MECHANISM_AND_FAILURE_ANALYSIS.md` staging ablation).

### 9.3 Failure type

**Experimental** (null OT under fair tests) + **mathematical** (VOI approximation issues; see bugs) + **structural** (registry resolves conflicts without peer bytes).

### 9.4 Components that remain useful

- `tiny_mechanism_suite.py` — 12/12 exact cases (`corrective/EXACT_CASES.md`).
- V0–V4 **placebo discipline** (ownership changes without OT lift).
- `AssignWaitContext` wait hook (DC-C02) — correctness fix, not +2 pp guaranteed gain.
- `DECRuleCausalPolicy` as operational straw man.

### 9.5 How a new energy-opportunity candidate must differ

- Must show **same-core** OT gain with **placebo-controlled** bytes — not cross-core vs `RaceCooperativePolicy` only.
- Must use **post-observation** value of information with **state-dependent** send benefit — not affine-in-\(\hat S\) send scores (below).
- Peer counterfactual under **irreversible assignment**, per `research_prompts/04_RACE_EVRP_FOCUSED_METHOD_COMPLETION.md`.

---

## 10. Historical stage negative reports (3C–8)

Reports live in git parent `75d8394^` unless noted. **In-tree** research_v2 summaries supplement where archived.

| Stage | Decision | Key quantitative anchor | Failure type |
| --- | --- | --- | --- |
| **3C** | **FAIL** inverse-slack RACE | Pricing changes assignments; service ≤ greedy/RH after equalized charging (`STAGE3C_MECHANISM_ABLATION.md`) | Math + experimental |
| **4A** | **FAIL** postdecision | Peak SOC35 served: always-on **33** > PD **29**; rollout **38** full SOC only (`STAGE4A_EXPERIMENT_RESULTS.md`) | Experimental |
| **4B** | **PARTIAL** charging reformulation | sf_rh_07 **35/40** peak SOC35; documents peak vs tight trade-off (`STAGE4B_CHARGING_DECISION_GAP.md`) | N/A (reference science) |
| **5** | **PARTIAL** RACE-RH | greedy_07 **37/40** > race_rh **33/40** peak (`STAGE5_BASELINE_COMPARISON.md`) | Experimental + compute |
| **5.1** | **B** no RH advantage | greedy_07 **36/40** vs race_rh **33/40** (`STAGE5_1_FINAL_METHOD_DECISION.md`) | Experimental |
| **6** | Negative RACE-RH | Mean ΔOT vs greedy_07 **−0.010** SOC35 (`STAGE6_FINAL_COMPARISON.md`) | Experimental |
| **7** | Provisional comm go → **superseded** | `reports/RACE_METHOD_DECISION.md` +2.7 pp selective vs none (n=4) — **not** confirmed under causal staging / confirmatory (`FINAL_MECHANISM_AND_FAILURE_ANALYSIS.md`) | Experimental / validity |
| **8.1** | Gates 1–3 PASS; novelty PARTIAL | Communication semantics repair (`RACE_MARL_8_1_*` archived) | Implementation |
| **8.2** | Gates 2–4 not cleared | Learned ~0.49 OT (`RACE_MARL_8_2_HANDOFF.md` archived) | Experimental |
| **8.3** | **PARTIAL**; no MARL superiority | Native ~0.82 vs learned ~0.63; factorized batching gap (`75d8394^:reports/RACE_MARL_8_3_RESEARCH_DECISION.md`) | Structural + experimental |

**MARLn:** `scripts/update_race_marl_reports.py` — do **not** reintroduce RACE-RH / inverse-slack as MARL targets.

---

## 11. Reviewer-reported bugs and defects (evidence)

### 11.1 `dec_value.py`: \(Q_{\mathrm{SEND}} - Q_{\mathrm{COMMIT}}\) independent of state

**Status:** **Confirmed in current code** (mathematical structure).

From `DECValuePolicy._q_values` (`dec_value.py`):

```python
v_send = (1.0 - cfg.p_useful_reply) * (v_commit - cfg.delay_harm)
       + cfg.p_useful_reply * (v_commit + cfg.reply_benefit) - byte_cost
```

Hence \(Q_{\mathrm{send}} = Q_{\mathrm{commit}} + \underbrace{p \cdot b - (1-p)\cdot h - \text{byte\_cost}}_{\text{constant w.r.t. } \hat S}\) for fixed config. **Send threshold does not depend on local opportunity** except via gates (`_should_send` requires feasible insertion, peer count < 2, cooldown).

Contract doc repeats affine form: `reports/research_v2/corrective/METHOD_AND_INFORMATION_CONTRACT.md` (lines 29–33).

**No dedicated archived “reviewer memo” located** — deduction is from code + contract.

### 11.2 `dec_mechanism_core` V3: infeasible insertions skip charge-Q path

**Status:** **Confirmed.**

- `_ValueNoComm.on_decision`: `if not own.feasible: continue` before `q = self._q_values(...)` (`dec_mechanism_core.py` ~268–271).
- Charge branch only on idle path when **no** feasible announced task (~282–296).
- `DECValuePolicy._should_send`: `if not chk.feasible: return False` (~128–130) — SEND never priced for infeasible-own-insertion states where charging could help.

V3 is labeled “energy opportunity” in `eval_charging_study.py` but **does not** evaluate charge-before-serve for infeasible pickups in the claim loop.

### 11.3 Charging study: zero Casablanca rows / 100% OT synthetic

**Status:** **Confirmed** for default artifact.

- `data/casablanca/online_results/research_v2/corrective_charging_v1/summary.json`: `"casablanca_rows": []`; all `synthetic_rows` show `on_time_rate_all`: **1.0** for targets 0.5–1.0, adaptive_readiness_0.7, energy_opportunity_V3.
- `scripts/research_v2/eval_charging_study.py`: Casablanca only if `--include-casablanca`; default run uses `make_two_request_scenario()` only.

**Interpretation:** Study validates enum reference + **non-discriminating** synthetic line; **not** evidence that adaptive ≈ 0.7 on Casablanca stress.

### 11.4 Adaptive readiness fixed at 0.7

**Status:** **Confirmed** in corrective charging label.

`eval_charging_study.py` lines 98–104:

```python
# Adaptive: readiness charge with default 0.7 ...
("adaptive_readiness_0.7", RaceCooperativePolicy(..., charge_target_soc=0.7, ...))
```

`ReadinessChargingController` default `target_soc=0.70` (`readiness_charging.py`). `race_rh` / SF-RH use 0.70 discrete targets. **True headroom-based** charging is `ChargingController(mode="adaptive_headroom")` — a **different** arm in Stage 4B (`greedy_adaptive_full`), which **lost** to 0.7 on peak SOC35.

### 11.5 `environment.py`: `next(iter(self.vehicles))` for fleet-wide wait

**Status:** **Confirmed** (DC-C02 partial fix).

```1002:1021:src/race_casablanca/sim/environment.py
                    viewer = next(iter(self.vehicles))
                    ...
                    chk = self.check_insertion(viewer, request_id)
                    local_feasible = bool(chk.feasible)
```

Wait duration for **all** vehicles on `request_release` is derived from **one** arbitrary viewer vehicle’s insertion witness (`AssignWaitContext` fields). **Not** per-vehicle. Documented as engineering compromise in Prompt 04; exact suite still passes 12/12 (`EXACT_CASES.md`).

### 11.6 `eval_dev_pilot.py`: `message_ledger` vs `sim.ledger`

**Status:** **Confirmed bug / dead branch.**

```103:111:scripts/research_v2/eval_dev_pilot.py
    led = getattr(sim, "message_ledger", None)
    if led is not None:
        ledger_peer = float(getattr(sim, "n_bid_bytes", 0) or 0)
```

`OnlineSimulator` exposes **`self.ledger`** (`environment.py` ~125), not `message_ledger`. Branch never uses `ledger_summary()`; `ledger_peer` stays **None**. `FINAL_REVIEW.md`: ledger unit-tested but historically not fully wired for accounting claims.

### 11.7 Development pilots: `energy_binding=False`

**Status:** **Confirmed** default.

`scripts/research_v2/eval_dev_pilot.py` ~272: `energy_binding=False` in `make_episode`. Same pattern in `eval_confirmatory.py`, `eval_mechanism_variants.py`, `diagnostics_mechanism.py`, `smoke_replay_casablanca.py`.

`FINAL_MECHANISM_AND_FAILURE_ANALYSIS.md`: SOC 0.35 confirmatory design — energy non-binding; charging hypotheses **untested** there.

---

## 12. Corrective DEC-value / DEC-rule findings (summary)

| Finding | Source |
| --- | --- |
| Seed pairing broke cross-method comparability (fixed DC-C01) | `P0_AUDIT.md` |
| Fixed 60 s wait + live sim hook (fixed DC-C02) | `P0_AUDIT.md`, `design_changes/DC-C02_wait_hook.md` |
| Peer comm: no same-core OT gain; placebo matches | `MECHANISM_AND_FAILURES.md` |
| DEC-value ≈ causal rule; more bytes without OT | `MECHANISM_AND_FAILURES.md`, `DEVELOPMENT_RESULTS.md` |
| Central RH beats no-comm A without peer bytes | `CORRECTIVE_HANDOFF.md` |
| Causal wait +1.02 pp vs legacy wait (CI includes 0) | `CORRECTIVE_HANDOFF.md`, README |
| Learning route **closed** until deterministic mechanism shows gain | `CORRECTIVE_HANDOFF.md` |

---

## 13. Cross-cutting implications for an “energy-opportunity” candidate

1. **Equalize charging first** — historical losses were often **target SOC / timing**, not assignment scoring (Stages 4B, 5, 6).
2. **Bind energy in evaluation** — use `energy_binding=True`, report reserve/exhaustion violations; avoid SOC 0.35-only confirmatory claims for charging (`FINAL_MECHANISM_AND_FAILURE_ANALYSIS.md`).
3. **Same-core ablations** — communication must beat **placebo** and **nosend** at equal bytes (`dec_mechanism_core` discipline).
4. **Do not reuse closed cores** — inverse-slack pricing, full-info RH+DP incumbent, shallow MC postdecision, affine DEC send score.
5. **Information contract** — partial observability + irreversible registry; full-info RH is an **upper bound**, not the proposed method (`corrective` central RH 0.743 vs A 0.726).
6. **Reproduce from archived reports** when citing stage numbers: `git show 75d8394^:reports/<name>.md`.

---

## 14. Source gaps (explicit)

| Requested item | Status at `bf83a5a` |
| --- | --- |
| `reports/STAGE*.md` on disk | **Absent** (removed `75d8394`); restored via `75d8394^` in this doc |
| `reports/RACE_MARL_8_3_RESEARCH_DECISION.md` on disk | **Absent**; quoted from git parent |
| Standalone reviewer memo on \(Q_{\mathrm{SEND}}\) constancy | **Not found**; derived from `dec_value.py` |
| `casablanca_rows` in corrective charging | **Empty** in committed `summary.json` |
| Stage 7 single negative PDF | Only `reports/RACE_METHOD_DECISION.md` remains; later superseded by research_v2 |

---

*End of draft — suitable for iteration under `reports/research_v2/pivot/`.*