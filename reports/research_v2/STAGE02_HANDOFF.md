# STAGE 02 HANDOFF — READY_FOR_STAGE03_R

## Decision

**`READY_FOR_STAGE03_R`**

Candidate: `v2_I_dec_rule` (DEC-rule).  
Comparators: A, B, D, E.  
Excluded: C (broken), J (untrained).

## Evidence summary

Development pilot `stage02_dev_pilot_v1` (576 jobs, research_v2/dev, causal staging):
- I mean OT 0.751 vs B 0.748 / D 0.739 / E 0.740 / A 0.745
- Bytes I/B ≈ 0.16; I beats D and E on OT (bootstrap CI > 0)
- Adverse: conflict delay=0 I < A (disclose in Stage 03)

## Stage 01

Still PASS (`validate_stage01_gates.py`).

## Stage 03 instructions

1. Freeze protocol + clean commit before confirmatory generation.
2. Confirmatory bank: independent `research_v2/confirmatory` seeds only after freeze.
3. Do not train or retune. Route R = rule claim, not learning claim.
4. Primary hypotheses: H1 noninferiority vs B (δ=0.02); H2 ≥25% peer-byte cut vs B; H3 superiority vs D and E at common scenarios.
5. Disclose compute-limited confirmatory n if <50/regime.

## Compute note

Dev pilot wall ≈ 1.7 h for 576 jobs on this machine. Stage 03 core should prefer ≥20/regime (disclose if not 50).
