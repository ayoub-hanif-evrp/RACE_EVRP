# Method and information contract (corrective)

## Information

At event time t, each vehicle i may use: own state/commitments, announced requests, delivered peer/registry messages, public config and energy model. Forbidden: live simulator escape hatch, hidden peer feasibility, realized future demand.

## Actions

Finite set: `COMMIT(r)`, `WAIT(r,δ)`, `SEND(r)` (broadcast bid; no ownership), `CHARGE(z')`, `DEFER`.
Physical shield (`check_insertion` / registry claim) is identical across methods.

## Latest-safe wait (DEC-rule-causal)

Given local insertion witness with deadline slack s and safety margin m:
\[
w_{\mathrm{safe}}=\max\bigl(0,\min(w_{\max}, s-m)\bigr).
\]
Margin applied once. If modeled reply latency \(\delta > w_{\mathrm{safe}}\), wait \(=0\).
**Lemma (conditional):** If a feasible insertion witness exists at t with slack s and waiting does not change the physical state except for time advance under the modeled travel, then waiting at most \(w_{\mathrm{safe}}\) preserves that witness under the point-estimate travel model. **Not claimed:** robust safety under stochastic traffic; deadlock freedom; optimality.
**Counterexample:** if \(s < m\), \(w_{\mathrm{safe}}=0\) (test `test_lemma_wait_preserves_witness_only_under_assumptions`).

## DEC-value (local VOI)

\[
U \approx \hat S - \lambda_b \frac{B}{B_{\mathrm{ref}}}
\]
with \(\hat S\) a myopic local service opportunity in \([0,1]\) OT units.
\[
\begin{aligned}
Q_{\mathrm{commit}}&=\hat S_{\mathrm{own}},\\
Q_{\mathrm{wait}}&=\hat S_{\mathrm{own}}-\varepsilon_{\mathrm{delay}},\\
Q_{\mathrm{send}}&=(1-p)\,(\hat S_{\mathrm{own}}-h)+p\,(\hat S_{\mathrm{own}}+b)-\lambda_b\frac{B_{\mathrm{send}}}{B_{\mathrm{ref}}}.
\end{aligned}
\]
SEND only if \(Q_{\mathrm{send}}>\max(Q_{\mathrm{commit}},Q_{\mathrm{wait}})\). No use of the unknown reply content before delivery. Parameters registered in `DECValueConfig` before pilots.

## Pseudocode (decision)

```
on_decision(obs, actions, reason):
  if bid_exchange or physical:
    for task in announced ordered by deadline:
      if shield forbids: continue
      Q = evaluate_Q(obs, task)   # DEC-value; or rule gates for DEC-rule-causal
      if reason allows send and argmax Q == SEND: broadcast bid; cooldown
  if bid_assign or physical:
    for task: if self_should_claim(own, delivered peers): claim; return
    maybe readiness charge from battery_kwh_max * target_soc
```

## Code links

- `src/race_casablanca/policies/dec_rule_causal.py`
- `src/race_casablanca/policies/dec_value.py`
- `src/race_casablanca/sim/policy_api.py` (`AssignWaitContext`)
- `src/race_casablanca/sim/environment.py` (wait context construction)
