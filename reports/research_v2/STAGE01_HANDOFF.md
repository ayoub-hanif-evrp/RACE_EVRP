# Stage 01 handoff: correctness and foundations

## Status

All six Prompt 01 gates are **PASS** in `reports/research_v2/stage01_gate.json`, each by its recorded command
with exit status 0 (`python scripts/research_v2/validate_stage01_gates.py --run-commands`). Strict validation is
run last (`python scripts/research_v2/validate_stage01_gates.py`). The gate file carries open items that must be read
with it (see "Open items"). Notably, remote CI has not run and the Stage 03 freeze cannot yet be shown bit-identical on
the current code.

## Identity

| Field | Value |
|---|---|
| Audit baseline | `75d8394d9d71e9799ec4b4e47c9c248383113025` |
| HEAD at gate time | `fcd5000721aca1bdcb9596bc6742d2733e68a1dc` (branch `research_v2/correctness-foundations`) |
| Working tree | Dirty. Prompt 01 changes are uncommitted and archived as `reports/research_v2/logs/stage01_tracked_changes.patch` plus `reports/research_v2/logs/stage01_source_manifest.json` (SHA-256 per file). No commit, reset or push was made. |
| Environment | Fresh venv built from `reports/research_v2/environment_freeze.txt`. All 61 pinned lines match exactly (`logs/freeze_venv_pip_freeze.txt`). |

## Verified and falsified findings

Verified and fixed (see `AUDIT_REGISTER.md`): cross-fleet oracle in the certificate filter (P0A-1, P0A-2); private-travel
communication ordering (P0A-3); cross-fleet certificate lookups (P0A-4); request-snap staging (P0A-5); PPO likelihood on the
executed rather than proposed comm action (P0B-1); BC NaN in JSON (P0B-2); message ledger not wired (P0-LEDGER);
MAPPO rollout reset and truncation bootstrap (P0-MAPPO); freeze not verified at trainer level (P0-FREEZE); CI fallback
install (P0-CI).

Falsified or corrected during this pass:

- Legacy staging result "0 in 8 of 8 episodes" was wrong. Recomputed: positive in 7 of 8 episodes, one zero.
- The C5 note claimed bit-identical replay evidence that had not been re-run. Rewritten as not established.
- `REPRODUCTION.md` reported torch 2.15.0+cpu for the local machine; the actual pre-venv install was 2.14.0+cpu.
- Channel loss used a shared action-dependent RNG stream. Replaced by keyed loss.
- Two legacy GAE tests and three BC tests failed under the corrected contracts. Analysis: the GAE tests called the old
  API (truncation now needs the cut-state value); the BC tests used teacher labels outside the legal mask (see BC projection).
- The unseeded rollout test was order-dependent (seeded, with a guard added).

## Changed surfaces

- `sim/environment.py`: ledger wiring (`_deliver_msg`, `_registry_claim`, `_registry_release`, expiry in the drain loop),
  replay log, keyed channel loss (`_drop_packet(key)`), counter fix in the drain loop.
- `sim/message_ledger.py`, `sim/trace_replay.py` (release handling), `sim/lookahead.py` (fork isolation).
- `marl/buffer.py` (truncation GAE with `next_values`), `marl/mappo.py` (persistent rollout, freeze, resume),
  `marl/bc.py` (label/mask guard, teacher projection with counts), `marl/seeding.py`, `marl/__init__.py` (lazy imports).
- `scripts/research_v2/`: `validate_stage01_gates.py` (statuses, commands, exit codes, SHA-256, environment),
  `run.py` (keyed idempotent runner), `verify_c5_assets.py`, `smoke_replay_casablanca.py`, `bc_projection_audit.py`,
  `archive_source_manifest.py`, `check_doc_refs.py`.
- `configs/research_v2/`: `split_protocol.json` (range correction), `stage01_jobs.json` (new).
- `tests/research_v2/`: new `test_research_v2_ledger_live.py`, `test_research_v2_resume.py`,
  `test_research_v2_bc_label_mask.py`, `test_research_v2_runner.py`; extended accounting, trace replay, rollout lifecycle and freeze tests.
- `.github/workflows/tests.yml`: hard-failing install (no fallback), runs `tests/research_v2`.
- `README.md`: research_v2 pointers; removed stage reports marked as archived (git history `75d8394^`).

