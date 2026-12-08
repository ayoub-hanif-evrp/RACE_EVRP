# P0 audit (Prompt 04)

**HEAD audited:** `2e70334941ad1d7d206e15fb725fcaf0e8e9e991` (matches reviewing agent).

## Findings

### P0-1 Seed pairing (CONFIRMED, FIXED DC-C01)

- **Evidence:** `eval_dev_pilot.py` used `seed + _stable_u32(method_id, delay_s) % 997` as the sim seed, then `staging_seed=stable_u32(..., seed, scenario_id)`.
- **Impact:** Different methods/delays started at different nodes on `conflict_dense`. Stage02 I−C +1.09 pp and J−I −0.41 pp are **historical**, not paired under corrected streams.
- **Fix:** Named streams; staging independent of method and delay; sim/channel independent of method. Initial fleet hash logged. Tests: `test_corrective_p0_seed_and_wait.py`.

### P0-2 Wait hook (CONFIRMED, FIXED DC-C02)

- **Evidence:** `DECRulePolicy.assignment_wait_for_request` returned fixed 60 s; env called `wait_fn(self, request_id)` with live simulator; `RaceCooperativePolicy` consumed the live sim.
- **Fix:** `AssignWaitContext` only; env builds context; `DECRuleCausalPolicy` computes witness-bounded wait; legacy fixed wait preserved as `v2_I_legacy_fixed_wait`.
- **Tests:** zero-delay → 0; tight slack → 0; fitting delay → wait=delay.

### P0-3 Hardcoded 40 kWh (CONFIRMED, PARTIAL FIX)

- DEC rule charge target and learned features used 40.0. Now read `obs.battery_kwh_max` from energy model when available; 40.0 remains last-resort fallback.

### P0-4 Accounting / Stage01 revalidation

- Ledger and keyed loss remain from Prompt 01. Primary analysis still reports `n_bid_bytes` with note to prefer ledger when available.
- `tests/research_v2` + new corrective tests: **PASS** after DC-C01/C02 (81+9). Full suite and clean-checkout smoke: see COMPUTE_AND_REPRODUCTION.md (run during this cycle).
- Remote CI: **NOT_RUN** (no push authorized this prompt).

### P0-5 Freeze drift

- Historical Stage03 freeze at older code remains quarantined. Not overwritten. New corrective source snapshot to be archived at handoff.

## Gate implication

P0 implementation items required for fairness are addressed in code+tests. Historical Stage02/03 numerical claims are **not** re-certified by this audit alone; they require corrected paired reruns (in progress under `corrective_dev`).
