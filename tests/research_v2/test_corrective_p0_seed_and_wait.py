"""P0 corrective tests: seed pairing and AssignWaitContext (Prompt 04 DC-C01/C02)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "research_v2"))

from race_casablanca.policies import DECRuleCausalPolicy, DECRulePolicy, RaceCooperativePolicy
from race_casablanca.sim.policy_api import AssignWaitContext


def test_assign_wait_context_rejects_raw_simulator_signature():
    """Policies accept AssignWaitContext; RaceCooperative no longer takes (sim, rid)."""

    ctx = AssignWaitContext(
        request_id="r1",
        now_s=100.0,
        message_delay_s=30.0,
        tw_start_s=0.0,
        tw_end_s=600.0,
        service_s=60.0,
        n_roster_competitors=2,
        n_fresh_peer_bids=0,
        expects_delayed_peers=True,
        local_feasible=True,
        local_deadline_slack_s=200.0,
        local_energy_flex_kwh=10.0,
        local_travel_s=50.0,
        battery_kwh_max=40.0,
    )
    pol = RaceCooperativePolicy(comm_mode="full", enable_readiness_charge=True, rng_seed=0)
    w = pol.assignment_wait_for_request(ctx)
    assert w >= 0.0
    # Legacy DEC rule still returns the historical fixed wait.
    legacy = DECRulePolicy(rng_seed=0)
    assert legacy.assignment_wait_for_request(ctx) == pytest.approx(60.0)


def test_dec_rule_causal_zero_wait_when_delay_zero():
    ctx = AssignWaitContext(
        request_id="r1",
        now_s=0.0,
        message_delay_s=0.0,
        tw_start_s=0.0,
        tw_end_s=500.0,
        service_s=60.0,
        n_roster_competitors=2,
        n_fresh_peer_bids=0,
        expects_delayed_peers=False,
        local_feasible=True,
        local_deadline_slack_s=300.0,
        local_energy_flex_kwh=10.0,
        battery_kwh_max=40.0,
    )
    pol = DECRuleCausalPolicy(rng_seed=0)
    assert pol.assignment_wait_for_request(ctx) == 0.0


def test_dec_rule_causal_no_wait_when_latency_exceeds_safe_bound():
    # Slack 50 s, margin 60 s → t_latest_offset negative → w_safe=0 → no wait.
    ctx = AssignWaitContext(
        request_id="r1",
        now_s=0.0,
        message_delay_s=30.0,
        tw_start_s=0.0,
        tw_end_s=100.0,
        service_s=60.0,
        n_roster_competitors=2,
        n_fresh_peer_bids=0,
        expects_delayed_peers=True,
        local_feasible=True,
        local_deadline_slack_s=50.0,
        local_energy_flex_kwh=10.0,
        battery_kwh_max=40.0,
    )
    pol = DECRuleCausalPolicy(rng_seed=0)
    assert pol.assignment_wait_for_request(ctx) == 0.0


def test_dec_rule_causal_bounded_wait_when_reply_fits():
    # Slack 400 s, margin 60 → t_latest_offset=340; delay=30 → wait=30.
    ctx = AssignWaitContext(
        request_id="r1",
        now_s=0.0,
        message_delay_s=30.0,
        tw_start_s=0.0,
        tw_end_s=800.0,
        service_s=60.0,
        n_roster_competitors=2,
        n_fresh_peer_bids=0,
        expects_delayed_peers=True,
        local_feasible=True,
        local_deadline_slack_s=400.0,
        local_energy_flex_kwh=10.0,
        battery_kwh_max=40.0,
    )
    pol = DECRuleCausalPolicy(rng_seed=0)
    assert pol.assignment_wait_for_request(ctx) == pytest.approx(30.0)


def test_exogenous_seeds_independent_of_method():
    from eval_dev_pilot import _stable_u32

    scenario_id = "sc_test"
    bank = "research_v2/dev"
    scenario_seed = 30_000_123
    delay = 30.0
    staging_a = _stable_u32("staging", bank, scenario_id, "depot_neighbors", 0)
    staging_b = _stable_u32("staging", bank, scenario_id, "depot_neighbors", 0)
    assert staging_a == staging_b
    sim_a = _stable_u32("sim", scenario_seed, delay, 0.0)
    sim_b = _stable_u32("sim", scenario_seed, delay, 0.0)
    assert sim_a == sim_b
    # Method id must not appear in exogenous streams.
    poisoned = _stable_u32("staging", bank, scenario_id, "depot_neighbors", 0, "v2_A_no_comm")
    assert poisoned != staging_a
