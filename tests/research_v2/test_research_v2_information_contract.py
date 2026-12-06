"""research_v2 C1: local information contract (twin-world + causal staging)."""

from __future__ import annotations

from copy import deepcopy

import numpy as np
import pytest

from race_casablanca.marl.env import (
    ABLATION_F,
    CERT_FILTER_LOCAL,
    CERT_FILTER_ORACLE,
    RaceMultiAgentEnv,
)
from race_casablanca.sim.policy_api import ActionInterface, build_restricted_observation
from race_casablanca.sim.synthetic import make_two_request_scenario
from race_casablanca.sim.types import RequestStatus


def _toy_factory(*, snap_a: int = 3, snap_b: int = 2, spread: bool = False):
    """Procedural line-graph factory (same pattern as tests/test_race_marl_smoke.py)."""

    def factory(seed: int = 0, n_vehicles: int = 2):
        sc = make_two_request_scenario()
        sc["fleet"] = {**sc["fleet"], "n_vehicles": n_vehicles}
        sc["scenario_id"] = "synthetic/research_v2_info"
        reqs = []
        for r, snap in zip(sc["requests"], (snap_a, snap_b)):
            rr = deepcopy(r)
            rr.snap_node = int(snap)
            rr.status = RequestStatus.UNRELEASED
            rr.owner = None
            reqs.append(rr)
        sc["requests"] = reqs
        if spread:
            sc["spread_vehicles"] = True
        return sc

    return factory


def _make_env(
    factory,
    *,
    cert_filter_mode: str = CERT_FILTER_LOCAL,
    staging_mode: str = "depot_neighbors",
    n_vehicles: int = 2,
) -> RaceMultiAgentEnv:
    return RaceMultiAgentEnv(
        scenario_factory=factory,
        n_vehicles=n_vehicles,
        initial_soc=1.0,
        ablation=ABLATION_F,
        seed=0,
        max_decisions=20,
        message_delay_s=0.0,
        cert_filter_mode=cert_filter_mode,
        staging_mode=staging_mode,
    )


def _focal_encode(env: RaceMultiAgentEnv, focal: str):
    assert env.sim is not None
    obs = build_restricted_observation(env.sim, focal)
    vec, op_m, comm_m, _ = env._encode(obs)
    return obs, vec, op_m, comm_m


def _oracle_cross_fleet_maps(env: RaceMultiAgentEnv) -> tuple[dict[str, int], dict[str, str]]:
    """Rebuild private feasibility / best-opener maps (oracle diagnostic only)."""
    feas: dict[str, int] = {}
    best: dict[str, str] = {}
    best_travel: dict[str, float] = {}
    for vid, obs0 in env._pending_obs.items():
        act0 = ActionInterface(env.sim, actor_vehicle_id=vid)
        for t0 in obs0.announced:
            chk0 = act0.check_insertion(vid, t0.request_id)
            if not chk0.feasible:
                continue
            rid0 = t0.request_id
            feas[rid0] = feas.get(rid0, 0) + 1
            tr0 = float(chk0.marginal_travel_s if chk0.marginal_travel_s is not None else 1e18)
            prev = best_travel.get(rid0)
            if prev is None or tr0 < prev or (tr0 == prev and vid < best.get(rid0, vid)):
                best_travel[rid0] = tr0
                best[rid0] = vid
    return feas, best


def test_twin_world_peer_battery_does_not_leak_into_focal_obs_masks():
    """Mutate peer private SOC; focal encoded obs + masks stay identical (local filter)."""
    env = _make_env(_toy_factory())
    steps = env.reset(seed=0)
    vids = sorted(steps.keys())
    assert len(vids) >= 2
    focal, peer = vids[0], vids[1]

    _, vec0, op0, cm0 = _focal_encode(env, focal)
    env.sim.vehicles[peer].battery_kwh = 1.23  # private peer mutation
    _, vec1, op1, cm1 = _focal_encode(env, focal)

    np.testing.assert_array_equal(vec0, vec1)
    np.testing.assert_array_equal(op0, op1)
    np.testing.assert_array_equal(cm0, cm1)
    assert env.cert_filter_mode == CERT_FILTER_LOCAL


def test_staging_depot_neighbors_invariant_to_unreleased_snaps():
    """Future request snap_nodes must not change causal depot_neighbors starts."""
    env_a = _make_env(_toy_factory(snap_a=3, snap_b=2, spread=True), staging_mode="depot_neighbors")
    env_b = _make_env(_toy_factory(snap_a=1, snap_b=1, spread=True), staging_mode="depot_neighbors")
    env_a.reset(seed=7)
    env_b.reset(seed=7)
    nodes_a = {vid: int(v.node) for vid, v in env_a.sim.vehicles.items()}
    nodes_b = {vid: int(v.node) for vid, v in env_b.sim.vehicles.items()}
    assert nodes_a == nodes_b


