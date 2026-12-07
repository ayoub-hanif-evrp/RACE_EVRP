"""research_v2 C3/C4 (live): ledger wiring, replay export, and fork isolation on real simulator episodes.

These tests run short multi-vehicle OnlineSimulator episodes on the tiny synthetic
network. They check that the canonical MessageLedger reproduces the legacy bid counters
exactly, that the independent trace validator accepts the exported live trace, that a
corrupted live trace is rejected, and that lookahead forks never write into the real log.
"""

from __future__ import annotations

import copy

import pytest

from race_casablanca.marl.staging import stage_vehicles_causal, stable_u32
from race_casablanca.policies import DECRulePolicy, RaceCooperativePolicy
from race_casablanca.sim.environment import OnlineSimulator, SimConfig
from race_casablanca.sim.lookahead import clone_sim_state
from race_casablanca.sim.synthetic import make_two_request_scenario
from race_casablanca.sim.trace_replay import validate_trace
from race_casablanca.sim.types import Request, RequestStatus


def _scenario(n_requests: int = 6, n_vehicles: int = 3) -> dict:
    base = make_two_request_scenario()
    snaps = [3, 2, 1, 3, 2, 1, 3, 2]
    reqs = []
    for i in range(n_requests):
        reqs.append(
            Request(
                request_id=f"R{i + 1}",
                snap_node=snaps[i % len(snaps)],
                release_s=float(i * 40),
                tw_start_s=float(i * 40),
                tw_end_s=4 * 3600.0,
                service_s=60.0,
                weight_kg=10.0,
                status=RequestStatus.UNRELEASED,
            )
        )
    fleet = dict(base["fleet"])
    fleet["n_vehicles"] = n_vehicles
    return {**base, "requests": reqs, "fleet": fleet, "scenario_id": "test/live_ledger"}


def _run(policy_kind: str, delay_s: float, loss_p: float, seed: int = 3, soc: float | None = None) -> OnlineSimulator:
    ep = _scenario()
    fleet = dict(ep["fleet"])
    if policy_kind == "dec":
        policy = DECRulePolicy(rng_seed=7)
    elif policy_kind == "full_comm":
        policy = RaceCooperativePolicy(comm_mode="full", enable_readiness_charge=True, rng_seed=7)
    else:
        raise ValueError(policy_kind)
    sim = OnlineSimulator(
        scenario_id=f"{ep['scenario_id']}/{policy_kind}/d{delay_s}/l{loss_p}",
        graph=ep["graph"],
        model=ep["model"],
        requests=copy.deepcopy(ep["requests"]),
        fleet=fleet,
        depot_node=ep["depot_node"],
        shift_start_s=ep["shift_start_s"],
        shift_end_s=ep["shift_end_s"],
        config=SimConfig(
            info_mode="restricted",
            seed=seed,
            initial_soc=float(fleet.get("initial_soc", 1.0)) if soc is None else float(soc),
            n_vehicles=int(fleet["n_vehicles"]),
            message_delay_s=float(delay_s),
            packet_loss_p=float(loss_p),
            periodic_state_broadcast=False,
            decision_on_release=True,
            day=str(ep.get("day", "Monday")),
        ),
        policy=policy,
    )
    stage_vehicles_causal(sim, staging_seed=stable_u32("staging", "test", seed), mode="depot_neighbors")
    sim.run()
    return sim


def _bid_tally(sim: OnlineSimulator) -> dict[str, int]:
    bids = [e for e in sim.ledger.entries if e.msg_type == "task_bid"]
    return {
        "attempted": sum(e.encoded_bytes for e in bids),
        "dropped": sum(e.encoded_bytes for e in bids if e.dropped),
        "delivered": sum(e.encoded_bytes for e in bids if e.delivered),
        "n_attempted": len(bids),
    }


CASES = [
    ("dec", 0.0, 0.0),
    ("dec", 30.0, 0.0),
    ("dec", 30.0, 0.3),
    ("full_comm", 0.0, 0.0),
    ("full_comm", 30.0, 0.3),
]


@pytest.mark.parametrize("policy_kind,delay_s,loss_p", CASES)
def test_ledger_bid_totals_match_legacy_counters(policy_kind, delay_s, loss_p):
    sim = _run(policy_kind, delay_s, loss_p)
    tally = _bid_tally(sim)
    assert tally["n_attempted"] == sim.n_bid_attempted_messages
    assert tally["attempted"] == sim.n_bid_attempted_bytes
    assert tally["dropped"] == sim.n_bid_dropped_bytes
    assert tally["delivered"] == sim.n_bid_delivered_bytes
    assert sim.ledger.conservation_ok()


@pytest.mark.parametrize("policy_kind,delay_s,loss_p", CASES)
def test_live_trace_passes_independent_validator(policy_kind, delay_s, loss_p):
    sim = _run(policy_kind, delay_s, loss_p)
    export = sim.replay_export()
    rep = validate_trace(
        requests=export["requests"],
        events=export["events"],
        fleet_init=export["fleet_init"],
        usable_battery_kwh=float(sim.energy.battery_kwh_max),
    )
    assert rep.ok, [v.code + ": " + v.detail for v in rep.violations][:5]
    n_completed = sum(1 for r in sim.requests.values() if r.status == RequestStatus.COMPLETED)
    assert rep.n_served == n_completed


