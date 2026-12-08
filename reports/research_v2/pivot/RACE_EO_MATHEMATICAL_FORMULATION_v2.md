# RACE-EO mathematical formulation v2 (proposal only — not authorized for implementation)

**Status:** Revised after independent pivot review. **No production EO code.**  
**Architecture decision (provisional):** **Centralized / full-info optimization candidate** for the scientific question (energy opportunity under irreversible online commitments + nonlinear depot charging). Registry-assisted local execution is an optional *deployment projection*, not forced by historical RACE-COMM goals.

## 1. Event-driven decision model

Decision epochs \(k=0,1,\ldots\) occur at event times \(t_k\) (request release, service end, charge end, vehicle idle, optional periodic). Between epochs the system evolves continuously under locked plans.

**Pre-decision state** \(s_k\) (centralized view):

\[
s_k=\big(t_k,\;\{x_i\}_{i\in\mathcal{V}},\;\mathcal{R}^{\mathrm{open}}_k,\;\mathcal{R}^{\mathrm{committed}}_k,\;\mathcal{H}_k\big)
\]

- \(x_i\): vehicle \(i\) location/mode, battery \(B_i\), locked plan \(\mathcal{C}_i\), ready time  
- \(\mathcal{R}^{\mathrm{open}}\): announced unowned requests  
- \(\mathcal{R}^{\mathrm{committed}}\): owned but not yet completed pickups (commitments)  
- \(\mathcal{H}_k\): history / public causal demand features (train-only)

**Action** \(a_k\in\mathcal{A}(s_k)\): finite menu of admissible joint decisions (assign/claim insertions, charge targets, continue, defer). Infeasible physical actions excluded by the same shield as `check_insertion` / energy reserve.

**Post-decision state** \(s^x_k(a)\): state immediately after applying \(a\)'s instantaneous logical effects (ownership, charge targets attached) **before** uncertain future arrivals during the next travel/charge interval.

**Transition:** From \(s^x_k(a)\), time advances to the next event \(t_{k+1}\). During \((t_k,t_{k+1})\) new requests may arrive (stochastic). Completions update batteries/locations. **Do not** skip intermediate decision opportunities: if a pickup completes mid-horizon, that creates a new epoch.

## 2. Reward accounting — count every pickup once

Let \(r\) be a request. Define mutually exclusive accounting:

| Symbol | Meaning |
|---|---|
| \(1^{\mathrm{done}}_{k}(r)\) | 1 if pickup of \(r\) **completes** on-time in interval \((t_k,t_{k+1}]\) |
| \(U^{\mathrm{commit}}(s^x)\) | Expected future on-time completions from **already committed** requests under \(s^x\) (no double count of open options) |
| \(U^{\mathrm{open}}(s^x)\) | Expected future on-time completions from **yet-uncommitted** demand (open + causal future), with fleet-level attribution |

**Primary one-step objective** (service maximization; no extra time penalties by default):

\[
Q(s,a)=\mathbb{E}\Big[\sum_r 1^{\mathrm{done}}_{k}(r)\ \Big|\ s,a\Big]
+ \widehat{U}^{\mathrm{commit}}(s^x(a))
+ \widehat{U}^{\mathrm{open}}(s^x(a))
\]

**COMMIT is not immediate completion.** Claiming \(r\) changes \(U^{\mathrm{commit}}\) / \(U^{\mathrm{open}}\) via post-decision commitments and batteries/time; \(1^{\mathrm{done}}\) fires only when service ends.

Travel, charge duration, energy use, runtime: **secondary metrics**, not subtracted in \(Q\) unless a separately justified multi-objective revision is registered.

## 3. No double-counting of time

Remaining shift and charge dwell affect \(\widehat{U}\) through post-decision \((t^+,B^+,\mathcal{C}^+)\). Therefore **no** \(-\lambda_c C_{\mathrm{charge}}-\lambda_t C_{\mathrm{time}}\) term in the primary \(Q\). If a later multi-objective needs explicit cost, justify that it is not already encoded in \(\widehat{U}\).

## 4. Future-value features (EO-Rule proposal — explicit)

Work in **fleet aggregate** features on \(s^x\) (centralized). Let \(T_{\mathrm{end}}\) be shift end, \(B_{\mathrm{res}}\) reserve kWh, \(B_{\max}\) battery.

**Reachable service mass (capacity):**

\[
\phi_{\mathrm{cap}}(s^x)=\sum_{i\in\mathcal{V}} \min\Big(1,\ \frac{\max(0,B_i^+-B_{\mathrm{res}})}{\bar{e}}\Big)\cdot \frac{\max(0,T_{\mathrm{end}}-t_i^{\mathrm{free}})}{\bar{\tau}}
\]

- \(t_i^{\mathrm{free}}\): earliest time vehicle \(i\) is free after committed plan (+ pending charge)  
- \(\bar{e}\): train-only mean energy per served request (kWh)  
- \(\bar{\tau}\): train-only mean time per served request (s)  

**Commitment slack:**

\[
\phi_{\mathrm{slack}}(s^x)=\frac{1}{|\mathcal{C}^+|+\varepsilon}\sum_{r\in\mathcal{C}^+} \max\big(0,\ \mathrm{tw\_end}(r)-\hat{t}^{\mathrm{finish}}(r)\big)/3600
\]

**Reserve pressure:**

\[
\phi_{\mathrm{res}}(s^x)=\frac{1}{|\mathcal{V}|}\sum_i \max\big(0,\ B_{\mathrm{res}}+\bar{e}_{\mathrm{return},i}-B_i^+\big)/B_{\max}
\]

**Linear EO-Rule value (service units):**

\[
\widehat{U}^{\mathrm{open}}_{\mathrm{rule}}=\alpha\,\phi_{\mathrm{cap}}+\beta\,\phi_{\mathrm{slack}}-\gamma\,\phi_{\mathrm{res}}
\]

with \((\alpha,\beta,\gamma)\) fit on **train-only** causal rollouts by least squares to realized future OT **excluding** requests already in \(\mathcal{C}\) at \(s^x\) (prevents double count with \(\widehat{U}^{\mathrm{commit}}\)).

\(\widehat{U}^{\mathrm{commit}}\): myopic completion probability of each committed request under locked plan (0/1 under deterministic travel, or empirical).

## 5. Fleet vs local attribution

Centralized EO evaluates \(Q\) on **fleet** \(s^x\). Open demand opportunities are counted **once** in \(\phi_{\mathrm{cap}}\) / \(U^{\mathrm{open}}\).

If a local projection is later needed: assign each open request to at most one vehicle via a **partition** (e.g. exclusive nearest feasible owner under registry), so two vehicles cannot both bank the same future pickup in local \(\widehat{U}\).

## 6. Relative action values and execution

\[
\Delta Q(a,a')=Q(s,a)-Q(s,a'),\qquad a^\star=\arg\max_{a\in\mathcal{A}(s)} Q(s,a)
\]

**Execution contract:** the simulator/policy must execute \(a^\star\) (claims/charges via ActionInterface). Logging \(Q\) while running another heuristic is forbidden.

**Mandatory test property:** there exist states where changing only \(B^+\) or \(t^{\mathrm{free}}\) flips \(\arg\max Q\) between \(\mathrm{COMMIT}\) and \(\mathrm{CHARGE}(z)\).

## 7. Relation to failed methods / literature threats

Must beat charge-aware greedy / SF-RH under **binding** energy strata; must not be a rename of Ulmer ADP or Basso DS-EVRP safe RL (energy-min + depletion risk, single vehicle, different objective). See `OPTIMIZATION_LITERATURE_AND_NOVELTY_v2.md`.
