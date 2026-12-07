# Does Selective Bid Communication Help Online Electric Parcel Pickup? A Leakage-Corrected Synthetic Benchmark on the Casablanca Road Network and a Pre-Registered Negative Result

Authors: TBD. Affiliations: TBD. Funding: TBD. Conflicts of interest: TBD. Data/code availability: see Section 9 (no archive or DOI has been created). Status: **draft, SCOPE-DOWN route**, not submitted.

## Abstract

We study registry-assisted decentralized coordination for small online electric pickup fleets on a synthetic-demand benchmark built on the real Casablanca road network. After correcting an information leak in our earlier experiments (vehicles were initially placed on the nodes of future requests, and a certificate filter used cross-fleet global state), we pre-registered and froze a confirmatory comparison of five methods: no communication (A), full bid exchange (B), an urgency-gated exchange (D), an event-triggered exchange (E), and a local deadline/energy-aware communication rule (I). The frozen run comprised 800 jobs (4 demand regimes × 20 scenarios × 2 message delays × 5 methods; 0 failures; SHA-256 recorded). Rule I improved on-time service by +1.11 pp (95% CI +0.35 to +1.91) over B, +1.11 pp (+0.29 to +1.97) over D and +1.01 pp (+0.15 to +1.89) over E, and used 16% (mean per-cell ratio; 95% CI 14–19%) of B's peer-bid bytes. However, no communication was not worse than any communicating method: I − A = +0.51 pp (−0.05 to +1.08), and B − A = −0.60 pp (−1.35 to +0.11); these contrasts were not in the registered family. In exploratory development-bank diagnostics, disabling the rule's sending changed on-time service by +0.49 pp (CI −0.61 to +1.58), and the apparent +5.2 pp benefit of full communication under leaky staging fell to +0.5 pp under causal staging (8 episodes). We conclude that, in this regime (3 vehicles, ≈24 requests/episode, delays ≤ 30 s, non-binding energy), bid communication has no demonstrated service value, and that bytes saved by the rule come from sending less rather than sending better. Demand, energy and charging are synthetic; no learning, scaling, loss or external-city evidence is reported.

## 1 Introduction

Decentralized online pickup fleets can reduce conflicts by exchanging bids, at a communication cost and with the risk of acting on stale information when messages are delayed. Prior communication-learning work and decentralized task allocation (ETCNet, CBBA, AC-DMTA) motivate selective or event-triggered exchange; we do not claim selective communication is new. Contributions: (1) a leakage-corrected, test-covered benchmark protocol with causal vehicle staging, a metered peer-bid channel, disjoint hashed seed banks and an internal freeze procedure; (2) a pre-registered confirmatory comparison of five coordination policies; (3) an honest negative finding: communication shows no demonstrated service benefit in this regime, and an earlier reported benefit was produced by information leakage.

## 2 Related work (pointers; full texts not all accessed)

MAPPO and PPO (Yu et al.; Schulman et al.) are the learning baselines used in earlier exploratory phases, not in the confirmatory study. Nonlinear charging EVRP (Montoya et al.), EVRPTW (Schneider et al.), and Solomon instances are the static-benchmark context; our depot-only online adaptation is not comparable to their published optima. Consensus-based auctions (Choi et al.), event-triggered communication (ETCNet) and AC-DMTA are the closest communication/assignment work; AC-DMTA and the dynamic EVRP hybrid could not be read in this session (see `references.bib` TBD fields). Statistical practice follows Agarwal et al. in spirit; because the candidate is deterministic, no training-seed axis exists.

## 3 Problem formulation

A fleet of nv = 3 electric vehicles starts at a depot with initial SOC 0.35; pickup requests (≈ 24 per episode) arrive online with time windows and are served by a vehicle that claims them through a shared registry (ownership uniqueness). A request counts as on-time if service completes before its window end. The objective is the fraction of released requests served on time (OT_all). Vehicles see their own state, announced requests and peer bids delivered after a delay (0 or 30 s); they never see peer private state or future requests. Charging is at the depot with a nonlinear (CC–CV) profile; in the confirmatory regimes energy was configured as non-binding.

