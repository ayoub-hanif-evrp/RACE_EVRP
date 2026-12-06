# Historical artifact index

| Artifact | Provenance | Validity for new claims |
|---|---|---|
| `top_tier/phase5/locked_final_g6.json` | Dirty-tree freeze; g4mask ckpt | Historical under **oracle** F + **legacy staging** |
| `top_tier/phase3_g4_multiseed.json` | Same family | Historical G4 (oracle) |
| `top_tier/phase4/*` | Channel/fleet/energy/G5 | Historical; label unknown if predates later patches |
| `phase3_F_conflict_g4mask_seed0.json` | NaN BC fields; 16 updates | Meta invalid historically; weights preserved |
| `configs/final_locked_manifest.json` | CSC-lite 720 jobs | Pre-MARL track |
| Deleted STAGE/FINAL/RACE_MARL reports | Removed in `75d8394` | Git history only |

**Rule:** never claim a newer commit produced older outputs. New runs go to `data/casablanca/online_results/research_v2/<run_id>/`.
