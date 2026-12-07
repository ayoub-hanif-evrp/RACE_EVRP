# REPRODUCE_FINAL (research_v2, SCOPE-DOWN release)

Scope: reproduces the confirmatory analysis, tables and figures from the frozen rows, a small frozen-evaluation subset, and (with the road graph) the full 800-job confirmatory run. Windows PowerShell commands; Python 3.12.

## 0. Prerequisites and a known gotcha
- Python 3.12 (tested 3.12.10). Pinned versions of the working environment: `reports/research_v2/environment_freeze.txt`; hardware: `reports/research_v2/hardware_snapshot.txt`.
- **Install the `marl` extra even though no learning is used.** `race_casablanca.marl` imports torch at package import, so `pip install -e ".[dev]"` alone fails with `ModuleNotFoundError: torch` (observed in the clean-environment check). Use `".[dev,marl]"` (CPU torch is sufficient).
- The road graph `data/casablanca/roads/casablanca_drive.graphml` is git-ignored. Restore it from user-approved storage or rebuild (`scripts/build_casablanca_release.py`; needs the OSM extract and network access). Expected SHA-256 `AAA0E100E844E2902F854373BC14CAB60C1BCE6DB8C6EB1361740AB387403F49` (present in `data/casablanca/manifests/network_manifest.json`). No public URL exists; none is invented here.

## 1. Setup
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -U pip
.\.venv\Scripts\python -m pip install -e ".[dev,marl]"
$env:PYTHONPATH = (Resolve-Path .\src).Path
$env:PYTHONIOENCODING = "utf-8"
```

## 2. Tests
```powershell
.\.venv\Scripts\python -m pytest tests/research_v2 -q      # information contract, causality, PPO likelihood, BC finiteness, freeze, replay, accounting, DEC smoke
.\.venv\Scripts\python -m pytest -q                         # full suite (see FINAL_REPRODUCIBILITY.md for measured status)
```

## 3. Re-derive analysis, tables and figures (no simulation, seconds)
```powershell
.\.venv\Scripts\python scripts/research_v2/analyze_confirmatory.py
.\.venv\Scripts\python scripts/research_v2/make_final_tables_figures.py
```
Check `rows.json` hash: `Get-FileHash data/casablanca/online_results/research_v2/stage03_confirmatory_R_v1/rows.json -Algorithm SHA256` must equal `16f8586d3aff33e5464a4749f34aff9f52e4b409c30fa9fd6f218b4589d21ce4`.

## 4. Frozen-evaluation subset (needs the graph; ~10 s per job)
```powershell
.\.venv\Scripts\python scripts/research_v2/replay_subset.py --eps 1 --out-run my_replay   # 24 jobs, compares bit-for-bit to frozen rows
```

## 5. Full confirmatory re-run (needs the graph; measured 8429 s for 800 jobs on i7-13700, 15.7 GB)
Requires `configs/research_v2/final_freeze_manifest.json`. Use a **new run id**; never overwrite the frozen run.
```powershell
.\.venv\Scripts\python scripts/research_v2/eval_confirmatory.py --run-id my_rerun
```
The result must hash-match `stage03_confirmatory_R_v1/rows.json` if the code, graph and dependency versions are identical (only the 72-job and 24-job subsets have been verified so far).

## 6. Exploratory diagnostics (dev bank)
```powershell
.\.venv\Scripts\python scripts/research_v2/diagnostics_mechanism.py --exp mechanism --run-id my_mech --n-per-regime 6   # ~35 min
.\.venv\Scripts\python scripts/research_v2/diagnostics_mechanism.py --exp staging   --run-id my_stag --n-per-regime 8  # ~7 min
```

## 7. What cannot be reproduced here
Learned-method training/replication (not performed), external benchmarks (not performed), independent external replication (not available). A clean-environment check by the same author is a self-audit, not independent replication.
