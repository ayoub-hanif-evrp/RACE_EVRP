# Statistical plan (Stage 02 → 03)

## Unit

Scenario/episode (paired). Not request, timestep, or message.

## Estimators

- Paired bootstrap (≥10,000) on scenario IDs; crossed resample of training seeds × scenarios for learned methods (`scripts/research_v2/analyze.py`).
- Report mean/median ΔOT (pp), win/tie/loss, byte ratios with paired CI, per-regime + overall.
- Multiplicity: Holm or predeclared hierarchy; one primary comparison family.
- Candidate practical thresholds (not guarantees): OT within 2 pp of full at matched service; ≥25% relative peer-byte saving vs full; ≥2 pp vs strongest matched baseline — finalize before Stage-03 freeze without seeing confirmatory data.

## Anti-patterns

No CI-overlap tests; no n=3 bootstrap as strong evidence; no silent row drops.
