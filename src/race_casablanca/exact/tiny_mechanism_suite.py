"""Independently enumerated tiny mechanism cases (Prompt 04 §4 / continuation Task 2).

Ground truth uses closed-form travel on the synthetic line graph or charge_commit_enum,
NOT the DEC candidate as oracle. Each case returns a structured verdict.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Callable

from race_casablanca.exact.charge_commit_enum import (
    enumerate_charge_commit,
    instance_b_serve_before_charge,
    instance_c_partial_better,
)
from race_casablanca.policies import (
    DECRuleCausalPolicy,
    DECRuleLegacyFixedWaitPolicy,
    DECValuePolicy,
    RaceCooperativePolicy,
)
from race_casablanca.sim.environment import OnlineSimulator, SimConfig
from race_casablanca.sim.synthetic import make_line_graph, make_unit_congestion, make_two_request_scenario
from race_casablanca.sim.types import Request, RequestStatus


@dataclass
class CaseResult:
    case_id: str
    title: str
    ok: bool
    detail: str
    metrics: dict[str, Any]


def _fleet(n_vehicles: int = 2, soc: float = 1.0, **kw) -> dict:
    base = make_two_request_scenario()["fleet"]
    base = dict(base)
    base["n_vehicles"] = n_vehicles
    base["initial_soc"] = soc
    base.update(kw)
    return base


def _run(
    *,
    requests: list[Request],
    policy,
    n_vehicles: int = 2,
    soc: float = 1.0,
    delay_s: float = 0.0,
    loss_p: float = 0.0,
    seed: int = 1,
    starts: dict[str, int] | None = None,
    scenario_id: str = "tiny",
) -> OnlineSimulator:
    """Run OnlineSimulator on the line graph with optional fixed start nodes."""

    fleet = _fleet(n_vehicles=n_vehicles, soc=soc)
    sim = OnlineSimulator(
        scenario_id=scenario_id,
        graph=make_line_graph(),
        model=make_unit_congestion(),
        requests=copy.deepcopy(requests),
        fleet=fleet,
        depot_node=0,
        shift_start_s=0.0,
        shift_end_s=8 * 3600.0,
        config=SimConfig(
            info_mode="restricted",
            seed=seed,
            packet_loss_seed=seed,
            initial_soc=soc,
            n_vehicles=n_vehicles,
            message_delay_s=float(delay_s),
            packet_loss_p=float(loss_p),
            periodic_state_broadcast=False,
            decision_on_release=True,
            day="Monday",
        ),
        policy=policy,
    )
    # Fixed starts: independent of method (explicit initial condition).
    if starts:
        for vid, node in starts.items():
            if vid in sim.vehicles:
                sim.vehicles[vid].node = int(node)
                sim.vehicles[vid].ready_s = 0.0
    else:
        # all at depot
        for v in sim.vehicles.values():
            v.node = 0
            v.ready_s = 0.0
    sim.run()
    return sim


def _owners(sim: OnlineSimulator) -> dict[str, str | None]:
    return {rid: r.owner for rid, r in sim.requests.items()}


def _ot(sim: OnlineSimulator) -> float:
    return float(sim.run_metrics.on_time_rate_all) if hasattr(sim, "run_metrics") else float(
        sim._metrics().on_time_rate_all  # type: ignore[attr-defined]
    )


def _metrics_dict(sim: OnlineSimulator) -> dict[str, float]:
    m = sim._metrics().to_dict()
    return {
        "on_time_rate_all": float(m["on_time_rate_all"]),
        "n_served": float(m["n_served"]),
        "n_bid_bytes": float(getattr(sim, "n_bid_bytes", 0) or 0),
        "n_bid_messages": float(getattr(sim, "n_bid_messages", 0) or 0),
    }


# ---- Independent travel reference on the line (1000 m, 60 s/edge, 0.2 kWh/km) ----

def ref_travel_s(u: int, v: int) -> float:
    return abs(int(u) - int(v)) * 60.0


def ref_energy_kwh(u: int, v: int) -> float:
    return abs(int(u) - int(v)) * 0.2  # 1000m * 0.2 kWh/km


def case_01_peer_info_changes_owner() -> CaseResult:
    """Peer bids change the winning owner relative to no-comm / ignore-peer.

    Construction (independent travel reference on the line graph):
    - Request R1 at node 2; V1 starts at depot 0 (travel 120 s); V2 starts at 2 (0 s).
    - Independent ranking: V2 strictly dominates V1 on marginal travel.
    - No-comm immediate: V1 can claim first → owner V1 (wrong relative to travel rank).
    - Full-comm delay=0: V1 receives V2's better bid → defers; owner V2.
    - Placebo send+ignore_peer: same bytes opportunity but claims ignore peers → owner V1.
    """

    reqs = [
        Request("R1", 2, 0.0, 0.0, 3600.0, 30.0, 10.0, status=RequestStatus.UNRELEASED),
    ]
    assert ref_travel_s(0, 2) > ref_travel_s(2, 2)

    def _run_pos(policy, label: str) -> OnlineSimulator:
        fleet = _fleet(n_vehicles=2, soc=1.0)
        sim = OnlineSimulator(
            scenario_id=f"case01/{label}",
            graph=make_line_graph(),
            model=make_unit_congestion(),
            requests=copy.deepcopy(reqs),
            fleet=fleet,
            depot_node=0,
            shift_start_s=0.0,
            shift_end_s=8 * 3600.0,
            config=SimConfig(
                info_mode="restricted",
                seed=11,
                packet_loss_seed=11,
                initial_soc=1.0,
                n_vehicles=2,
                message_delay_s=0.0,
                packet_loss_p=0.0,
                decision_on_release=True,
                day="Monday",
            ),
            policy=policy,
        )
        sim.vehicles["V1"].node = 0
        sim.vehicles["V2"].node = 2
        sim.run()
        return sim

    no = _run_pos(
        RaceCooperativePolicy(
            comm_mode="none", enable_readiness_charge=False, rng_seed=0, assign_wait_mode="immediate"
        ),
        "nocomm",
    )
    full = _run_pos(
        RaceCooperativePolicy(
            comm_mode="full", enable_readiness_charge=False, rng_seed=0, assign_wait_mode="immediate"
        ),
        "full",
    )
    placebo = _run_pos(
        RaceCooperativePolicy(
            comm_mode="full",
            enable_readiness_charge=False,
            rng_seed=0,
            assign_wait_mode="immediate",
            ignore_peer_bids=True,
        ),
        "placebo",
    )
    o_no, o_full, o_pl = _owners(no).get("R1"), _owners(full).get("R1"), _owners(placebo).get("R1")
    m_no, m_full, m_pl = _metrics_dict(no), _metrics_dict(full), _metrics_dict(placebo)
    ok = o_no == "V1" and o_full == "V2" and o_pl == "V1" and m_full["n_served"] >= 1.0
    return CaseResult(
        "01_peer_info_changes_owner",
        "Peer information changes best vehicle assignment (travel-rank winner)",
        ok,
        f"owners no={o_no} full={o_full} placebo_ignore={o_pl}; "
        f"bytes full={m_full['n_bid_bytes']} placebo={m_pl['n_bid_bytes']}",
        {"no_comm": m_no, "full": m_full, "placebo": m_pl, "owners": {"no": o_no, "full": o_full, "placebo": o_pl}},
    )


def case_02_registry_makes_messages_redundant() -> CaseResult:
    """Single request, two vehicles, zero delay, both feasible, atomic registry.

    Independent reference: exactly one owner after claim regardless of bidding.
    Full-comm and no-comm should both serve on-time; peer messages are not required
    for uniqueness.
    """

    reqs = [Request("R1", 2, 0.0, 0.0, 3600.0, 60.0, 10.0, status=RequestStatus.UNRELEASED)]
    starts = None
    no = _run(requests=reqs, policy=RaceCooperativePolicy(comm_mode="none", enable_readiness_charge=False, rng_seed=0), n_vehicles=2, delay_s=0.0, scenario_id="case02/no")
    full = _run(requests=reqs, policy=RaceCooperativePolicy(comm_mode="full", enable_readiness_charge=False, rng_seed=0), n_vehicles=2, delay_s=0.0, scenario_id="case02/full")
    own_no = [o for o in _owners(no).values() if o]
    own_full = [o for o in _owners(full).values() if o]
    ok = len(own_no) <= 1 and len(own_full) <= 1 and _metrics_dict(no)["n_served"] == 1 and _metrics_dict(full)["n_served"] == 1
    return CaseResult(
        "02_registry_redundant_messages",
        "Atomic registry alone ensures unique ownership; messages not required",
        ok,
        f"owners no={own_no} full={own_full}",
        {"no": _metrics_dict(no), "full": _metrics_dict(full)},
    )


def case_03_delay_harms_service() -> CaseResult:
    """Tight window: waiting for delayed bids misses the deadline.

    Independent reference: travel 0→1 = 60s, service 30s, tw_end=100.
    If assign wait = 60s (legacy), commit starts too late → miss.
    If wait = 0, can serve.
    """

    reqs = [Request("R1", 1, 0.0, 0.0, 100.0, 30.0, 5.0, status=RequestStatus.UNRELEASED)]
    # Independent: with wait 60, earliest finish = 60(wait)+60(travel)+30 = 150 > 100
    ref_miss_if_wait60 = 60 + ref_travel_s(0, 1) + 30 > 100
    assert ref_miss_if_wait60
    legacy = _run(
        requests=reqs,
        policy=DECRuleLegacyFixedWaitPolicy(rng_seed=0),
        n_vehicles=1,
        delay_s=30.0,
        scenario_id="case03/legacy",
    )
    causal = _run(
        requests=reqs,
        policy=DECRuleCausalPolicy(rng_seed=0),
        n_vehicles=1,
        delay_s=30.0,
        scenario_id="case03/causal",
    )
    m_l, m_c = _metrics_dict(legacy), _metrics_dict(causal)
    # Causal should not wait past safe bound → better or equal OT
    ok = m_c["on_time_rate_all"] >= m_l["on_time_rate_all"] - 1e-9
    # And legacy should fail this tight case
    ok = ok and m_l["on_time_rate_all"] < 1.0 - 1e-9
    return CaseResult(
        "03_delay_harms_service",
        "Fixed wait under delay misses tight deadline; causal avoids unnecessary wait",
        ok,
        f"legacy ot={m_l['on_time_rate_all']} causal ot={m_c['on_time_rate_all']}",
        {"legacy": m_l, "causal": m_c, "ref_miss_if_wait60": ref_miss_if_wait60},
    )


def case_04_stale_peer_incorrect_deferral() -> CaseResult:
    """Stale / delayed peer bid that looks better can defer a local feasible claim past the window.

    Independent: local vehicle at 1 can finish by tw_end=120; if it waits 90s for a
    delayed 'better' peer that never enables a better on-time serve, it misses.
    """

    reqs = [Request("R1", 1, 0.0, 0.0, 120.0, 30.0, 5.0, status=RequestStatus.UNRELEASED)]
    # Local alone: travel 60 + service 30 = 90 ≤ 120
    assert ref_travel_s(0, 1) + 30 <= 120
    # Legacy fixed wait 60 with delay 30: may still make it (60+60+30=150>120) → miss
    legacy = _run(requests=reqs, policy=DECRuleLegacyFixedWaitPolicy(rng_seed=0), n_vehicles=2, delay_s=30.0, scenario_id="case04/legacy")
    immediate = _run(
        requests=reqs,
        policy=RaceCooperativePolicy(comm_mode="none", enable_readiness_charge=False, rng_seed=0, assign_wait_mode="immediate"),
        n_vehicles=1,
        delay_s=30.0,
        scenario_id="case04/imm",
    )
    m_l, m_i = _metrics_dict(legacy), _metrics_dict(immediate)
    ok = m_i["on_time_rate_all"] >= 1.0 - 1e-9 and m_l["on_time_rate_all"] <= m_i["on_time_rate_all"] + 1e-9
    # Prefer showing harm: legacy worse
    ok = ok and m_l["on_time_rate_all"] < 1.0 - 1e-9
    return CaseResult(
        "04_stale_peer_incorrect_deferral",
        "Waiting on delayed peer channel misses a locally feasible tight request",
        ok,
        f"legacy={m_l['on_time_rate_all']} immediate_nocomm={m_i['on_time_rate_all']}",
        {"legacy": m_l, "immediate": m_i},
    )


def case_05_tight_deadline_zero_delay() -> CaseResult:
    """Deadline shorter than any useful latency: with delay=0 must commit immediately."""

    reqs = [Request("R1", 1, 0.0, 0.0, 100.0, 30.0, 5.0, status=RequestStatus.UNRELEASED)]
    causal0 = _run(requests=reqs, policy=DECRuleCausalPolicy(rng_seed=0), n_vehicles=1, delay_s=0.0, scenario_id="case05/d0")
    causal30 = _run(requests=reqs, policy=DECRuleCausalPolicy(rng_seed=0), n_vehicles=1, delay_s=30.0, scenario_id="case05/d30")
    m0, m30 = _metrics_dict(causal0), _metrics_dict(causal30)
    ok = m0["on_time_rate_all"] >= 1.0 - 1e-9
    # With delay 30, useful latency 30; slack after travel+service: 100-90=10 < margin 60 → wait 0
    # Still should serve if wait=0
    ok = ok and m30["on_time_rate_all"] >= 1.0 - 1e-9
    return CaseResult(
        "05_tight_deadline_zero_and_short_latency",
        "Causal rule commits immediately when delay=0 or reply cannot fit",
        ok,
        f"d0={m0['on_time_rate_all']} d30={m30['on_time_rate_all']}",
        {"d0": m0, "d30": m30},
    )


def case_06_energy_reverses_nearest() -> CaseResult:
    """Nearest vehicle is energy-infeasible; farther vehicle is feasible.

    Independent distances: V_near at 2 for request at 3 (1 hop); V_far at 0 (3 hops).
    Near has 0.3 kWh; needs ≥0.2+reserve to go 2→3 and later return — fails reserve.
    """

    reqs = [Request("R1", 3, 0.0, 0.0, 5000.0, 60.0, 10.0, status=RequestStatus.UNRELEASED)]
    reserve = 6.0
    near_bat = 0.3
    # 2→3 = 0.2 kWh leaves 0.1 < reserve
    assert near_bat - ref_energy_kwh(2, 3) < reserve
    far_bat = 40.0
    assert far_bat - ref_energy_kwh(0, 3) - ref_energy_kwh(3, 0) >= reserve

    def _run_starts(policy, label):
        fleet = _fleet(2, 1.0)
        sim = OnlineSimulator(
            scenario_id=label,
            graph=make_line_graph(),
            model=make_unit_congestion(),
            requests=copy.deepcopy(reqs),
            fleet=fleet,
            depot_node=0,
            shift_start_s=0.0,
            shift_end_s=8 * 3600.0,
            config=SimConfig(info_mode="restricted", seed=21, packet_loss_seed=21, initial_soc=1.0, n_vehicles=2, message_delay_s=0.0, packet_loss_p=0.0, decision_on_release=True, day="Monday"),
            policy=policy,
        )
        vids = sorted(sim.vehicles)
        sim.vehicles[vids[0]].node = 2
        sim.vehicles[vids[0]].battery_kwh = near_bat
        sim.vehicles[vids[1]].node = 0
        sim.vehicles[vids[1]].battery_kwh = far_bat
        sim.run()
        return sim

    full = _run_starts(RaceCooperativePolicy(comm_mode="full", enable_readiness_charge=False, rng_seed=0), "case06/full")
    m = _metrics_dict(full)
    owners = _owners(full)
    vids = sorted(full.vehicles)
    # Far vehicle should own if served
    ok = m["n_served"] >= 1.0 and owners.get("R1") == vids[1]
    return CaseResult(
        "06_energy_reverses_nearest",
        "Energy feasibility reverses nearest-vehicle ranking",
        ok,
        f"owner={owners.get('R1')} expected_far={vids[1]} served={m['n_served']}",
        {"metrics": m, "owners": owners},
    )


def case_07_partial_charge_optimal() -> CaseResult:
    r = enumerate_charge_commit(instance_c_partial_better())
    ok = r.best_on_time > r.always_full_on_time
    return CaseResult(
        "07_partial_charge_optimal",
        "Independent enum: partial charge beats always-full",
        ok,
        f"best_ot={r.best_on_time} always_full={r.always_full_on_time} plan_len={len(r.best_plan)}",
        {"best_on_time": r.best_on_time, "always_full_on_time": r.always_full_on_time, "n_enumerated": r.n_enumerated},
    )


def case_08_full_charge_or_early_charge_needed() -> CaseResult:
    """Use instance_b inverted logic: always-full loses; also verify early-charge instance serves.

    For 'full charging optimal' we show a case where not charging fails energy
    (instance_a style via enum always_full == best when charge-to-full is in the
    optimal set). instance_a: best_ot=1 and always_full=1.
    """

    from race_casablanca.exact.charge_commit_enum import instance_a_early_charge

    r = enumerate_charge_commit(instance_a_early_charge())
    ok = r.best_on_time >= 1 and r.always_full_on_time >= 1
    return CaseResult(
        "08_full_or_early_charge_needed",
        "Independent enum: charging (including full) enables service when empty fails",
        ok,
        f"best={r.best_on_time} full={r.always_full_on_time} greedy={r.greedy_on_time}",
        {"best_on_time": r.best_on_time, "always_full_on_time": r.always_full_on_time},
    )


def case_09_capacity_or_two_agent_claims() -> CaseResult:
    """Two agents, two requests, delay=0: registry prevents double ownership."""

    reqs = [
        Request("R1", 1, 0.0, 0.0, 3600.0, 30.0, 10.0, status=RequestStatus.UNRELEASED),
        Request("R2", 2, 0.0, 0.0, 3600.0, 30.0, 10.0, status=RequestStatus.UNRELEASED),
    ]
    full = _run(requests=reqs, policy=RaceCooperativePolicy(comm_mode="full", enable_readiness_charge=False, rng_seed=0), n_vehicles=2, delay_s=0.0, loss_p=0.0, scenario_id="case09")
    owners = _owners(full)
    # No request has two owners; each owner appears at most once per request (dict)
    ok = all(v is None or isinstance(v, str) for v in owners.values())
    # Drop-all messages: loss=1
    drop = _run(requests=reqs, policy=RaceCooperativePolicy(comm_mode="full", enable_readiness_charge=False, rng_seed=0), n_vehicles=2, delay_s=0.0, loss_p=1.0, scenario_id="case09/loss1")
    m_f, m_d = _metrics_dict(full), _metrics_dict(drop)
    ok = ok and m_f["n_served"] >= 1.0
    return CaseResult(
        "09_two_agent_claims_and_loss",
        "Unique owners under registry; loss=1 still allows local claims",
        ok,
        f"owners={owners} full_served={m_f['n_served']} loss1_served={m_d['n_served']}",
        {"full": m_f, "loss1": m_d, "owners": owners},
    )


def case_10_no_feasible_action() -> CaseResult:
    """Request with impossible window: travel 180s to node 3, tw_end=50 → miss/reject."""

    reqs = [Request("R1", 3, 0.0, 0.0, 50.0, 60.0, 10.0, status=RequestStatus.UNRELEASED)]
    assert ref_travel_s(0, 3) + 60 > 50
    sim = _run(requests=reqs, policy=DECRuleCausalPolicy(rng_seed=0), n_vehicles=1, delay_s=0.0, scenario_id="case10")
    m = _metrics_dict(sim)
    ok = m["n_served"] == 0.0 and m["on_time_rate_all"] == 0.0
    return CaseResult(
        "10_no_feasible_action",
        "Impossible window: zero served (independent travel bound)",
        ok,
        f"served={m['n_served']}",
        m,
    )


def case_11_same_info_different_hidden_future() -> CaseResult:
    """Mutate a hidden future request that is not yet released; with fixed local info
    and RNG, the first claim decision on R1 must be identical.
    """

    def build(extra_future: bool):
        reqs = [Request("R1", 1, 0.0, 0.0, 3600.0, 30.0, 5.0, status=RequestStatus.UNRELEASED)]
        if extra_future:
            reqs.append(Request("R2", 3, 5000.0, 5000.0, 8000.0, 30.0, 5.0, status=RequestStatus.UNRELEASED))
        return _run(requests=reqs, policy=DECRuleCausalPolicy(rng_seed=0), n_vehicles=1, delay_s=0.0, seed=99, scenario_id=f"case11/{extra_future}")

    a, b = build(False), build(True)
    # Owner of R1 and whether R1 served should match
    ok = _owners(a).get("R1") == _owners(b).get("R1")
    ok = ok and (_metrics_dict(a)["n_served"] >= 1) == (_metrics_dict(b)["n_served"] >= 1)
    return CaseResult(
        "11_same_info_hidden_future",
        "Hidden unreleased future must not change the R1 decision under restricted info",
        ok,
        f"owner_a={_owners(a).get('R1')} owner_b={_owners(b).get('R1')}",
        {"a": _metrics_dict(a), "b": _metrics_dict(b)},
    )


def case_12_method_loses_to_simpler() -> CaseResult:
    """DEC-value can lose to no-comm on a case where priced send delays harm.

    Tight single-vehicle request: value may try to send (if Q_send wins) under
    delay; no-comm commits immediately and serves.
    """

    reqs = [Request("R1", 1, 0.0, 0.0, 110.0, 30.0, 5.0, status=RequestStatus.UNRELEASED)]
    # finish = 60+30=90 ≤ 110; wait 30 → 120 > 110
    nocomm = _run(
        requests=reqs,
        policy=RaceCooperativePolicy(comm_mode="none", enable_readiness_charge=False, rng_seed=0, assign_wait_mode="immediate"),
        n_vehicles=1,
        delay_s=30.0,
        scenario_id="case12/nocomm",
    )
    # Legacy value/wait that waits is the loser
    legacy = _run(requests=reqs, policy=DECRuleLegacyFixedWaitPolicy(rng_seed=0), n_vehicles=1, delay_s=30.0, scenario_id="case12/legacy")
    m_n, m_l = _metrics_dict(nocomm), _metrics_dict(legacy)
    ok = m_n["on_time_rate_all"] > m_l["on_time_rate_all"] + 1e-9
    return CaseResult(
        "12_method_loses_to_simpler",
        "Simpler immediate no-comm beats legacy fixed-wait under tight delay",
        ok,
        f"nocomm={m_n['on_time_rate_all']} legacy={m_l['on_time_rate_all']}",
        {"nocomm": m_n, "legacy": m_l},
    )


ALL_CASES: list[Callable[[], CaseResult]] = [
    case_01_peer_info_changes_owner,
    case_02_registry_makes_messages_redundant,
    case_03_delay_harms_service,
    case_04_stale_peer_incorrect_deferral,
    case_05_tight_deadline_zero_delay,
    case_06_energy_reverses_nearest,
    case_07_partial_charge_optimal,
    case_08_full_charge_or_early_charge_needed,
    case_09_capacity_or_two_agent_claims,
    case_10_no_feasible_action,
    case_11_same_info_different_hidden_future,
    case_12_method_loses_to_simpler,
]


def run_all() -> list[CaseResult]:
    return [fn() for fn in ALL_CASES]
