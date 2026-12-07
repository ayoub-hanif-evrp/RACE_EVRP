# Formulation and information contract (research_v2, Stage 01)

## Problem scope

Online **electric parcel pickup** with time windows, irreversible accepted commitments, vehicle capacity, and
**depot-only** nonlinear charging. This is **not** a general multi-station EVRPTW.

## Symbols and units

| Symbol | Meaning | Unit |
|---|---|---|
| `t` | simulation time from shift start | s |
| `d` | road path length | m |
| `E`, `B` | energy consumed; battery capacity (usable) | kWh |
| `SOC` | state of charge | fraction in [0, 1] |
| `m` | payload mass | kg |
| `r` | request with release `t_rel(r)`, window end `t_tw(r)`, payload, pickup node | |
| `delay` | one-way message delay | s |

## Outcomes and windows

- Service completion `t_end(r)` is the deadline quantity: a request is on time if `t_end(r) <= t_tw(r)`.
  Service start is recorded but is not the deadline.
- Primary metric: `OT_all = N_on_time / N_released`, where `N_released` counts every request released within the
  declared horizon. Rejected, expired and unserved requests stay in the denominator. `OT_served` is secondary.
- Windows are **hard for acceptance**: an accepted commitment that finishes late is an *accepted-missed*
  commitment, counted separately. Lateness distributions are recorded.

## Information filtration

- Local `I_i(t)`: own position, route, load, energy; public static map and configuration; announcements and
  peer messages **delivered** by `t`; registry responses to own claims.
- Centralized critic (CTDE, training only): concatenation of observations.
- Registry: an **atomic ownership service** (verifies and rejects duplicate claims). It is not a fleet optimizer.
  The primary method is **registry-assisted decentralized vehicle decisions**.

## Information-access matrix

| Component | Reads private peer state | Reads future requests | Reads global feasibility or travel | Reads delivered messages | Uses registry |
|---|---|---|---|---|---|
| Actor and masks (primary) | no | no | no | yes | own claims only |
| Local certificate filter (primary) | no | no | no | yes | own claims only |
| `oracle_global` certificate filter | yes (diagnostic) | no | yes | yes | yes |
| Native teacher (labels) | no | no | no | yes | yes |
| Critic (training only) | yes | no | via observations | yes | n/a |
| Simulator and evaluator | yes | yes | yes | not applicable | not applicable |

Teacher labels that the learner cannot emit are projected onto legal actions (BC dataset only, counted).

## Event ordering (zero-delay case)

1. A request is released at `t_rel`. Decision reason `request_release` is raised.
2. Each vehicle runs its bid exchange: it sends bids for announced tasks. Bids are scheduled at `send + delay`.
3. At zero delay, bids are flushed after the send event and before claim resolution.
4. Claim resolution uses only delivered bids. A claim cannot use an undelivered bid.
5. The event queue (`heapq`) orders events by time, then by event priority, then by insertion sequence number. This is deterministic for a given seed and configuration.
6. Registry claims are atomic: the first valid claim owns the request; later claims are rejected and logged.

Code: `sim/environment.py` (`_deliver_msg`, `_registry_claim`, `_flush_zero_delay_task_bids`), `coordination/messaging.py`.

## Pseudocode (per decision)

```text
for each vehicle i at decision time t:
    obs_i  = restricted_observation(i, t)          # own state + delivered messages only
    mask_i = legal_mask(obs_i)                      # feasibility from own data (local filter)
    a_i    = policy_i(obs_i, mask_i)                # actor; no peer state
    if a_i.send:  schedule_bid(i, a_i.task, t + delay)
    if a_i.claim: registry.try_claim(a_i.task, i, t)
apply claims in arrival order; log ownership; advance time
```

Code: `marl/env.py` (`RaceMultiAgentEnv`), `sim/policy_api.py` (`build_restricted_observation`),
`sim/feasibility_check.py`, `marl/staging.py`.

## Assumptions and residual centralization (declared)

- Central event queue and registry ownership table are infrastructure, not policy inputs.
- Local send caps are per-request budgets and cooldowns. They are **not** a hard fleet-wide cap.
- Packet loss is keyed per logical attempt (SHA-256). No frozen experiment uses loss.
- Staging is causal (`depot_neighbors` or `all_depot`) and independent of unreleased request geometry.
  The legacy request-snap staging is kept only as a diagnostic (`legacy_request_snaps`).
- `oracle_global` is a costed centralized comparator, diagnostic only. It must not feed the primary method.

## Tests that enforce the contract

- `tests/research_v2/test_research_v2_information_contract.py`: twin-world peer battery does not leak into focal
  observation or masks; leaky legacy staging fails future invariance; oracle helper exposes cross-fleet maps
  (as a documented negative control).
- `tests/research_v2/test_research_v2_event_causality.py`: deterministic `stable_u32`; causal staging invariant to
  unreleased snaps.
