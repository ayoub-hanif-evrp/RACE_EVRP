# Training and validation plan (Stage 02)

## Seeds

Separate policy-init, scenario, and channel streams (`split_protocol.json`). Legacy “3 env seeds × 1 checkpoint” ≠ 3 trainings.

## Targets (engineering, not sufficiency proof)

- ≥2000 complete procedural episodes for primary learned models **or** documented compute-limited saturation.
- ≥5 independent training seeds (target 10) per primary learned method.
- Validation: ≥20 scenarios/regime; select by OT then bytes then earlier checkpoint.
- No confirmatory access; no old locked_final tuning.

## Status

**NOT_RUN** — DEC-learned not trained this session. DEC-rule requires no training.