@pytest.mark.parametrize("policy_kind", ["dec", "full_comm"])
def test_live_low_soc_trace_includes_charging_and_validates(policy_kind):
    sim = _run(policy_kind, 0.0, 0.0, soc=0.3)
    export = sim.replay_export()
    kinds = [e["type"] for e in export["events"]]
    assert kinds.count("charge_start") >= 1
    assert kinds.count("charge_start") == kinds.count("charge_end")
    assert all(e["at_depot"] for e in export["events"] if e["type"] == "charge_start")
    rep = validate_trace(
        requests=export["requests"],
        events=export["events"],
        fleet_init=export["fleet_init"],
        usable_battery_kwh=float(sim.energy.battery_kwh_max),
    )
    assert rep.ok, [v.code + ": " + v.detail for v in rep.violations][:5]


def test_corrupted_live_trace_is_rejected():
    sim = _run("dec", 0.0, 0.0)
    export = sim.replay_export()
    claims = [i for i, e in enumerate(export["events"]) if e["type"] == "claim"]
    assert claims, "smoke episode must contain at least one claim"
    i = claims[0]
    first = export["events"][i]
    forged = {"type": "claim", "vehicle_id": "V_forged", "request_id": first["request_id"], "t": first["t"]}
    events = export["events"][: i + 1] + [forged] + export["events"][i + 1 :]
    rep = validate_trace(requests=export["requests"], events=events, fleet_init=export["fleet_init"])
    assert not rep.ok
    assert any(v.code == "duplicate_owner" for v in rep.violations)


def test_fork_does_not_write_into_real_ledger_or_replay_log():
    ep = _scenario()
    sim = OnlineSimulator(
        scenario_id="test/fork_isolation",
        graph=ep["graph"],
        model=ep["model"],
        requests=copy.deepcopy(ep["requests"]),
        fleet=dict(ep["fleet"]),
        depot_node=ep["depot_node"],
        shift_start_s=ep["shift_start_s"],
        shift_end_s=ep["shift_end_s"],
        config=SimConfig(
            info_mode="restricted",
            seed=1,
            initial_soc=1.0,
            n_vehicles=int(ep["fleet"]["n_vehicles"]),
            message_delay_s=0.0,
            packet_loss_p=0.0,
            periodic_state_broadcast=False,
            decision_on_release=True,
            day="Monday",
        ),
        policy=DECRulePolicy(rng_seed=7),
    )
    n_before = len(sim.ledger.entries)
    fork = clone_sim_state(sim)
    fork._registry_claim("R1", "V_fork", 0.0)
    assert fork.replay_events and fork.replay_events[-1]["type"] == "claim"
    assert sim.replay_events == []
    assert len(sim.ledger.entries) == n_before
    assert fork.ledger is not sim.ledger
    assert fork.replay_events is not sim.replay_events


def test_live_reassignment_logs_release_and_validates():
    """Direct live reassignment: claim v0 -> try_reassign to v1 must log release and pass the validator.

    (The reassignment policies that call try_reassign need full information, so this exercises
    the simulator path directly.)
    """
    ep = _scenario(n_requests=1, n_vehicles=2)
    sim = OnlineSimulator(
        scenario_id="test/live_reassign",
        graph=ep["graph"],
        model=ep["model"],
        requests=copy.deepcopy(ep["requests"]),
        fleet=dict(ep["fleet"]),
        depot_node=ep["depot_node"],
        shift_start_s=ep["shift_start_s"],
        shift_end_s=ep["shift_end_s"],
        config=SimConfig(
            info_mode="restricted",
            seed=1,
            initial_soc=1.0,
            n_vehicles=2,
            message_delay_s=0.0,
            packet_loss_p=0.0,
            periodic_state_broadcast=False,
            decision_on_release=False,
            day="Monday",
        ),
        policy=DECRulePolicy(rng_seed=7),
    )
    stage_vehicles_causal(sim, staging_seed=0, mode="all_depot")
    v0, v1 = list(sim.vehicles)[:2]
    sim.requests["R1"].status = RequestStatus.AVAILABLE
    assert sim.try_assign(v0, "R1", start_leg=False)
    # A second claim while owned must be rejected and must not change ownership.
    assert not sim.try_assign(v1, "R1", start_leg=False)
    assert sim.try_reassign(v0, v1, "R1")
    assert sim.requests["R1"].owner == v1

    types = [(e["type"], e["vehicle_id"]) for e in sim.replay_events]
    assert types == [("claim", v0), ("release", v0), ("claim", v1)]

    export = sim.replay_export()
    rep = validate_trace(requests=export["requests"], events=export["events"], fleet_init=export["fleet_init"])
    assert rep.ok, [v.code for v in rep.violations]

    claim_entries = [e for e in sim.ledger.entries if e.msg_type == "claim"]
    assert [e.sender for e in claim_entries if e.reason == "registry_claim_ok"] == [v0, v1]


def test_replay_export_has_no_policy_side_inputs():
    """The export is built only from simulator state and the event log (no policy objects)."""
    sim = _run("dec", 0.0, 0.0)
    export = sim.replay_export()
    assert set(export) == {"requests", "events", "fleet_init"}
    for ev in export["events"]:
        assert "policy" not in ev
    assert len(export["fleet_init"]) == int(sim.config.n_vehicles)
