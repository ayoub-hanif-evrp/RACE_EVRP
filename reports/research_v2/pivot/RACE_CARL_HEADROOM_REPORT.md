# RACE-CARL Headroom Gate Report

## Decision
**HEADROOM_SUPPORTED** at the decision-fork level. Proceed with residual MARL development.

Episode-level naive one-step improvement does **not** yet beat greedy; learning must convert local counterfactual signal into stable policy improvement.

## Incumbent
Greedy insertion + fixed charge target **0.30** (validated strongest operational policy).

## Headroom experiment (`carl_headroom_v1`)
Paired truncated-horizon forks; **selection futures ≠ evaluation futures**.

| Metric | Value |
|---|---:|
| Probe episodes | 4 |
| Decision records scored | 442 |
| Beneficial on held-out eval | **94 (21.3%)** |
| Episode compare pairs | 8 |
| One-step improved Δ OT | **−0.42 pp** CI [−2.3, +1.5] W/T/L 1/5/2 |

### By family (held-out eval)

| Family | n | beneficial | mean Δ on-time | mean Δ when beneficial |
|---|---:|---:|---:|---:|
| assignment | 171 | **79** | +0.42 | +0.95 |
| charge | 265 | 10 | −0.01 | +0.87 |
| pair (2-vehicle) | 6 | **5** | +0.83 | +1.00 |

Interpretation:
- Largest learnable residual is **assignment / commitment reallocation**, not charging alone.
- Coordinated two-vehicle deviations are rare in the probe menu but often beneficial when present.
- Charging-only deviations rarely help against fixed 30% (consistent with AEOC negative result).
- Local positive fork deltas do not automatically yield full-episode gains without a learned residual policy + fallback.

## Offline Phase A (skeleton)
Trained compact Advantage MLP on headroom labels (`delta_on_time_eval`).
See `data/.../carl_offline_v1/summary.json` for MSE / ranking accuracy.

This is **not** yet a trained competitive MARL agent. It establishes the label pipeline.

## Next implementation (authorized by headroom)
1. Richer feature encoding from live simulator state (not proxy constants).
2. Explicit individual \(A_i\) and pairwise \(I_{ij}\) labels via one-/two-agent counterfactual forks.
3. Offline ranking loss + baseline-zero residual constraint.
4. Cooperative TD fine-tuning with incumbent fallback and ≥5 seeds.
5. Baselines: independent DQN/PPO, MAPPO, VDN/QMIX/DCG-style, rollout teacher, CARL ablations.

## Mathematical target (working)
\[
\widehat A(s,\mathbf a)=\sum_i f_\theta(o_i,a_i)+\sum_{(i,j)\in E(s)} g_\theta(o_i,o_j,a_i,a_j)
\]
with \(\widehat A(s,\mathbf a^0)=0\) and execute \(\mathbf a^0\) unless estimated advantage exceeds a validation margin.

## Artifacts
- `src/race_casablanca/marl/carl_headroom.py`
- `src/race_casablanca/marl/carl_model.py`
- `scripts/research_v2/eval_carl_headroom.py`
- `scripts/research_v2/train_carl_offline.py`
- `data/casablanca/online_results/research_v2/carl_headroom_v1/`
- `data/casablanca/online_results/research_v2/carl_offline_v1/`
