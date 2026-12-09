"""Mechanism tests for RACE-EO demand-aware serviceability."""

from __future__ import annotations

from dataclasses import replace

from race_casablanca.policies.race_eo import (
    EOAction,
    RaceEOConfig,
    VehicleReadiness,
    apply_action_readiness,
    charge_candidates_for_vehicle,
    max_weight_sequence_matching,
)
from race_casablanca.sim.types import Request, RequestStatus


class _FakeEnergy:
    reserve_kwh = 2.0
    battery_kwh_max = 40.0
    charge_soc_breakpoints = (0.0, 0.5, 0.8, 1.0)

    def charge_duration_s(self, *, soc_from: float, soc_to: float) -> float:
        return max(0.0, (soc_to - soc_from) * 3600.0)

    def conservative_kwh(self, length_m: float) -> float:
        return length_m / 1000.0 * 0.2


class _FakeRoute:
    def __init__(self, duration_s: float, length_m: float):
        self.duration_s = duration_s
        self.length_m = length_m


class _FakeRouter:
    def route(self, a, b, ready_s: float):
        if a == b:
            return _FakeRoute(0.0, 0.0)
        return _FakeRoute(600.0, 3000.0)


class _FakeSim:
    def __init__(self):
        self.now_s = 0.0
        self.shift_end_s = 100000.0
        self.depot_node = 0
        self.energy = _FakeEnergy()
        self.router = _FakeRouter()
        self.requests = {}


def test_charge_menu_depends_on_soc():
    sim = _FakeSim()
    low = VehicleReadiness("v1", node=0, ready_s=0.0, battery_kwh=8.0, load_kg=0.0)
    high = VehicleReadiness("v1", node=0, ready_s=0.0, battery_kwh=36.0, load_kg=0.0)
    cfg = RaceEOConfig()
    low_tgts = charge_candidates_for_vehicle(sim, low, cfg)
    high_tgts = charge_candidates_for_vehicle(sim, high, cfg)
    assert low_tgts and min(low_tgts) > 8.0 / 40.0
    assert all(t > 36.0 / 40.0 for t in high_tgts) or high_tgts == []


def test_matching_counts_each_request_once():
    sim = _FakeSim()
    reqs = [
        Request(request_id="r1", snap_node=1, release_s=0.0, tw_start_s=0.0, tw_end_s=5000.0, service_s=60.0, weight_kg=1.0, status=RequestStatus.AVAILABLE),
        Request(request_id="r2", snap_node=2, release_s=0.0, tw_start_s=0.0, tw_end_s=5000.0, service_s=60.0, weight_kg=1.0, status=RequestStatus.AVAILABLE),
    ]
    readiness = {
        "v1": VehicleReadiness("v1", node=0, ready_s=0.0, battery_kwh=30.0, load_kg=0.0),
        "v2": VehicleReadiness("v2", node=0, ready_s=0.0, battery_kwh=30.0, load_kg=0.0),
    }
    score = max_weight_sequence_matching(sim, readiness, reqs, depth=1)
    # two vehicles / two requests => at most ~2.x
    assert 1.5 <= score <= 3.0


def test_charge_action_changes_readiness_battery_and_time():
    sim = _FakeSim()
    readiness = {
        "v1": VehicleReadiness("v1", node=0, ready_s=100.0, battery_kwh=10.0, load_kg=0.0),
    }
    post = apply_action_readiness(
        sim,
        readiness,
        EOAction(kind="charge", vehicle_id="v1", target_soc=0.7, label="c"),
    )
    assert post["v1"].battery_kwh == 0.7 * 40.0
    assert post["v1"].ready_s > 100.0


def test_fixed_target_ablation_emits_single_target():
    sim = _FakeSim()
    ready = VehicleReadiness("v1", node=0, ready_s=0.0, battery_kwh=10.0, load_kg=0.0)
    cfg = RaceEOConfig(adaptive_charge_targets=False, fixed_charge_soc=0.5)
    tgts = charge_candidates_for_vehicle(sim, ready, cfg)
    assert tgts == [0.5]
