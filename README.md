# RACE-EVRP — Casablanca online electric pickup research

Reproducible research platform for **online electric parcel pickup** in **Casablanca, Morocco** (`casablanca_release_v1`).

Casablanca is the sole primary geographical research environment. This repository does not use Chinese delivery logs (LaDe, Jilin, or related cities) as demand or calibration data.

## Current research status (research_v2, branch `research_v2/correctness-foundations`)

**Final decision: SCOPE-DOWN** (leakage-corrected synthetic benchmark + pre-registered negative result). See `reports/research_v2/PUBLICATION_DECISION.md`.

- Pre-registered confirmatory run `stage03_confirmatory_R_v1` (800 jobs, 0 failures): the local DEC-rule beats full, urgency-gated and event-triggered bid exchange by about 1 pp on-time rate with 16% of full-communication peer-bid bytes, but is **not distinguishable from no communication** (+0.5 pp, CI includes 0). No communication benefit is demonstrated in this regime.
- Earlier "RACE-MARL / communication helps in conflict" results (`reports/TOP_TIER_*`) are **historical and superseded**: they used legacy request-snap staging and an oracle certificate filter. They are preserved, not valid for confirmatory claims.
- Not done: learned-candidate replication, scaling, charging sensitivity, packet loss, external benchmarks, full event-level replay, wired message ledger.
- Reproduce: `REPRODUCE_FINAL.md`. Data attribution: `NOTICE`. Draft paper: `paper/research_v2/`.

## Historical stage table (superseded where it conflicts with the section above)

> Many reports/STAGE* (archived, see git history), reports/RACE_MARL_* (archived, see git history) and `reports/FINAL_*` documents named below were removed from the working tree in commit `75d8394` (cleanup). They are **not deleted from history**: restore any with `git show 75d8394^:reports/<NAME>.md`. Links in this table that point to them are therefore dead in the working tree by design.

| Stage | Status |
| --- | --- |
| 1 — Casablanca benchmark | Frozen release `casablanca_release_v1` |
| 2 / 2.1 — Online EVRP simulator + non-learning baselines | Operational |
| 3A — Communication ablation | Complete; communication **not** selected as primary novelty |
| 3B — Non-learning RACE commitment method | Complete; acceptance **PARTIAL** |
| 3C — Fair mechanism validation | Complete; acceptance **FAIL** for inverse-slack RACE |
| 4A — Post-decision service-capacity pilot | Complete; acceptance **FAIL** (see reports/STAGE4A_RESEARCH_DECISION.md (archived, see git history)) |
| 4B — Charging-and-commitment reformulation | Complete; acceptance **PARTIAL** (see reports/STAGE4B_HANDOFF.md (archived, see git history)) |
| 5 — RACE-RH charging-aware optimizer | Complete; acceptance **PARTIAL** (see reports/STAGE5_HANDOFF.md (archived, see git history)) |
| 5.1 — Optimizer repair + decision gate | Complete; decision **B** — no methodological advantage (see reports/STAGE5_1_HANDOFF.md (archived, see git history)) |
| 6 — Scientific credibility + final evidence | Complete; honest negative for RACE-RH (reports/STAGE6_HANDOFF.md (archived, see git history)) |
| 7 — RACE-COMM (energy-certified selective bidding) | Non-learning protocol repaired; larger delayed pilot (`reports/RACE_METHOD_DECISION.md`) |
| 8 — RACE-MARL (MAPPO CTDE) | Historical Stage 8 results **invalid for claims**; see 8.1 |
| 8.1 — MAPPO correctness repair | Gates 1–3 **PASS**; selective novelty **PARTIAL** (reports/RACE_MARL_8_1_HANDOFF.md (archived, see git history)) |

**Distinguish carefully:**
- **Rule-based multi-agent coordination** = `RaceCooperativePolicy` (hand-coded bids / selective trigger).
- **Genuine MARL** = `src/race_casablanca/marl/` MAPPO with neural actor/critic, PPO updates, checkpoints.

**RACE-RH:** retained negative control. Optional install: `pip install -e ".[marl]"`.

## Install

