# Baseline fairness (Stage 02 design)

All online methods share: causal scenarios/starts, graph, OnlineSimulator, physical feasibility, deadline/shift, registry, exogenous decision opportunities, charge menu (unless charging treatment), channel model, and measurement ledger.

## Rules

- No future realizations except clairvoyant reference N.
- No weakening baselines (poor tuning / waiting for nonexistent messages).
- Equal-budget comparisons within ±5% mean attempted peer bytes or labeled unmatched.
- Registry/common overhead counted in end-to-end bytes.
- Oracle best-opener is **diagnostic only**.

## Core IDs

See `configs/research_v2/method_registry.json` (`v2_A`…`v2_N` family). Historical A/B/C/F labels are not overwritten.
