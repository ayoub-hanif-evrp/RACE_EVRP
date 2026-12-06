# Novelty matrix (Stage 02)

**Search date:** 2026-12-06. Landing-page / abstract level unless noted. Full-text not claimed unless stated.

## Primary scientific question

Under online electric parcel pickup with irreversible commitments, when should an agent communicate, wait, commit, or charge, given uncertain peer information, deadlines, energy feasibility, and a **priced** communication channel?

Primary architecture: **registry-assisted local decisions** (not “fully decentralized”).

## Closest prior art (verified landing claims)

| Work | Domain | Comm | Energy/charge | Overlap with RACE-DEC | Gap we can honestly claim |
|---|---|---|---|---|---|
| Choi et al. CBBA (2009) DOI 10.1109/TRO.2009.2022423 | Decentralized auctions | Consensus bids | No EV NL charge | Assignment consensus | Online EV pickup + depot NL charge + priced selective send |
| Bent & Van Hentenryck (2004) | Stochastic dynamic VRP | Central | No | Online scenarios | Multi-agent priced comm + energy |
| Schneider et al. EVRPTW (2014) | EVRPTW | Central | Linear-ish charge | Energy windows | Online multi-agent selective comm |
| Montoya et al. (2017) | EV routing | Central | **Nonlinear charge** | Charge physics | Multi-agent online selective VoI |
| Hu et al. ETCNet | Learned event-triggered comm | Budgeted learned gate | Not EV pickup | **Overlaps** constrained learned communication | Domain + irreversible registry + NL depot charge |
| Zhao et al. AC-DMTA (2026) Drones 10(7):523 | Multi-UAV allocation | Decision-triggered; interval bids; stability certificates | UAV, not depot EV | **Strong overlap** with selective/certificated messaging under stale info | EV pickup TW + NL charge + registry-assisted irreversible claims + OT service metric |
| Zhou et al. GMIX (2022) | Dynamic EV dispatch | MARL | Yes | Learned dispatch | Selective priced peer bids + local info contract |
| Yu et al. MAPPO (2022) | General MARL | CTDE | n/a | Trainer family | Not a novelty claim alone |
| COR 2025 hybrid MARL+VNS | Dynamic multi-depot EVRP | Hybrid | Yes | Learning+routing | Our focus is **when to communicate** under local info, not VNS hybrid |

## Honest novelty assessment

**Insufficient alone:** MAPPO + BC/DAgger + nonlinear charging + auctions.

**Main technical hypothesis (one):**  
A **local deadline–energy safe wait bound + priced send gate** (DEC-rule), optionally with a small learned incremental-value head (DEC-learned), improves the OT–bytes Pareto versus full-comm and matched-budget random/periodic/event-triggered gates under the Stage-01 information contract — without cross-fleet oracles.

**Supporting contribution:** Causal staging + proposal-likelihood PPO + ledgered bytes on a Casablanca-grounded online EV pickup simulator (engineering/scientific platform), not a claim of optimality.

**If development shows no distinct advantage:** route **N** (negative/benchmark) or **R** (rule-only) — do not invent certificates for novelty.
