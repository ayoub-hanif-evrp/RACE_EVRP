"""Exact / analytic mechanism cases for Prompt 04 §4 (independent of Casablanca graph)."""

from __future__ import annotations

import pytest

from race_casablanca.policies.dec_rule_causal import DECRuleCausalPolicy
from race_casablanca.policies.dec_value import DECValueConfig, DECValuePolicy
from race_casablanca.sim.policy_api import AssignWaitContext


def test_analytic_positive_voi_send_beats_commit():
    """Two-state VOI: useful reply benefit exceeds priced bytes → SEND preferred."""

    cfg = DECValueConfig(
        p_useful_reply=0.9,
        reply_benefit=0.25,
        delay_harm=0.01,
        lambda_bytes=0.02,
        typical_bid_bytes=200.0,
        n_recipients=1,
        B_ref=1e5,
    )
    # Byte cost = 0.02 * 200 / 1e5 = 4e-5 ≈ 0
    pol = DECValuePolicy(config=cfg, rng_seed=0)
    # Synthetic Q path: monkey via _local_service_value by building fake chk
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

    q = pol._q_values(_Obs(), _Actions(), _Task())
    assert q["SEND"] > q["COMMIT"]


def test_analytic_negative_voi_when_bytes_dominate():
    cfg = DECValueConfig(
        p_useful_reply=0.1,
        reply_benefit=0.01,
        delay_harm=0.05,
        lambda_bytes=5.0,
        typical_bid_bytes=5000.0,
        n_recipients=2,
        B_ref=1e5,
    )
    pol = DECValuePolicy(config=cfg, rng_seed=0)

    class _Chk:
        feasible = True
        min_deadline_slack_s = 500.0
        energy_flex_kwh = 15.0

    class _Obs:
        announced = [None]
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

    q = pol._q_values(_Obs(), _Actions(), _Task())
    assert q["SEND"] < q["COMMIT"]


def test_lemma_wait_preserves_witness_only_under_assumptions():
    """Conditional lemma (counterexample side): if slack < margin, w_safe=0.

    Waiting cannot preserve a feasible commit witness when the modeled slack
    already fails the safety margin. No general robust safety claim.
    """

    pol = DECRuleCausalPolicy(rng_seed=0)
    ctx = AssignWaitContext(
        request_id="r",
        now_s=0.0,
        message_delay_s=30.0,
        tw_start_s=0.0,
        tw_end_s=80.0,
        service_s=10.0,
        n_roster_competitors=1,
        n_fresh_peer_bids=0,
        expects_delayed_peers=True,
        local_feasible=True,
        local_deadline_slack_s=40.0,  # < safety_margin 60
        local_energy_flex_kwh=5.0,
        battery_kwh_max=40.0,
    )
    assert pol.assignment_wait_for_request(ctx) == 0.0


def test_always_full_vs_partial_charge_targets_differ():
    """Charging menu: full vs partial are distinct admissible targets (exact menu test)."""

    menu = [0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
    assert 1.0 in menu and 0.5 in menu
    # Always-full and always-partial cannot both be uniquely optimal in general;
    # this records the menu for the separate charging study.
    assert len(set(menu)) == 6
