# Scientific claim corrections (pivot, post-bf83a5a review)

**Preserve** all historical rows under `data/.../corrective_*` and prior stage artifacts.  
**Do not** reinterpret null findings as PASS. This ledger records reviewer-verified defects in claims and instrumentation.

| ID | Defect | Impact on prior claims | Correction |
|---|---|---|---|
| CC-01 | `dec_value.py`: `Q_SEND − Q_COMMIT = p·reply_benefit − (1−p)·delay_harm − byte_cost` cancels `v_commit` (algebraic typo previously had an extra `+delay_harm` inside the first product). Default margin ≈ **+0.00834** | DEC-Value was not genuine state-dependent VOI | Quarantine VOI superiority claims; require EO value differences that depend on post-decision state |
| CC-02 | `dec_mechanism_core` V3: skips infeasible requests before charge Q; for feasible requests `Q_CHARGE=−0.05` | “Energy opportunity without communication” was **not tested** | Retract V3 energy-opportunity conclusions |
| CC-03 | `corrective_charging_v1`: `casablanca_rows=[]`; synthetic policies all OT=1.0 | Charging study cannot distinguish strategies | Mark charging Casablanca comparison **NOT_RUN**; retag “adaptive_readiness_0.7” as **fixed 0.7 readiness**, not adaptive |
| CC-04 | Fleet wait used `next(iter(self.vehicles))` witness | Wait/timing claims may be viewer-order dependent | Fixed: min wait over per-vehicle local witnesses; documented as shared registry timer (DC-P01) |
| CC-05 | Evaluator looked for `sim.message_ledger`; attribute is `sim.ledger` | All 352 `ledger_peer_bid_bytes` null in baselines_v1 | Fixed in `eval_dev_pilot.py`; historical rows keep nulls — do not backfill silently |
| CC-06 | V0 and V1 both force wait=0 | V1−V0=0 does **not** prove adaptive timing ineffective vs legacy fixed wait | Restrict timing claims to causal vs **legacy fixed wait** contrasts only |
| CC-07 | Development pilots used `energy_binding=False` | Energy opportunity-cost negatives **not generalizable** | Require energy-active diagnostics before EO claims |

Supersedes optimism in `CORRECTIVE_HANDOFF.md` / `MECHANISM_AND_FAILURES.md` where those documents overstated VOI, V3 energy testing, charging adaptivity, or V0/V1 timing evidence. Decision `DEV_NEGATIVE_N` for **selective peer communication** remains; instrumentation corrections do not revive communication as primary contribution.
