# Physical validation (research_v2, Stage 01)

## Units

time s; distance m; energy kWh; mass kg; SOC as a fraction of battery capacity.

## Charging

`charge_duration_s = 3600 * (T(soc_to) - T(soc_from))`, with `T` the piecewise-linear cumulative hours.
In the CC-CV taper, charging power declines, so `T(SOC)` is convex over the taper. The earlier
"concave" wording in `energy.py` was corrected (AUDIT_REGISTER `LIT-ENERGY`).

Charging is **depot-only**. No charger-queue or multi-station model is claimed.

## Independent replay (C3)

`race_casablanca.sim.trace_replay.validate_trace` replays an exported event trace (`OnlineSimulator.replay_export()`)
without policy feasibility code. It checks duplicate owners, premature service, capacity, reserve, charging
away from the depot, and release/reassignment consistency (a reassignment requires a preceding `release`).

Tests:

- `tests/research_v2/test_research_v2_trace_replay.py`: clean trace accepted; duplicate owner, charge-not-at-depot,
  premature service and reassignment-without-release rejected; reassignment with release accepted.
- `tests/research_v2/test_research_v2_ledger_live.py`: live traces from several policies, delays and loss levels
  validate; a low-SOC live trace containing charging validates; a corrupted live trace is rejected; fork isolation holds.

### Casablanca smoke (C3 evidence)

Command: `python scripts/research_v2/smoke_replay_casablanca.py`
Output: `data/casablanca/online_results/research_v2/stage01_c3_replay_smoke_v1/summary.json` (`all_ok = true`, 12/12 runs).

Scope: the `research_v2/dev` seed namespace, regimes `baseline` and `conflict_dense`, methods A (no comm), B (full comm)
and I (DEC rule), delays 0 s and 30 s, one episode per regime (3 vehicles, initial SOC 0.35), procedural Casablanca network.

| regime | delay | method | validator ok | served | on time | violations | ledger identities equal |
|---|---|---|---|---|---|---|---|
| baseline | 0 | A / B / I | yes | 12 / 12 / 12 | 12 / 12 / 12 | none | yes |
| baseline | 30 | A / B / I | yes | 12 / 12 / 12 | 12 / 12 / 12 | none | yes |
| conflict_dense | 0 | A / B / I | yes | 9 / 9 / 9 | 9 / 9 / 9 | none | yes |
| conflict_dense | 30 | A / B / I | yes | 8 / 10 / 10 | 8 / 10 / 10 | none | yes |

No unexplained violations occurred in the mandatory smoke traces.

Limits: this is an internal-consistency check of the simulator on one episode per regime. It is not a
performance result, and it does not validate the EV energy model against measured Casablanca vehicle data.
The energy and travel-time assumptions are modelled and labelled as such (see `DATA_AND_SPLIT_PROTOCOL.md`).

## Caps

`max_decisions` truncation must be labelled. The same cap applies to all methods within a comparison.
Truncated episodes are recorded through the `truncated_budget` info flag in the environment.
