# Historical artifact index

Raw files are preserved and were not modified. "Validity for new claims" states what a file may support.

| Artifact | Provenance | Validity for new claims |
|---|---|---|
| `data/casablanca/online_results/top_tier/marl_checkpoints/phase3_F_conflict_g4mask_seed0.json` | Historical MARL checkpoint metadata: 16 logged updates, NaN BC final loss and NaN charge accuracy, n = 3840 | Invalid as evidence (HIST-BC-NAN). Weights preserved as historical. |
| `top_tier/phase5/locked_final_g6.json` | Dirty-tree freeze; g4mask checkpoint | Historical, under **oracle** F and **legacy** staging only |
| `top_tier/phase3_g4_multiseed.json` | Same family as above | Historical G4 (oracle) |
| `top_tier/phase4/*` | Channel, fleet, energy and G5 matrices | Historical; provenance label unknown if the file predates later patches |
| `configs/final_locked_manifest.json` | 720 historical CSC-lite jobs | Pre-MARL track; not research_v2 evidence |
| Deleted STAGE / FINAL / RACE_MARL reports | Removed in commit `75d8394` | Git history only (`git show 75d8394^:<path>`) |
| `data/casablanca/online_results/research_v2/stage01_c3_replay_smoke_v1/` | research_v2 Stage 01, dev namespace, 12 runs | Valid for the Stage 01 correctness gate C3; not a performance result |
| `data/casablanca/online_results/research_v2/stage03_*` | research_v2 Stage 03 freeze and diagnostics (see `STAGE03_HANDOFF.md`) | Frozen confirmatory run; diagnostic files are exploratory |

## Rules

1. Never claim that a newer commit produced an older output. Provenance is recorded as "unknown" where it cannot be established.
2. New runs write to `data/casablanca/online_results/research_v2/<run_id>/`.
3. Historical outputs under `top_tier/` are not overwritten.
4. The historical G6 claims were re-verified from committed JSON in Stage 01: 30 scenarios, A/B/C/F = 120 rows,
   F and B identical scenario-level on-time rate in all 30 scenarios.
