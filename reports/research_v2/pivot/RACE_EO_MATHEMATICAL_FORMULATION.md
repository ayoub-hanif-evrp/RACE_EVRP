# RACE-EO mathematical formulation (candidate — not implemented)

**Provisional name:** RACE Energy Opportunity Optimization  
**Status:** Formulation for independent review. **No production policy code in this gate.**  
**Precedence:** Must differ from failed `RacePostDecisionPolicy`, `RaceRollingHorizonPolicy`, and defective DEC-Value affine VOI (CC-01).

## 1. Decision setting

At event time \(t\), vehicle \(i\) observes permitted local information \(I_{i,t}\): own state/commitments, announced requests, public config, delivered peer/registry messages (if any; **communication not primary**).

**Post-decision state** after admissible action \(a\):

\[
s^x_{i,t}(a) = \big(t^+,\; \mathrm{loc}_i^+,\; B_i^+,\; \mathcal{C}_i^+,\; L_i^+,\; \Omega_t\big)
\]

- \(t^+\): clock after immediate travel/service/charge start implications of \(a\) (model-predicted)  
- \(\mathrm{loc}_i^+\): location / en-route destination  
- \(B_i^+\): battery (kWh) after energy use / charge target  
- \(\mathcal{C}_i^+\): locked + newly committed plan  
- \(L_i^+\): remaining shift / workload summary  
- \(\Omega_t\): public causal demand summary (intensity features from **train-only** generator params or offline table — never realized held-out futures)

## 2. Admissible action set \(\mathcal{A}(I_{i,t})\)

Finite, physically shielded:

| Action | Meaning |
|---|---|
| \(\mathrm{COMMIT}(r,\pi)\) | Claim request \(r\) at insertion \(\pi\) if `check_insertion` feasible |
| \(\mathrm{CONTINUE}\) | Keep plan; no new claim |
| \(\mathrm{RETURN}\) | Return depot without charge |
| \(\mathrm{CHARGE}(z)\) | Return/charge to target SOC \(z \in Z\) |
| \(\mathrm{DEFER}(r)\) | Explicitly postpone claim of \(r\) when still unowned and wait is locally safe |
| \(\mathrm{REPOSITION}(u)\) | Only if formulation enables empty reposition with declared cost (default **off** in EO-Rule) |

Charge alphabet (deduplicated, clipped to \([B_i/B_{\max},1]\)):

\[
Z = \{0.5,0.6,0.7,0.8,0.9,1.0\} \cup \{z_{\min}(r)\}
\]

where \(z_{\min}(r)\) is the minimum SOC enabling a feasible insertion of \(r\) plus reserve (if computable); infeasible \(z\) removed.

**Hard constraint:** infeasible insertions have \(Q=-\infty\) (rejected regardless of value).

## 3. Objective units

Primary reward in **expected on-time request units** (system proxy approximated locally):

\[
Q(s,a) = R_{\mathrm{imm}}(s,a) + \hat{V}(s^x(a)) - \lambda_c\, C_{\mathrm{charge}}(a) - \lambda_t\, C_{\mathrm{time}}(a)
\]

| Symbol | Unit | Definition |
|---|---|---|
| \(R_{\mathrm{imm}}\) | OT units | 1 if \(a\) completes an on-time pickup now; 0 else (local) |
| \(\hat{V}\) | OT units | Estimated future service value of post-decision state |
| \(C_{\mathrm{charge}}\) | hours | Nonlinear charge duration to \(z\) (EnergyModel curve) |
| \(C_{\mathrm{time}}\) | hours | Non-charge time advance implied by \(a\) (travel/service) that burns shift |
| \(\lambda_c,\lambda_t\) | OT / hour | Validated on **val only**; default start \(\lambda_c=\lambda_t=\bar{v}\) = mean OT per hour of residual shift from train table |

**No byte communication term in primary \(Q\)** (secondary reporting only).

## 4. Future value \(\hat{V}\) — must be state-dependent

### EO-Rule (first implementation candidate)

\[
\hat{V}_{\mathrm{rule}}(s^x) = \alpha\, \phi_{\mathrm{capacity}}(B^+,t^+,L^+) + \beta\, \phi_{\mathrm{slack}}(\mathcal{C}^+) - \gamma\, \phi_{\mathrm{reserve\_pressure}}(B^+)
\]

Features \(\phi\) are **nonlinear** in battery and time (e.g. expected reachable request mass from offline spatial–temporal histogram × feasibility proxy). Coefficients fit on train-only rollouts by least squares to realized future OT from **causal** samples — labels must not use eval futures.

**Mandatory:** changing \(B^+\) or \(t^+\) with fixed other features must change \(\hat{V}\) and, in constructed cases, the \(\arg\max_a Q\).

### EO-Lookahead (only if EO-Rule shows headroom)

\[
\hat{V}_{\mathrm{LH}}(s^x) = \frac{1}{K}\sum_{k=1}^{K} U\big(\mathrm{rollout}(s^x;\omega_k)\big)
\]

with \(K\) small, \(\omega_k\) train-only synthetic futures, same anti-leakage as `lookahead._strip_eval_futures`, wall-clock cap. Differs from Stage 4A postdecision by: (i) explicit charge menu in \(a\), (ii) energy-binding eval strata, (iii) selection uses \(Q\) including charge costs, (iv) must beat SF-RH + charge-to-0.7.

### EO-Surrogate

Offline approximation of \(\hat{V}_{\mathrm{LH}}\) — **blocked** until EO-Lookahead earns ≥2 pp practical OT on binding strata vs strongest baseline.

## 5. Action selection contract

\[
a^\star = \arg\max_{a\in\mathcal{A}(I)} Q(s,a)
\]

Executed via ActionInterface (claims/charges). **Forbidden:** compute \(Q\) for logs then run unrelated heuristic (DEC-Value failure mode).

## 6. Information contract

- Restricted/local by default for EO-Rule.  
- Central RH baselines use full info — reported separately.  
- No confirmatory bank. No realized future in \(\hat{V}\).

## 7. Relation to failed methods

| Prior | Defect relative to EO |
|---|---|
| Race postdecision | MC service capacity; charge rule dominated; failed vs greedy@0.7 |
| Race RH | Timeouts; optimizer rarely chosen; no OT gain |
| DEC-Value | Affine send margin cancels state; not energy EO |
| V3 mechanism | Never tested charge vs feasible commit |

## 8. Mandatory tiny validation (before large runs)

Independently enumerated cases must show \(\arg\max Q\) changes when:

1. Future energy opportunity reverses nearest ranking (both feasible).  
2. Proactive \(\mathrm{CHARGE}\) beats feasible \(\mathrm{COMMIT}\).  
3. Immediate service beats premature charge.  
4. Partial \(z\) beats full.  
5. Full charge necessary.  
6. When \(\hat{V}\) flat, EO-Rule ≡ myopic feasible insertion.  
7. Infeasible \(a\) never selected.

If any fail → repair formulation/code; do not enlarge experiments.
