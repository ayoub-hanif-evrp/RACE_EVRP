# FINAL_STATISTICAL_AUDIT

## 1. Independent recomputation

Three code paths were compared on the same `rows.json` (SHA-256 `16f8586d…21ce4`):

| Path | I − B | I − D | I − E | bytes I/B | I − A |
| --- | --- | --- | --- | --- | --- |
| `analyze_confirmatory.py` (registered, numpy) | +1.11 [+0.35,+1.91] | +1.11 [+0.29,+1.97] | +1.01 [+0.15,+1.89] | 0.163 [0.141,0.187] | n/a |
| Independent pure-Python re-implementation (different RNG stream) | +1.11 [+0.34,+1.91] | +1.11 [+0.28,+1.98] | +1.01 [+0.15,+1.89] | 0.163 [0.141,0.186] | +0.51 [−0.06,+1.07] |
| `make_final_tables_figures.py` (fixed seed 20260101) | +1.11 [+0.35,+1.91] | +1.11 [+0.29,+1.99] | +1.01 [+0.15,+1.90] | 0.163 [0.141,0.187] | +0.51 [−0.05,+1.08] |

Means agree to machine precision; CI endpoints agree to ±0.02 pp (Monte-Carlo error). Not an external replication: same author, same data.

## 2. Resampling-unit sensitivity (key audit finding)

The registered bootstrap resamples the 160 (scenario, delay) cells. The two delays of one scenario share a request stream, so cells are correlated and these CIs can be slightly anti-conservative. A scenario-cluster bootstrap (80 clusters, delays averaged within scenario):

| Contrast | Mean | 95% CI |
| --- | --- | --- |
| I − B | +1.11 pp | [+0.39, +1.84] |
| I − D | +1.11 pp | [+0.39, +1.85] |
| I − E | +1.01 pp | [+0.23, +1.81] |
| I − A (exploratory) | +0.51 pp | [−0.16, +1.21] |
| B − A (exploratory) | −0.60 pp | [−1.28, +0.06] |
| bytes I/B | 0.147 | [0.122, 0.172] |

Conclusions unchanged; the registered CIs were not materially anti-conservative here.

## 3. Estimand notes

- H2 was registered as the mean of per-cell ratios (0.163). The ratio of total bytes is 0.077. The two differ because per-cell ratios are dominated by cells where B sends little. Both satisfy the < 0.75 criterion. Neither includes registry/claim traffic (only attempted peer-bid payload), so H2 is a **peer-bid-channel-only** result.
- Macro (per-cell mean) vs micro (pooled served/released): A 0.7477/0.7467, B 0.7417/0.7410, D 0.7417/0.7420, E 0.7428/0.7427, I 0.7528/0.7554 (`macro_vs_micro.csv`). Orderings agree.
- Ties are common (71–83 of 160 cells per contrast): episodes appear to have about 24 requests (observed minima 5/24 and 6/24), so OT moves in steps of about 4 pp per episode and a mean difference of ~1 pp corresponds to a few requests across 160 cells.

## 4. Design weaknesses that limit interpretation (not fixable after unblinding)

1. **Wrong strongest comparator in the registered family.** H1 compared against B, but B turned out to be dominated by no-communication A in this regime. Noninferiority to a dominated comparator and byte savings relative to it are satisfied by sending nothing. The Stage-02 plan called for a ≥ 2 pp margin over the strongest matched baseline; that baseline (A) was not in the registered superiority family and the observed +0.5 pp (CI includes 0) does not meet it. This is recorded as a design limitation of the registration, not corrected retroactively.
2. **Statistical vs practical significance.** H3 required only CI > 0. Observed +1.0/+1.1 pp is below the 2 pp practical threshold from `STATISTICAL_PLAN.md`.
3. **Tuning asymmetry.** I's thresholds descend from earlier historical development (deadline slack 450 s, energy-flex 12 kWh) on legacy-staged conflict_dense; D/E use library defaults and were not re-tuned to a matched byte budget. No matched-budget Pareto sweep exists.
4. **Precision.** n = 20 episodes/regime (planned 50) was a pre-freeze compute decision; regime-level contrasts are exploratory and underpowered.
5. **Multiplicity.** The registered hierarchy (H1 → H2 → H3 with an intersection rule for H3) is respected. All other contrasts are exploratory and uncorrected; none is used for a claim.
6. **Delay levels.** Only {0, 30 s}; no loss. Delay is not an independent replicate.
7. **No training-seed axis.** The candidate is a deterministic rule; learning-related inference (rliable-style seed×scenario uncertainty) is not applicable and was not performed.

## 5. Verdict

The registered statistics are correctly computed and robust to the resampling unit. They are narrower evidence than their PASS labels suggest: the registered family did not test the comparison that matters most (vs no communication).
