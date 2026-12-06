"""research_v2 C5/C1: deterministic staging seeds; causal placement."""

from __future__ import annotations

from types import SimpleNamespace

from race_casablanca.marl.staging import (
    depot_neighborhood_nodes,
    stage_vehicles_causal,
    stable_u32,
)
from race_casablanca.sim.synthetic import make_line_graph


class _BoomRequests(dict):
    """Raises if staging accidentally iterates request geometry."""

    def values(self):  # noqa: D401
        raise AssertionError("stage_vehicles_causal must not read request values")

    def items(self):
        raise AssertionError("stage_vehicles_causal must not read request items")

    def keys(self):
        raise AssertionError("stage_vehicles_causal must not read request keys")

    def __iter__(self):
        raise AssertionError("stage_vehicles_causal must not iterate requests")


def test_stable_u32_deterministic():
    a = stable_u32("staging", 7, "synthetic/x")
    b = stable_u32("staging", 7, "synthetic/x")
    c = stable_u32("staging", 8, "synthetic/x")
    assert a == b
    assert a != c
    assert 0 <= a < 2**32


def test_stage_vehicles_causal_all_depot():
    graph = make_line_graph()
    depot = 0
    vehicles = {
        "V1": SimpleNamespace(node=3, ready_s=10.0),
        "V2": SimpleNamespace(node=2, ready_s=5.0),
    }
    sim = SimpleNamespace(
        depot_node=depot,
        now_s=0.0,
        graph=graph,
        vehicles=vehicles,
        requests={"R1": SimpleNamespace(snap_node=3)},
    )
    placed = stage_vehicles_causal(sim, staging_seed=123, mode="all_depot")
    assert placed == {"V1": depot, "V2": depot}
    assert vehicles["V1"].node == depot and vehicles["V2"].node == depot
    assert vehicles["V1"].ready_s == 0.0


def test_stage_vehicles_causal_depot_neighbors_does_not_read_request_snaps():
    graph = make_line_graph()
    depot = 0
    vehicles = {
        "V1": SimpleNamespace(node=0, ready_s=0.0),
        "V2": SimpleNamespace(node=0, ready_s=0.0),
    }
    # If staging read these, it would place at node 3; causal mode must ignore.
    sim = SimpleNamespace(
        depot_node=depot,
        now_s=0.0,
        graph=graph,
        vehicles=vehicles,
        requests=_BoomRequests(R1=SimpleNamespace(snap_node=3)),
    )
    placed = stage_vehicles_causal(sim, staging_seed=99, mode="depot_neighbors")
    neigh = set(depot_neighborhood_nodes(graph, depot, radius=3))
    assert set(placed.values()) <= neigh
    for vid, node in placed.items():
        assert int(vehicles[vid].node) == int(node)
        assert int(node) in neigh