Python 3.11+ required.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -U pip
.\.venv\Scripts\python -m pip install -e ".[dev]"
```

## Reproduce

### Stage 1 release integrity

Dependency order: boundary → network → candidates → demand weights → scenarios.

```powershell
.\.venv\Scripts\python scripts\build_casablanca_release.py
.\.venv\Scripts\python scripts\verify_benchmark_release.py --light
.\.venv\Scripts\python -m pytest
```

Full validation (local Morocco PBF): `scripts\verify_benchmark_release.py`.

### Online baselines and RACE (Stages 2–3B)

```powershell
.\.venv\Scripts\python scripts\run_stage2_1_baselines.py
.\.venv\Scripts\python scripts\run_stage3a_communication.py
.\.venv\Scripts\python scripts\run_stage3b_race.py
.\.venv\Scripts\python scripts\run_stage3c_race.py
.\.venv\Scripts\python scripts\run_stage4a_pilot.py
.\.venv\Scripts\python scripts\run_stage4b_exact_toys.py
.\.venv\Scripts\python scripts\run_stage4b_charging_gap.py
.\.venv\Scripts\python scripts\run_stage5_race_rh.py
.\.venv\Scripts\python scripts\run_stage5_1_decision.py
.\.venv\Scripts\python scripts\generate_evaluation_ensemble.py --per-regime 20
.\.venv\Scripts\python scripts\generate_evaluation_ensemble.py --locked --locked-per-regime 10
.\.venv\Scripts\python scripts\run_stage6_credibility_checks.py
.\.venv\Scripts\python scripts\run_stage6_final_comparison.py
.\.venv\Scripts\python scripts\run_stage6_failure_diagnosis.py
.\.venv\Scripts\python scripts\run_stage6_sensitivity.py
.\.venv\Scripts\python scripts\train_race_marl.py --mode smoke
.\.venv\Scripts\python scripts\run_stage81_repair.py
.\.venv\Scripts\python scripts\run_stage81_fair_matrix.py --skip-train
.\.venv\Scripts\python -m pytest tests/test_marl_time_axis_and_gae.py tests/test_marl_factorized_actions.py tests/test_marl_reward_accounting.py tests/test_marl_peer_bid_features.py tests/test_marl_delayed_communication.py tests/test_marl_training_generalization.py tests/test_race_marl_smoke.py
```

Stage 4A post-decision policy: `src/race_casablanca/policies/race_postdecision.py`.  
Stage 4A decision: reports/STAGE4A_HANDOFF.md (archived, see git history).  
Stage 4B handoff: reports/STAGE4B_HANDOFF.md (archived, see git history).  
Stage 5 RACE-RH: `src/race_casablanca/policies/race_rh.py`, reports/STAGE5_HANDOFF.md (archived, see git history).  
Stage 5.1 decision: reports/STAGE5_1_FINAL_METHOD_DECISION.md (archived, see git history) (**B**).  
Stage 6: reports/STAGE6_HANDOFF.md (archived, see git history), evaluation ensemble `data/casablanca/evaluation_v1/`.

## Data layout

```text
data/casablanca/
  raw/                 # downloaded sources (local)
  roads/               # GraphML / GeoPackage network
  traffic/             # processed TTI profiles
  zones/               # study boundary and crosswalk
  pickup_candidates/   # OSM-derived candidates
  scenarios/           # generated requests and witnesses (release v1)
  evaluation_v1/       # Stage 6 synthetic eval ensemble (not new real orders)
  fleet/               # vehicle and depot configs
  manifests/           # checksums and provenance
  online_results/      # Stage 2–6 experiment CSVs/JSON
```

Large raw downloads and heavy GraphML/GeoPackage exports are gitignored; manifests record provenance.

## Key reports

- Research v2 (current): `reports/research_v2/STAGE01_HANDOFF.md`, `reports/research_v2/stage01_gate.json`, `reports/research_v2/PUBLICATION_DECISION.md`.
- Earlier stage reports (Stages 1–8.1) were superseded and removed in commit `75d8394`. They remain retrievable from git history, for example `git show 75d8394^:reports/STAGE1_RELEASE_HANDOFF.md`.

## Attribution and licenses

- OpenStreetMap data: © OpenStreetMap contributors, ODbL.
- Casablanca traffic workbook: Rouky & Bousouf, Mendeley Data, DOI 10.17632/8hj76bpzpv.1, CC BY 4.0.
- Population statistics: Haut-Commissariat au Plan (HCP), RGPH 2024.

## Scientific boundary

Synthetic pickup requests are **not** observed Casablanca customer orders. Electric-vehicle energy, depot charging, and package attributes are **modeled assumptions**. Zonal Waze-derived TTI values do **not** provide edge-specific traffic calibration. Reduced initial-SOC experiments are **hypothetical operational stress**, not measured Casablanca fleet SOC.
