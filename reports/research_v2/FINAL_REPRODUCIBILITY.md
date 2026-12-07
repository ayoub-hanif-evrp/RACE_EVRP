# FINAL_REPRODUCIBILITY

This is a **self-audit / clean-environment reproduction by the original author**, not independent external replication, and it covers a subset, not the full 800-job run.

## Test status (original working environment)
Full suite: `279 passed, 1 xfailed` in 572 s (`reports/research_v2/full_suite_pytest.log`).
- Two stale/superseded historical tests were found and handled **before** this final run, not hidden:
  1. `tests/test_marl_episode_sampler.py::test_curriculum_round_robin` asserted a 3-regime round robin; `conflict_dense` was appended to the curriculum in an earlier phase. Assertion updated to the current 4-regime order.
  2. `tests/test_phase2_conflict_po.py::test_g3_full_beats_none_on_conflict_dense` (historical gate G3, ≥ 5 pp full-vs-none) now fails (+2.1 pp, 4 episodes) with causal staging. Marked `xfail(strict=False)` with the reason recorded; the threshold was **not** weakened. This failure is itself evidence that the old conflict result depended on leaky staging.

## Clean-environment check (fresh clone of `research_v2/correctness-foundations` at `fcd5000`, fresh venv, same machine)
| Step | Result |
| --- | --- |
| `pip install -e ".[dev]"` then `tests/research_v2` | **FAILED at collection**: `ModuleNotFoundError: torch` (log: `clean_env_attempt1_dev_only.log`). The `marl` package imports torch unconditionally; torch is in the optional `marl` extra. Documented in `REPRODUCE_FINAL.md`; code not changed. |
| `pip install -e ".[dev,marl]"` then `tests/research_v2` | 26 passed, 0 failed (`clean_env_attempt2_dev_marl.log`) |
| Graph asset | `casablanca_drive.graphml` is git-ignored; copied from the working directory (SHA-256 `AAA0E100…3F49`, equals the hash in `data/casablanca/manifests/network_manifest.json`). A true from-scratch rebuild (downloads) was **not** attempted. |
| Frozen-evaluation subset (`replay_subset.py --eps 1`) | 24/24 jobs bit-identical to frozen rows; 0 invariant violations |
| Original environment, 3 eps/regime | 72/72 bit-identical; 0 violations |
| Untracked overlay in the clean clone | `replay_subset.py` (written after the freeze) and the frozen `rows.json` were copied in |

Full reproduction of all 800 jobs from a clean checkout was not performed (≈ 2.3 h). Reproduction of derived tables/figures from the frozen rows is scripted (`make_final_tables_figures.py`, `analyze_confirmatory.py`).

## Compute and environment
- Confirmatory run: 8429 s wall for 800 jobs. Replay subset: 848 s / 72 jobs (with concurrent load); clean subset 252 s / 24 jobs.
- Hardware: i7-13700 (16 cores / 24 threads), 15.7 GB RAM, Windows 10.0.26300 (`hardware_snapshot.txt`); Python 3.12.10; torch 2.15.0+cpu; full pins in `environment_freeze.txt`.

## Hashes
- `stage03_confirmatory_R_v1/rows.json`: `16f8586d3aff33e5464a4749f34aff9f52e4b409c30fa9fd6f218b4589d21ce4`
- `stage02_dev_pilot_v1/rows.json`: `a93a464ed2130596eb32ae04bc6a917a196674dd1d868f16add877d3b732b9f7`
- Freeze: git head `16d6f130e0aa08ccefdff747a9b05068a67afffc`, manifest `fcd5000`.

## Not provided
Public archive/DOI (not authorized, not created); LICENSE file; checkpoint index and model card (no learned claim); event-level raw traces (rows are aggregates); non-local-path scrub of historical artifacts; second human or second compute environment.
