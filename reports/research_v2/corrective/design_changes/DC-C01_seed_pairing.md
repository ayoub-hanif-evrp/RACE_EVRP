# DC-C01 — Separate exogenous seed streams (registered before code change)

**Problem verified at HEAD `2e70334`.**
`scripts/research_v2/eval_dev_pilot.py` calls `_run_policy(... seed=seed + _stable_u32(method_id, delay_s) % 997 ...)`.
Inside `_run_policy`, staging uses that same `seed`:
`staging_seed=stable_u32("staging", "research_v2/dev", seed, episode["scenario_id"])`.
Therefore different methods and delays start vehicles at different graph nodes on
`conflict_dense`. Causality of staging does not imply pairing across methods.

**Change.**
Named streams, no method id in exogenous hashes:
- `scenario_seed` — episode generator seed (unchanged).
- `staging_seed` — `stable_u32("staging", bank, scenario_id, staging_mode, staging_replicate)` only.
- `sim_seed` / channel — `stable_u32("sim", scenario_seed, delay_s, loss_p)` (no method).
- `policy_seed` — may include method id; used only for policy RNG.

Log initial fleet hash (node, SOC) per run; abort paired matrix if hash mismatch across methods for the same (scenario, delay, staging).

**Historical impact.** Stage02/03 C/I and J/I contrasts remain historical estimates until corrected paired reruns. Not erased.