## Commands executed and exit codes

| Command | Exit | Result |
|---|---|---|
| `python -m pytest tests/research_v2 -q` (pinned venv, before the C2 test fix) | 0 | all passed |
| `python -m pytest -q` full suite (pinned venv, final run, `logs/pytest_full_freeze_venv.log`) | 0 | 322 passed, 0 failed, 0 skipped, 1 xfail |
| `python scripts/research_v2/smoke_replay_casablanca.py` | 0 | 12 of 12 runs ok (C3) |
| `python scripts/research_v2/run.py --split dev --run-id stage01_runner_v1` | 0 | 12 planned, 12 ok |
| `python scripts/research_v2/run.py --split dev --run-id stage01_runner_v1 --resume` | 0 | 12 skipped, 0 executed |
| `python scripts/research_v2/verify_c5_assets.py` | 0 | all 21 checks ok; `drifted_sources=1` (disclosed) |
| `python scripts/research_v2/validate_stage01_gates.py --run-commands` (C2 first run) | 0 | C2 FAIL on order-dependent test (fixed); C1, C3–C6 PASS |
| same, C2 rerun after the seeded fix | 0 | C2 PASS |
| `python scripts/research_v2/bc_projection_audit.py` | 0 | 41 of 384 comm labels projected (10.7%) |
| `python scripts/research_v2/check_doc_refs.py` | 0 (missing refs: 0, final run) | documentation references |

Earlier, the system Python (not the pinned venv) reported 7 failing tests: three BC guard cases, two GAE API cases and
two traffic cases (missing `openpyxl`). All are fixed (see `AUDIT_REGISTER.md`).

## Canonical runner and artifact verifier

- Runner: `scripts/research_v2/run.py --split dev --run-id <id> [--resume]`, jobs in `configs/research_v2/stage01_jobs.json`.
  Keys are SHA-256 of the canonical job plus config hash. Successful records are never overwritten. Failures are recorded with traceback.
- Verifier: `scripts/research_v2/validate_stage01_gates.py` (`--run-commands`, `--record-hashes`, `--allow-open`).

## Smoke metrics (not performance claims)

C3 smoke, dev namespace, 3 vehicles, initial SOC 0.35, one episode per regime:

| Regime | Delay (s) | A served / on time | B served / on time | I served / on time |
|---|---|---|---|---|
| baseline | 0 | 12 / 12 | 12 / 12 | 12 / 12 |
| baseline | 30 | 12 / 12 | 12 / 12 | 12 / 12 |
| conflict_dense | 0 | 9 / 9 | 9 / 9 | 9 / 9 |
| conflict_dense | 30 | 8 / 8 | 10 / 10 | 10 / 10 |

All validator checks pass. Ledger identities equal the legacy counters in every run.

## Open items (not closed in Stage 01)

1. **FREEZE-DRIFT.** `sim/environment.py` changed after the Stage 03 freeze. The frozen rows are not re-verified bit-identically on the current code. Re-executing confirmatory jobs re-touches the confirmatory bank, so this needs an explicit decision.
2. **Remote CI** has not run (no push authorized). Its workflow scope is narrower than the full suite (CI-SCOPE).
3. **BC teacher projection.** The native teacher places about 10.7% of comm labels outside the learner's legal mask on one diagnostic scenario. Projection is applied to the BC dataset only, is counted, and must be reported with any BC result.
4. **Keyed channel loss** is unit-tested but not used in any experiment.
5. **Evaluator** still reads legacy bid counters. They match the ledger on all checked runs. The total versus incremental byte table is not yet published per method.
6. **Runner scope.** The runner implements only the C3 job kind on the dev namespace. There are no validation-split or MARL-training job kinds yet.
7. **Stage 02 and Stage 03 artifacts** predate this Prompt 01 gap closure. They are not re-verified here, and their gates may depend on items 1 and 3.

## Where to continue

Prompt 02 (`research_prompts/02_RACE_EVRP_METHOD_AND_EXPERIMENTAL_DESIGN.md`) starts only after the user's explicit go-ahead. It
should first resolve or formally accept open items 1 to 3.

## Regeneration

See `reports/research_v2/REPRODUCTION.md`.
