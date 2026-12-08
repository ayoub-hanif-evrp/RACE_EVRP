"""Pivot diagnostics: DEC-Value affine send margin; ledger attribute; wait aggregation."""

from __future__ import annotations

from race_casablanca.policies.dec_value import DECValueConfig, DECValuePolicy
from race_casablanca.sim.policy_api import AssignWaitContext
from race_casablanca.policies.dec_rule_causal import DECRuleCausalPolicy


def test_dec_value_send_minus_commit_cancels_v_commit():
    """Reviewer finding CC-01: Q_SEND - Q_COMMIT is affine and independent of v_commit."""

    cfg = DECValueConfig(
        p_useful_reply=0.45,
        reply_benefit=0.08,
        delay_harm=0.05,
        lambda_bytes=0.02,
        typical_bid_bytes=400.0,
        n_recipients=2,
        B_ref=1e5,
    )
    # Analytic margin from code structure:
    # SEND - COMMIT = (1-p)*(-delay_harm) + p*(reply_benefit) - byte_cost
    p, rb, dh = cfg.p_useful_reply, cfg.reply_benefit, cfg.delay_harm
    byte_cost = cfg.lambda_bytes * (cfg.typical_bid_bytes * cfg.n_recipients) / cfg.B_ref
    expected = (1.0 - p) * (-dh) + p * rb - byte_cost
    assert abs(expected - 0.00834) < 1e-4

    class _Chk:
        feasible = True
        min_deadline_slack_s = 500.0
        energy_flex_kwh = 15.0

    class _Obs:
        announced = [None, None]
        peer_bids = {}
        battery_kwh_max = 40.0

        class self_state:
            battery_kwh = 20.0

        vehicle_id = "v0"
        now_s = 0.0

    class _Actions:
        def check_insertion(self, vid, rid):
            return _Chk()

    class _Task:
        request_id = "r0"
        tw_end_s = 1000.0

    pol = DECValuePolicy(config=cfg, rng_seed=0)
    q = pol._q_values(_Obs(), _Actions(), _Task())
    assert abs((q["SEND"] - q["COMMIT"]) - expected) < 1e-9

    # Change slack/energy → v_commit changes but margin unchanged
    class _Chk2:
        feasible = True
        min_deadline_slack_s = 50.0
        energy_flex_kwh = 1.0

    class _Actions2:
        def check_insertion(self, vid, rid):
            return _Chk2()

    q2 = pol._q_values(_Obs(), _Actions2(), _Task())
    assert abs((q2["SEND"] - q2["COMMIT"]) - expected) < 1e-9
    assert abs(q2["COMMIT"] - q["COMMIT"]) > 1e-6


def test_causal_wait_zero_when_no_delay_or_no_peers():
    pol = DECRuleCausalPolicy(rng_seed=0)
    ctx = AssignWaitContext(
        request_id="r",
        now_s=0.0,
        message_delay_s=0.0,
        tw_start_s=0.0,
        tw_end_s=1000.0,
        service_s=30.0,
        n_roster_competitors=1,
        n_fresh_peer_bids=0,
        expects_delayed_peers=False,
        local_feasible=True,
        local_deadline_slack_s=500.0,
        local_energy_flex_kwh=10.0,
        battery_kwh_max=40.0,
    )
    assert pol.assignment_wait_for_request(ctx) == 0.0


def test_simulator_exposes_ledger_not_message_ledger():
    import copy

    from race_casablanca.policies import RaceCooperativePolicy
    from race_casablanca.sim.environment import OnlineSimulator, SimConfig
    from race_casablanca.sim.synthetic import make_two_request_scenario

    sc = make_two_request_scenario()
    sim = OnlineSimulator(
        scenario_id="ledger_attr",
        graph=sc["graph"],
        model=sc["model"],
        requests=copy.deepcopy(sc["requests"]),
        fleet=sc["fleet"],
        depot_node=0,
        shift_start_s=0.0,
        shift_end_s=28800.0,
        config=SimConfig(
            info_mode="restricted",
            seed=1,
            packet_loss_seed=1,
            n_vehicles=1,
            message_delay_s=0.0,
            decision_on_release=True,
            day="Monday",
        ),
        policy=RaceCooperativePolicy(comm_mode="full", enable_readiness_charge=False, rng_seed=0),
    )
    assert hasattr(sim, "ledger")
    assert not hasattr(sim, "message_ledger") or getattr(sim, "message_ledger", None) is None
    sim.run()
    assert hasattr(sim.ledger, "peer_bid_attempted_bytes")
    _ = float(sim.ledger.peer_bid_attempted_bytes())
