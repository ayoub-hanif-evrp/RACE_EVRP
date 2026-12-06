"""Causal fleet staging independent of unreleased request realizations.

Staging positions MUST NOT be derived from the episode's request snap_nodes
(those may be unreleased / future information). Uses a separate RNG stream
and depot-neighborhood candidates on the road graph.
"""

from __future__ import annotations

import hashlib
from typing import Any

import numpy as np


def stable_u32(*parts: Any) -> int:
    """Deterministic 32-bit digest (never Python's randomized hash())."""
    h = hashlib.sha256()
    for p in parts:
        h.update(str(p).encode("utf-8"))
        h.update(b"\0")
    return int.from_bytes(h.digest()[:4], "big")


def depot_neighborhood_nodes(graph, depot_node: int, *, radius: int = 3, cap: int = 64) -> list[int]:
    """BFS neighborhood of depot (inclusive). Falls back to [depot]."""
    depot = int(depot_node)
    if graph is None:
        return [depot]
    if depot not in graph:
        return [depot]
    seen = {depot}
    frontier = [depot]
    out = [depot]
    depth = 0
    while frontier and depth < int(radius) and len(out) < int(cap):
        nxt = []
        for u in frontier:
            for v in graph.successors(u):
                vi = int(v)
                if vi in seen:
                    continue
                seen.add(vi)
                out.append(vi)
                nxt.append(vi)
                if len(out) >= int(cap):
                    break
            if len(out) >= int(cap):
                break
        frontier = nxt
        depth += 1
    return out or [depot]


def stage_vehicles_causal(
    sim,
    *,
    staging_seed: int,
    mode: str = "depot_neighbors",
    radius: int = 3,
) -> dict[str, int]:
    """Place vehicles without reading request locations.

    Modes:
      - ``all_depot``: every vehicle at depot (no spread).
      - ``depot_neighbors``: sample distinct-preferring nodes from depot BFS ball.
    Returns mapping vehicle_id -> node.
    """
    depot = int(sim.depot_node)
    vids = list(sim.vehicles.keys())
    if mode == "all_depot" or not vids:
        for vid in vids:
            v = sim.vehicles[vid]
            v.node = depot
            v.ready_s = float(sim.now_s)
        return {vid: depot for vid in vids}

    rng = np.random.default_rng(int(staging_seed))
    # OnlineSimulator stores the road graph on ``router.graph``; toy/stubs may set ``sim.graph``.
    graph = getattr(sim, "graph", None)
    if graph is None:
        router = getattr(sim, "router", None)
        graph = getattr(router, "graph", None) if router is not None else None
    candidates = depot_neighborhood_nodes(graph, depot, radius=radius)
    # Prefer unique nodes when possible.
    if len(candidates) >= len(vids):
        chosen = list(rng.choice(candidates, size=len(vids), replace=False))
    else:
        chosen = [int(x) for x in rng.choice(candidates, size=len(vids), replace=True)]
    placed: dict[str, int] = {}
    for vid, node in zip(vids, chosen):
        node_i = int(node)
        v = sim.vehicles[vid]
        v.node = node_i
        v.ready_s = float(sim.now_s)
        placed[vid] = node_i
    return placed
