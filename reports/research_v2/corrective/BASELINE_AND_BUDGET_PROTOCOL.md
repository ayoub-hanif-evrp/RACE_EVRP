# Baseline and budget protocol (corrective)

## Same-core requirement

Same-core V0–V4 (+placebo/nosend) implemented in `dec_mechanism_core.py` and run as `corrective_mechanism_v1` / `mech_*` in `corrective_baselines_v1`. Competitive RaceCooperative A/C/periodic/native remain for whole-policy comparison.

## Budget grid

Val-calibrated registry: `configs/research_v2/matched_budget_registry.json` (source `stage02_val_calibration_v1`).  
Matched C run on corrective_baselines_v1. Hard byte-cap path for selective/event (D/E matched) wired in `race_cooperative.py`; full D/E matched grid not expanded after communication-null mechanism result.

## Prior-art-inspired

| Baseline | Status |
|---|---|
| AC-DMTA-inspired | Code + baselines_v1 (**inspired**, not reproduction) |
| CBBA/CBAA-inspired | Code + baselines_v1 (**inspired**) |
| ETCNet-inspired | BLOCKED (learning not pursued) |
| Central RH (+ charge-aware option) | baselines_v1 `v2_central_rh` |
| Native RACE selective | baselines_v1 `v2_native_race` |

## Charging study

Enum instances A/B/C + synthetic fixed-target / adaptive / V3: `corrective_charging_v1`.