def leaky_fixture_legacy_staging_breaks_future_invariance() -> dict:
    """Sensitivity helper: legacy_request_snaps *does* read future snaps.

    Documents that the future-staging assertion fails under the intentionally
    leaky staging mode (not used for primary claims).
    """
    env_a = _make_env(
        _toy_factory(snap_a=3, snap_b=2, spread=True),
        staging_mode="legacy_request_snaps",
    )
    env_b = _make_env(
        _toy_factory(snap_a=1, snap_b=1, spread=True),
        staging_mode="legacy_request_snaps",
    )
    env_a.reset(seed=7)
    env_b.reset(seed=7)
    nodes_a = {vid: int(v.node) for vid, v in env_a.sim.vehicles.items()}
    nodes_b = {vid: int(v.node) for vid, v in env_b.sim.vehicles.items()}
    return {
        "mode": "legacy_request_snaps",
        "nodes_a": nodes_a,
        "nodes_b": nodes_b,
        "invariant_holds": nodes_a == nodes_b,
    }


def leaky_fixture_oracle_global_cross_fleet_maps() -> dict:
    """Sensitivity helper: oracle_global rebuilds maps from private fleet state.

    Primary ``local`` encode/masks never consult these maps. Draining peer battery
    to zero can change oracle feasibility counts — proving twin-world sensitivity
    of the leaky filter path.
    """
    env = _make_env(_toy_factory(), cert_filter_mode=CERT_FILTER_ORACLE)
    steps = env.reset(seed=0)
    vids = sorted(steps.keys())
    focal, peer = vids[0], vids[1]
    feas0, best0 = _oracle_cross_fleet_maps(env)
    env.sim.vehicles[peer].battery_kwh = 0.0
    feas1, best1 = _oracle_cross_fleet_maps(env)
    return {
        "mode": CERT_FILTER_ORACLE,
        "focal": focal,
        "peer": peer,
        "feas_before": feas0,
        "feas_after": feas1,
        "best_before": best0,
        "best_after": best1,
        "maps_changed": feas0 != feas1 or best0 != best1,
    }


def test_leaky_legacy_staging_fails_future_invariance():
    """Intentionally leaky fixture: future snap change alters start nodes."""
    report = leaky_fixture_legacy_staging_breaks_future_invariance()
    assert report["invariant_holds"] is False, (
        "expected legacy_request_snaps to break future-snap staging invariance "
        f"(nodes_a={report['nodes_a']}, nodes_b={report['nodes_b']})"
    )


def test_leaky_oracle_helper_exposes_cross_fleet_maps():
    """Document oracle sensitivity: helper rebuilds private cross-fleet maps."""
    report = leaky_fixture_oracle_global_cross_fleet_maps()
    assert report["mode"] == CERT_FILTER_ORACLE
    # On the line toy with announced tasks, draining peer SOC should drop feasibility.
    if report["feas_before"]:
        assert report["maps_changed"] is True


def test_casablanca_twin_world_optional():
    """If Casablanca eval data exists, repeat twin-world on a real scenario factory."""
    pytest.importorskip("osmnx")
    from race_casablanca.marl.scenarios import resolve_eval_dirs
    from race_casablanca.sim.scenario_loader import load_congestion_model, load_drive_graph, load_scenario

    paths = resolve_eval_dirs()
    if not paths:
        pytest.skip("no Casablanca eval scenarios")
    try:
        graph = load_drive_graph()
        model = load_congestion_model()
        sc = load_scenario(paths[0], load_network=False, graph=graph, model=model)
    except Exception as exc:  # noqa: BLE001 — asset/path failures → skip
        pytest.skip(f"Casablanca assets unavailable: {exc}")

    reqs0 = deepcopy(sc.requests)

    def factory(seed=0, n_vehicles=2):
        reqs = deepcopy(reqs0)
        for r in reqs:
            r.status = RequestStatus.UNRELEASED
            r.owner = None
        return {
            "scenario_id": sc.scenario_id,
            "graph": graph,
            "model": model,
            "requests": reqs,
            "fleet": {**sc.fleet, "n_vehicles": n_vehicles},
            "depot_node": sc.depot_node,
            "shift_start_s": sc.shift_start_s,
            "shift_end_s": sc.shift_end_s,
            "day": getattr(sc, "day", "Monday"),
        }

    env = _make_env(factory, n_vehicles=2)
    steps = env.reset(seed=0)
    vids = sorted(steps.keys())
    if len(vids) < 2:
        pytest.skip("scenario has fewer than 2 vehicles")
    focal, peer = vids[0], vids[1]
    _, vec0, op0, cm0 = _focal_encode(env, focal)
    env.sim.vehicles[peer].battery_kwh = 1.23
    _, vec1, op1, cm1 = _focal_encode(env, focal)
    np.testing.assert_array_equal(vec0, vec1)
    np.testing.assert_array_equal(op0, op1)
    np.testing.assert_array_equal(cm0, cm1)
