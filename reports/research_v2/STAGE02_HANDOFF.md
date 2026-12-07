# STAGE 02 HANDOFF — READY_FOR_STAGE03_R

## Decision

**`READY_FOR_STAGE03_R`**

Candidate: `v2_I_dec_rule` (DEC-rule).  
Primary comparators: A, B, C (byte-matched), D, E.  
Negative ablation: `v2_J_dec_learned` (trained; does not beat I).

The earlier v1 route R (`STAGE02_HANDOFF_v1_WITHDRAWN.md`) was withdrawn because it preceded the learned ablation and the matched-budget control. Those are now complete. Route R is re-selected on the completed evidence.

## Identity

- HEAD: `fcd5000` (branch `research_v2/correctness-foundations`), uncommitted working tree.
- Pinned environment: `C:\Users\AYOUB\venvs\race_freeze_v2` (61/61 match to `environment_freeze.txt`).
- Stage 01 still PASS.

## Evidence that supports R

1. **Selectivity at matched bytes (DC-01).** I beats byte-matched random C by +1.09 pp [+0.32, +1.88] on 96 development keys. C/I byte ratio = 1.02 (ratio of sums). Budget calibrated on `research_v2/val` only.
2. **Learning does not add value (DC-02 / DC-02a).** J − I = −0.41 pp [−0.90, +0.04] on development (crossed bootstrap over 5 seeds × 96 keys). REINFORCE barely moved weights (L2 change 0.19). Selected checkpoints are near-identical BC greedy approximations of the rule. Across-seed OT SD = 0.00023.
3. **I vs D/E.** Positive OT gaps (+1.19 / +1.15 pp) with fewer bytes, but D and E are **not** budget-matched. Do not claim equal-budget superiority over D/E.

## Evidence that limits the claim

- I − A = +0.60 pp [−0.06, +1.30]: value of communication over no communication is **not** established.
- Conflict_dense does not favour I over B.
- D/E matched-budget sweep, tiny-instance suite, charging study, and prior-art baselines are not run.
- J training is compute-limited (320 learned episodes per seed vs the 2000-episode target). Seed independence is weak.
- K and L ablations not run (J collapsed to BC greedy; they would not isolate learning).
- Novelty must stay narrow: registry-assisted local deadline/energy-aware commitment.

## Artifacts

| Run | Split | Role |
|---|---|---|
| `stage02_dev_pilot_v1` | dev | Kept; C invalid (0 bytes) |
| `stage02_val_calibration_v1` | val | Source of C's byte budget |
| `stage02_dev_pilot_v2` | dev | Current A/B/C/D/E/I matrix (576/576) |
| `stage02_dec_learned_v1` | train + val | J training (5 seeds) |
| `stage02_dev_J_v1` | dev | J development evaluation (480 rows) |

Design changes: `STAGE02_DESIGN_CHANGES.md` (DC-01, DC-02, DC-02a).  
Results: `DEVELOPMENT_RESULTS.md`. Gate: `stage02_gate.json` (schema v3).

## Stage 03 instructions

1. Route R = rule claim, not learning claim. J is a documented negative ablation only.
2. Primary hypotheses (unchanged from the statistical plan): H1 noninferiority vs B (δ = 0.02); H2 ≥ 25% peer-byte cut vs B (name the estimand: ratio of sums vs mean of ratios); H3 superiority vs D and E at common scenarios. Disclose that D/E are not budget-matched.
3. Do not retune. Do not train. Confirmatory bank only after freeze.
4. Prior Stage 03 (`SCOPE-DOWN`) was executed under the withdrawn v1 route R. Re-validate before relying on those conclusions; the environment and code have since changed (FREEZE-DRIFT from Prompt 01).
5. Disclose all limitations listed above in any manuscript.

## Where to continue (optional before Stage 03)

Still open inside Stage 02, not blocking the R route but strengthening it if done:
1. Matched-budget sweep for D and E.
2. Exact tiny-instance suite (§2.3).
3. Charging study (§3.3).
4. Prior-art baselines (CBBA / AC-DMTA-style / ETCNet-style) and central RH/ALNS.
5. Access and cite the AC-DMTA and dynamic EVRP full texts.

Do not start Prompt 03 until the user explicitly says so.
