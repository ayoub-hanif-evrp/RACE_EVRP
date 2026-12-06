# STAGE 01 HANDOFF — Correctness and foundations

## Status

**Prompt 01 correctness gates C1–C6: PASS** (see `stage01_gate.json`).  
Do **not** start Prompt 02 until an independent re-check of this gate file succeeds.

## Identity

| Field | Value |
|---|---|
| Audit baseline HEAD | `75d8394d9d71e9799ec4b4e47c9c248383113025` |
| Branch | `research_v2/correctness-foundations` |
| Working tree | dirty with Stage 01 patches (not yet committed unless authorized) |

## Verified findings (from reviewed snapshot)

Confirmed then fixed: cross-fleet oracle in F cert filter; private-travel comm ordering; request-snap staging; MAPPO executed-comm likelihood; BC NaN JSON. Historical G6 means verified exactly; freeze was dirty-tree.

## Changed surfaces (high level)

- `marl/env.py` — `cert_filter_mode` local/oracle; public comm order; causal staging hook
- `marl/staging.py` — depot-neighborhood staging + `stable_u32`
- `marl/mappo.py` — proposed-action PPO likelihood
- `marl/bc.py` + `train_race_marl.py` — finite metrics / `allow_nan=False`
- `marl/g3_comm_value.py`, `g5_nl_charge.py` — causal staging
- `sim/message_ledger.py`, `sim/trace_replay.py` — accounting + independent replay
- `tests/research_v2/*` — C1–C4 regressions
- `scripts/research_v2/{run,validate_stage01_gates}.py`
- `configs/research_v2/split_protocol.json`
- `reports/research_v2/*`

## Commands executed (exit 0)

1. `python -m pytest tests/research_v2 -q` → 24 passed, 1 skipped
2. `python scripts/research_v2/run.py --split dev --run-id stage01_smoke_init`
3. `python scripts/research_v2/validate_stage01_gates.py` (after gate+handoff present)

## Known limitations (carry to Stage 02)

1. Wire `MessageLedger` into live `OnlineSimulator` sends (module+unit tests exist).
2. MAPPO complete-episode / cross-chunk continuation.
3. Broader native↔MARL identical-schedule replay on Casablanca smoke.
4. Do **not** materialize confirmatory split; do **not** use old locked_final for new tuning.
5. Historical top_tier F ≠ research_v2 local-filter primary method — retrain required in Stage 02.

## Where Stage 02 continues

`research_prompts/02_RACE_EVRP_METHOD_AND_EXPERIMENTAL_DESIGN.md` after independent gate verification. Method ID registration, fair baselines, development/validation banks only — **no confirmatory evaluation**.

## Regenerating

See `REPRODUCTION.md`. Preserve all historical artifacts under `top_tier/`; write new runs only under `online_results/research_v2/<run_id>/`.
