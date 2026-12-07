# Reproduction (research_v2, Stage 01)

## Lineage

| Item | Value |
|---|---|
| Audit baseline | `75d8394d9d71e9799ec4b4e47c9c248383113025` (review snapshot) |
| HEAD at gate time | `fcd5000721aca1bdcb9596bc6742d2733e68a1dc` (later commits `621d3fb`, `16d6f13`, `fcd5000`) |
| Branch | `research_v2/correctness-foundations` |
| Prompt 01 changes | Uncommitted, on top of `fcd5000`. Archived as `reports/research_v2/logs/stage01_tracked_changes.patch` and `reports/research_v2/logs/stage01_source_manifest.json` (SHA-256 per file) |
| Remote | `origin` (GitHub). Nothing pushed. |

## Environment

The pinned environment is a fresh virtual environment built from `reports/research_v2/environment_freeze.txt`:

```powershell
python -m venv C:\Users\AYOUB\venvs\race_freeze_v2
C:\Users\AYOUB\venvs\race_freeze_v2\Scripts\python.exe -m pip install -r <freeze file without race-evrp, lade-pickup-audit and torch lines>
C:\Users\AYOUB\venvs\race_freeze_v2\Scripts\python.exe -m pip install torch==2.15.0+cpu --index-url https://download.pytorch.org/whl/cpu
C:\Users\AYOUB\venvs\race_freeze_v2\Scripts\python.exe -m pip install --no-deps -e ".[dev,marl]"
```

- Install log: `reports/research_v2/logs/freeze_venv_install.log`.
- Live `pip freeze` of the venv: `reports/research_v2/logs/freeze_venv_pip_freeze.txt`. All 61 pinned lines match exactly, and `pip check` reports no broken requirements.
- OS: Windows 10.0.26300 (Windows 11 build). Python 3.12.10. Hardware: `reports/research_v2/hardware_snapshot.txt`.

Pre-existing system Python had drifted from the freeze (numpy 2.5.3, pandas 3.0.6, networkx 3.6.1, pytest 8.3.3, torch 2.14.0+cpu, and others). It is not used for the gates. The earlier drifted state is recorded here for transparency.

## Commands (in order)

```powershell
# 1. Gate commands, executed by the validator in the pinned venv (records exit status, logs and hashes)
$env:PATH = "C:\Users\AYOUB\venvs\race_freeze_v2\Scripts;" + $env:PATH
python scripts/research_v2/validate_stage01_gates.py --run-commands --allow-open
# 2. Source archive (patch + SHA-256 manifest; no commit, reset or push)
python scripts/research_v2/archive_source_manifest.py
# 3. Re-hash the final documents and archive, then validate strictly
python scripts/research_v2/validate_stage01_gates.py --record-hashes
python scripts/research_v2/validate_stage01_gates.py
# 4. Doc references
python scripts/research_v2/check_doc_refs.py
```

Gate commands (from `stage01_gate.json`):

| Gate | Command | Logs |
|---|---|---|
| C1 | `python -m pytest tests/research_v2/test_research_v2_information_contract.py tests/research_v2/test_research_v2_event_causality.py -q` | `logs/C1_information.log` |
| C2 | `python -m pytest` on PPO, rollout, freeze, BC finiteness, BC label/mask and resume tests | `logs/C2_RL.log` |
| C3 | `python -m pytest tests/research_v2/test_research_v2_trace_replay.py -q && python scripts/research_v2/smoke_replay_casablanca.py` | `logs/C3_physics.log` |
| C4 | `python -m pytest` on accounting and ledger-live tests | `logs/C4_accounting.log` |
| C5 | `python scripts/research_v2/verify_c5_assets.py` | `logs/C5_data.log` |
| C6 | `python -m pytest tests/research_v2 -q && python scripts/research_v2/run.py --split dev --run-id stage01_runner_v1 --resume` | `logs/C6_reproducibility.log` |

## Full regression

`python -m pytest -q` in the pinned venv. Log: `reports/research_v2/logs/pytest_full_freeze_venv.log` (final run, recorded in `stage01_gate.json` evidence). Result (final run): 322 passed, 0 failed, 0 skipped, 1 expected failure (`xfail`, `tests/test_phase2_conflict_po.py`, a superseded historical gate kept as evidence with its threshold unchanged). Exit status 0. Skipped tests would be reported separately and not counted as passed.

## Canonical runner

`scripts/research_v2/run.py` reads `configs/research_v2/stage01_jobs.json`. Job key = SHA-256 of the canonical job plus the config hash. Results are stored per job under `data/casablanca/online_results/research_v2/<run_id>/jobs/`. Completed jobs are never overwritten. `--resume` skips completed jobs and reruns missing or failed ones. Confirmatory and validation splits are refused.

- Fresh run `stage01_runner_v1`: 12 planned, 12 ok, 0 failed.
- Resume of the same run: 12 skipped, 0 executed.
- Served counts from the runner's job records equal the smoke summary for all 12 jobs.

## Outputs

- Gate file: `reports/research_v2/stage01_gate.json` (statuses, exit statuses, evidence and SHA-256 values).
- C3 smoke summary: `data/casablanca/online_results/research_v2/stage01_c3_replay_smoke_v1/summary.json`.
- Runner manifest: `data/casablanca/online_results/research_v2/stage01_runner_v1/run_manifest.json`.
- C5 verification: `reports/research_v2/C5_asset_split_verification.json`.
- BC projection diagnostic: `reports/research_v2/logs/bc_projection_audit.json`.

## Not reproduced here

- Remote CI (`.github/workflows/tests.yml`): not run (no push authorized). Its scope is narrower than the full suite.
- Bit-identical reproduction of the Stage 03 frozen rows on the current code (see `AUDIT_REGISTER.md`, `FREEZE-DRIFT`).
