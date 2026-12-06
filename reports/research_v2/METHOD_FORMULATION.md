# Method formulation — RACE-DEC (provisional)

## Actions

Local factorized / sequenced decisions at event time:

`A ∈ {COMMIT(r), SEND(r), WAIT(Δ), CHARGE(z'), DEFER}`

- **SEND** broadcasts a priced bid; never mutates ownership.
- **COMMIT** via registry claim; exclusive ownership if accepted.
- **WAIT(Δ)** bounded by latest-safe-commit witness under local travel/energy estimates.
- **CHARGE(z')** depot-only; does not erase accepted obligations.

## Local information

`I_i(t)` as in Stage-01 contract. No private peer state, no future requests, no global feas counts.

## DEC-rule (implemented: `policies/dec_rule.py`, id `v2_I_dec_rule`)

1. Compute own insertion check for each announced `r`.
2. `latest_safe ≈ now + slack - safety_margin`.
3. `w = max(0, min(w_max, latest_safe - now - margin))`; if modeled delay `> w`, do not wait for peers.
4. SEND if (urgent slack or low energy flex or local peer contest) and local send budget/cooldown allow; else deterministic public backoff.
5. On assign phase: COMMIT if `self_should_claim(own, delivered_peers)`.
6. Else CHARGE to fixed menu target if idle and no feasible pickup.

**Lemma (conditional, model feasibility only):**  
If insertion check is a conservative witness for travel/service/energy/reserve under the declared traffic model, and the registry atomically rejects duplicate owners, then an accepted COMMIT preserves exclusive ownership and the modeled witness until traffic/energy assumptions change. Point travel estimates are **not** robust bounds. No optimality or deadlock-freedom claimed.

## DEC-learned (Stage 02 candidate; training deferred if compute-limited)

Small local gate over the same shield estimating incremental OT vs priced bytes. Compared to DEC-rule with identical operational commit/charge. Not trained in Stage-01; Stage-02 pilot required before route L.

## Safety tests required

Tiny exact cases: useful comm, worthless comm, stale-peer trap, tight deadline, capacity/battery bind, charge-now vs commit, duplicate claims — see `tests/research_v2/` (extend in Stage 02).
