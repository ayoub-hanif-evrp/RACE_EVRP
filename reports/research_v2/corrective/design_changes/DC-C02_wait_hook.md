# DC-C02 — Request-aware wait without raw simulator access (registered before code change)

**Problem verified at HEAD `2e70334`.**
1. `DECRulePolicy.assignment_wait_for_request(request_id, now_s)` returns
   `min(w_max, safety_margin)` = 60 s unconditionally; ignores request, delay, travel, reserve.
2. `OnlineSimulator._maybe_decide` calls `wait_fn(self, request_id)`, giving policies the live simulator.
3. `RaceCooperativePolicy.assignment_wait_for_request(sim, request_id)` uses that live sim
   (and can probe insertions under coordinator_assisted).

**Change.**
- Env passes a `AssignWaitContext` dataclass (request_id, now_s, message_delay_s, tw_end_s,
  n_roster_competitors, n_fresh_peer_bids_for_viewer, local_deadline_slack_s, local_energy_flex_kwh,
  expects_delayed_peers) — no live simulator object.
- DEC-rule-causal computes `w_safe = max(0, min(w_cap, t_latest - t - margin))` from a local
  insertion witness; returns 0 if delay≈0 or no useful response can arrive.
- Legacy DECRulePolicy kept as `v2_I_legacy_fixed_wait` (frozen historical behaviour).
- RaceCooperativePolicy wait uses the same context fields (decentralized signals only by default).

**Not claimed.** Robust safety under stochastic traffic; deadlock freedom; optimality.
