# Formulation and information contract (research_v2)

## Problem scope

Online **electric parcel pickup** with time windows, irreversible accepted commitments, capacity, and **depot-only** nonlinear charging. **Not** a general multi-station EVRPTW.

## Symbols (units)

| Symbol | Meaning | Unit |
|---|---|---|
| `t` | time from shift start | s |
| distance | road path length | m |
| energy / battery | usable energy | kWh |
| SOC | state of charge | [0,1] |
| mass | payload / capacity | kg |

- Request `r`: release `t_rel`, window end `t_tw`, payload, snap node.
- On-time (primary): **service completion** `t_end(r) ≤ t_tw(r)`.
- `OT_all = N_on_time / N_released` (released within declared horizon). Rejected/expired remain in the denominator.

## Hard vs soft windows

Accepted commitments that miss the window are **accepted-missed** (tracked separately). Soft late service may still complete; unmet demand includes never-served releases.

## Information filtrations

- Local `I_i(t)`: own position/route/load/energy; public map/config; announcements and peer messages **delivered by t**; registry responses to own claims.
- Critic (CTDE train-only): concatenated observations.
- Registry: **atomic ownership infrastructure** (verify/reject duplicates), not a free fleet optimizer. Primary method = **registry-assisted decentralized vehicle decisions**.

## Information-access matrix

| Component | Private peer | Future requests | Global feas/travel | Delivered msgs | Registry |
|---|---|---|---|---|---|
| Actor / masks (primary) | NO | NO | NO | YES | own |
| Local cert filter | NO | NO | NO | YES | pending |
| Oracle cert filter | YES (diag) | NO | YES | YES | YES |
| Deploy teacher | NO | NO | NO | YES | YES |
| Critic | YES (train) | NO | via obs | YES | — |
| Simulator / evaluator | YES | YES | YES | — | — |

## Causality

- Zero-delay: deliver only after send; flush before claim resolution.
- Claims cannot use undelivered bids.
- Staging independent of unreleased request geometry (`depot_neighbors` / `all_depot`).

## Residual centralization (declared)

Central event queue + registry ownership table are infrastructure. `oracle_global` is diagnostic only.
