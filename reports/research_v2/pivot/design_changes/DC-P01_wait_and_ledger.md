# DC-P01 / DC-P02 — Wait witness and ledger attribute (pivot)

**Date:** 2026-12-08  
**Base:** bf83a5a review findings

## DC-P01 Shared assignment wait

**Before:** `viewer = next(iter(self.vehicles))` supplied the only local feasibility/slack witness for the fleet-wide BID_ASSIGN window.

**After:** For each vehicle id (sorted), build `AssignWaitContext` from that vehicle's insertion check and inbox; collect waits for vehicles with `local_feasible=True`; set `wait = min(waits)` (0 if none feasible).

**Semantics:** The BID_ASSIGN clock remains a **shared registry scheduling timer**. Policies still only see their own `AssignWaitContext` when hooked; the environment aggregates local witnesses. This is explicitly **not** private cross-fleet optimization.

## DC-P02 Ledger bytes in evaluator

**Before:** `getattr(sim, "message_ledger", None)` → always None; `ledger_peer_bid_bytes` null on 352 baselines rows.

**After:** `sim.ledger.peer_bid_attempted_bytes()` (+ total/registry). Historical JSON rows **not** rewritten.
