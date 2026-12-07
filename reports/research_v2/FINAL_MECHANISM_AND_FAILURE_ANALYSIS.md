# FINAL_MECHANISM_AND_FAILURE_ANALYSIS

All mechanism evidence below is **EXPLORATORY** (dev seed bank, small n) unless it comes from the confirmatory rows.

## What the evidence says about communication

| Evidence | Source | Reading |
| --- | --- | --- |
| No-comm A ≥ B, D, E on OT (−0.5 to −0.6 pp, CIs include 0) | confirmatory rows | In these regimes, bid exchange has no demonstrated service value. |
| I − A = +0.51 pp [−0.05, +1.08] | confirmatory rows | DEC-rule not distinguishable from sending nothing. |
| I − I_nosend = −0.49 pp [−1.58, +0.61] (48 cells) | `stage03_diag_mechanism_v1` | The rule's sends are not what produces its OT. |
| Staging ablation: B − A = +5.2 pp (legacy) vs +0.5 pp (causal), 8 episodes | `stage03_diag_staging_v1` | Historical "communication helps in conflict" claim was largely an artifact of initial placement on request snap nodes. |

Interpretation: with causal staging, 3 vehicles and ~24 requests, a registry-assisted local policy resolves most conflicts without peer bids. The DEC-rule's byte savings arise because it sends rarely (≈ 26 kB vs 339 kB), not because it sends better. Where I exceeds D/E/B, the likeliest explanation is that those methods' additional messages and two-phase waiting slightly **hurt** (D, E, B are each ≈ 0.5–0.6 pp below A) while I's rare sends do not; this is consistent with, but not proven by, the data.

## Delay channel

B − A is **positive at 0 s in peak_stress (+3.0 pp) and tight_windows (+2.0 pp)** and **negative at 30 s in every non-conflict regime (−1.7 to −4.3 pp)**. That is the one pattern with a plausible mechanism (stale bids and waits add latency at 30 s). It is exploratory, with 20 episodes per stratum. Stale-bid and deferral counters, matched-wait placebo and ownership-change metrics were not logged in the frozen run, so the channel is not causally isolated.

## Failure cases and negative results (preserved)

1. baseline @ 0 s: I is below A by 1.7 pp (0 wins / 16 ties / 4 losses). Not explained.
2. conflict_dense, historically the headline regime: I − A at 0 s is +1.25 pp [−0.8, +3.5]; no confirmed benefit.
3. Baseline C (random matched-budget) sent 0 bytes (calibration failure); excluded, no matched-budget evidence exists.
4. DEC-learned candidate (route L) never trained; MAPPO/F results from earlier phases remain historical and invalid for confirmatory claims (legacy staging, oracle cert filter, executed-action PPO likelihood).
5. Energy was non-binding (`energy_binding=False`, SOC 0.35; 0 reserve/exhaustion violations in the replay sample). Charging value and nonlinear-charge claims are untested in this experiment.
6. Minimum per-cell OT was 0.208 (B, D, E) vs 0.25 (A, I); worst-case behavior is not notably different.

## What is NOT established

- That any communication protocol improves service over no communication in this benchmark.
- That the DEC-rule's deadline/energy mechanism causes the observed +1 pp over D/E.
- Anything about learning, scaling beyond 3 vehicles, packet loss, charging, or other cities.