## 4 Methods

A: local readiness charging, no bids. B: bids to all peers. D: send bid when urgency exceeds a threshold. E: event-triggered send. I (DEC-rule): per-task send decision from local deadline slack (< 450 s) or energy flexibility (< 12 kWh), at most one send per task with 30 s cooldown, bounded wait ≤ 120 s, charge target 0.70 SOC. All are non-learning, certificate-based heuristics and are labeled as such. Baseline C (random matched-budget) failed calibration (0 bytes) and is excluded.

## 5 Experimental methodology

Splits are separated seed namespaces (dev 30–31M, confirmatory 32M); the confirmatory generator refuses to run without the freeze manifest. Seeds use SHA-256, never Python `hash`. The freeze (git head 16d6f13, manifest fcd5000) is internal. Hypotheses: H1 noninferiority of I to B with margin −2 pp; H2 byte ratio I/B upper CI < 0.75; H3 I superior to D and E. Paired bootstrap, 10,000 resamples over (scenario, delay) cells (n = 160); a scenario-cluster bootstrap (80 clusters) is a sensitivity analysis. Compute-limited n = 20 episodes/regime was fixed before freezing. Hardware: i7-13700, 15.7 GB, Windows.

## 6 Results

Confirmatory primary results are given in the abstract and Table 1 (`tables/contrasts.csv`, `by_method.csv`). All registered hypotheses met their criteria. Table 1 (OT; peer-bid bytes/episode): A 0.748; 0 | B 0.742; 338,941 | D 0.742; 125,504 | E 0.743; 66,788 | I 0.753; 26,234. The effect sizes over D/E (≈ +1 pp) are below the 2 pp practical threshold in our Stage-02 plan, and the strongest comparator (A) is not distinguishable from I. Per-stratum effects are exploratory (Fig. 4): I is significantly below A in baseline at 0 s delay (−1.7 pp) and above A in peak_stress at 0 s (+2.6 pp); B falls below A by 1.7–4.3 pp at 30 s delay in non-conflict regimes. A 72-job replay-lite sample was bit-identical to the frozen rows with no invariant violations. Exploratory development-bank diagnostics: sending-disabled placebo and the staging ablation (Section 1, abstract).

## 7 Discussion and limitations

The registered tests compared against communicating baselines that do no better than silence, so their passes are weak evidence for a communication method. Communication costs are peer-bid payload only: registry traffic and control messages are unmetered (ledger exists but is not wired into the simulator). Demand and energy are synthetic; energy was non-binding; one city; 3 vehicles; delays 0 and 30 s; no packet loss; no scaling, charging-sensitivity, learning or external-benchmark results; internal freeze without external custodian; I's constants have development history that D/E lack; no matched-budget Pareto sweep. Operational implications are therefore limited to: in small registry-assisted pickup fleets, do not assume bid exchange helps, and meter it.

## 8 Conclusion

A leakage-corrected benchmark and a pre-registered confirmatory study show that a rarely-sending local rule beats full, urgency-gated and event-triggered bid exchange by about 1 pp while sending a small fraction of the bytes, but is not distinguishable from sending nothing. We withdraw our earlier claim that communication improves service in conflict-dense regimes.

## 9 Data, code, licensing

Code declared Apache-2.0 (no LICENSE file yet; TBD). Road data © OpenStreetMap contributors (ODbL); congestion workbook DOI 10.17632/8hj76bpzpv.1 (license to be re-verified); HCP population covariates (terms to be verified). Demand and energy are synthetic. Artifacts: `data/casablanca/online_results/research_v2/`; reproduce via `REPRODUCE_FINAL.md`. No DOI or public archive exists.

## References

See `references.bib` (metadata partly TBD).
