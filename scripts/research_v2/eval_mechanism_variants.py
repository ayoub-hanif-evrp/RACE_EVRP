#!/usr/bin/env python3
"""Controlled V0–V4 same-core mechanism experiment (Prompt 04 Task 3).

Runs on (a) the independent tiny ownership scenario and (b) a bounded
corrective_dev diagnostic slice with common-state pairing (DC-C01).
Does NOT touch confirmatory banks.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _stable_u32(*parts: Any) -> int:
    h = hashlib.sha256()
    for p in parts:
        h.update(str(p).encode("utf-8"))
        h.update(b"\0")
    return int.from_bytes(h.digest()[:4], "big")


def _tiny_episode() -> dict:
    """Peer-info ownership scenario from exact case 01."""

    from race_casablanca.sim.synthetic import make_line_graph, make_unit_congestion, make_two_request_scenario
    from race_casablanca.sim.types import Request, RequestStatus

    fleet = dict(make_two_request_scenario()["fleet"])
    fleet["n_vehicles"] = 2
    return {
        "scenario_id": "tiny/peer_owner_change",
        "graph": make_line_graph(),
        "model": make_unit_congestion(),
        "requests": [
            Request("R1", 2, 0.0, 0.0, 3600.0, 30.0, 10.0, status=RequestStatus.UNRELEASED),
        ],
        "fleet": fleet,
        "depot_node": 0,
        "shift_start_s": 0.0,
        "shift_end_s": 8 * 3600.0,
        "day": "Monday",
        "fixed_starts": {"V1": 0, "V2": 2},
    }


def _run_one(
    episode: dict,
    *,
    variant: str,
    delay_s: float,
    sim_seed: int,
    staging_seed: int | None,
    staging_mode: str = "all_depot",
) -> dict[str, Any]:
    from race_casablanca.policies.dec_mechanism_core import make_mechanism_variant
    from race_casablanca.sim.environment import OnlineSimulator, SimConfig
    from race_casablanca.sim.types import RequestStatus
    from race_casablanca.marl.staging import stage_vehicles_causal

    policy = make_mechanism_variant(variant, rng_seed=0)  # type: ignore[arg-type]
    reqs = deepcopy(episode["requests"])
    for r in reqs:
        r.status = RequestStatus.UNRELEASED
        r.owner = None
    fleet = dict(episode["fleet"])
    nv = int(fleet.get("n_vehicles", 2))
    sim = OnlineSimulator(
        scenario_id=f"{episode['scenario_id']}/{variant}/d{int(delay_s)}",
        graph=episode["graph"],
        model=episode["model"],
        requests=reqs,
        fleet=fleet,
        depot_node=episode["depot_node"],
        shift_start_s=episode["shift_start_s"],
        shift_end_s=episode["shift_end_s"],
        config=SimConfig(
            info_mode="restricted",
            seed=int(sim_seed),
            packet_loss_seed=int(sim_seed),
            initial_soc=float(fleet.get("initial_soc", 1.0)),
            n_vehicles=nv,
            message_delay_s=float(delay_s),
            packet_loss_p=0.0,
            periodic_state_broadcast=False,
            decision_on_release=True,
            day=str(episode.get("day", "Monday")),
        ),
        policy=policy,
    )
    if episode.get("fixed_starts"):
        for vid, node in episode["fixed_starts"].items():
            if vid in sim.vehicles:
                sim.vehicles[vid].node = int(node)
                sim.vehicles[vid].ready_s = float(episode["shift_start_s"])
    elif staging_seed is not None:
        stage_vehicles_causal(sim, staging_seed=int(staging_seed), mode=str(staging_mode))

    init_parts = [f"{vid}:{int(v.node)}:{float(v.battery_kwh):.6f}" for vid, v in sorted(sim.vehicles.items())]
    init_hash = _sha("|".join(init_parts))
    t0 = time.perf_counter()
    m = sim.run().to_dict()
    wall = time.perf_counter() - t0
    ctr = getattr(policy, "counters", None)
    owners = {rid: r.owner for rid, r in sim.requests.items()}
    return {
        "variant": variant,
        "delay_s": float(delay_s),
        "scenario_id": episode["scenario_id"],
        "sim_seed": int(sim_seed),
        "staging_seed": staging_seed,
        "init_fleet_hash": init_hash,
        "on_time_rate_all": float(m["on_time_rate_all"]),
        "n_served": float(m["n_served"]),
        "n_requests": float(m.get("n_requests", len(sim.requests))),
        "n_bid_attempted_bytes": float(getattr(sim, "n_bid_attempted_bytes", 0) or 0),
        "n_bid_delivered_bytes": float(getattr(sim, "n_bid_delivered_bytes", 0) or 0),
        "n_bid_attempted_messages": float(getattr(sim, "n_bid_attempted_messages", 0) or 0),
        "n_claims_sim": float(getattr(sim, "n_claims", 0) or 0),
        "n_failed_claims": float(getattr(sim, "n_failed_claims", 0) or 0),
        "owners": owners,
        "wall_s": float(wall),
        "counters": {
            "n_assignment_changes_from_info": int(getattr(ctr, "n_assignment_changes_from_info", 0) or 0),
            "n_stale_bid_deferrals": int(getattr(ctr, "n_stale_bid_deferrals", 0) or 0),
            "n_claims": int(getattr(ctr, "n_claims", 0) or 0),
            "n_rejected_claims": int(getattr(ctr, "n_rejected_claims", 0) or 0),
            "n_sends": int(getattr(ctr, "n_sends", 0) or 0),
            "n_charges": int(getattr(ctr, "n_charges", 0) or 0),
            "n_send_suppressed": int(getattr(ctr, "n_send_suppressed", 0) or 0),
        },
    }


def _summarize(rows: list[dict]) -> dict:
    by_v: dict[str, list] = {}
    for r in rows:
        by_v.setdefault(r["variant"], []).append(r)
    out = {}
    for v, rs in by_v.items():
        n = len(rs)
        out[v] = {
            "n": n,
            "mean_ot": sum(r["on_time_rate_all"] for r in rs) / n,
            "mean_bytes": sum(r["n_bid_attempted_bytes"] for r in rs) / n,
            "mean_assign_changes": sum(r["counters"]["n_assignment_changes_from_info"] for r in rs) / n,
            "mean_sends": sum(r["counters"]["n_sends"] for r in rs) / n,
            "mean_wall_s": sum(r["wall_s"] for r in rs) / n,
        }
    # Paired contrasts on matching (scenario, delay, init_hash)
    key = lambda r: (r["scenario_id"], r["delay_s"], r["init_fleet_hash"])
    indexed: dict[tuple, dict[str, dict]] = {}
    for r in rows:
        indexed.setdefault(key(r), {})[r["variant"]] = r
    contrasts = {}
    pairs = [
        ("V1-V0", "V1", "V0"),
        ("V2-V1", "V2", "V1"),
        ("V3-V1", "V3", "V1"),
        ("V4-V3", "V4", "V3"),
        ("V4-V2", "V4", "V2"),
        ("V2-V2_placebo", "V2", "V2_placebo"),
        ("V2-V2_nosend", "V2", "V2_nosend"),
        ("V4-V4_placebo", "V4", "V4_placebo"),
        ("V4-V4_nosend", "V4", "V4_nosend"),
    ]
    for name, a, b in pairs:
        diffs = []
        for cell in indexed.values():
            if a in cell and b in cell:
                diffs.append(100.0 * (cell[a]["on_time_rate_all"] - cell[b]["on_time_rate_all"]))
        if diffs:
            diffs_sorted = sorted(diffs)
            mid = len(diffs_sorted) // 2
            contrasts[name] = {
                "n_paired": len(diffs),
                "mean_dOT_pp": sum(diffs) / len(diffs),
                "median_dOT_pp": diffs_sorted[mid],
                "wins": sum(1 for d in diffs if d > 1e-9),
                "losses": sum(1 for d in diffs if d < -1e-9),
                "ties": sum(1 for d in diffs if abs(d) <= 1e-9),
            }
    return {"by_variant": out, "contrasts_pp": contrasts}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "data/casablanca/online_results/research_v2/corrective_mechanism_v1")
    ap.add_argument("--include-casablanca", action="store_true")
    ap.add_argument("--n-episodes", type=int, default=4)
    ap.add_argument("--regimes", nargs="+", default=["baseline"])
    args = ap.parse_args()

    from race_casablanca.policies.dec_mechanism_core import VARIANT_IDS

    rows: list[dict] = []
    # Tiny exact mechanism matrix
    tiny = _tiny_episode()
    for delay in (0.0, 30.0):
        hashes = set()
        for variant in VARIANT_IDS:
            row = _run_one(tiny, variant=variant, delay_s=delay, sim_seed=101, staging_seed=None)
            hashes.add(row["init_fleet_hash"])
            rows.append(row)
        if len(hashes) != 1:
            raise SystemExit(f"tiny init hash mismatch across variants at delay={delay}: {hashes}")

    if args.include_casablanca:
        import sys

        sys.path.insert(0, str(ROOT / "scripts" / "research_v2"))
        from eval_dev_pilot import _dev_seed  # type: ignore
        from race_casablanca.marl.episode_sampler import ProceduralEpisodeGenerator

        master = 33_000_000
        bank = "research_v2/corrective_dev"
        print("Loading Casablanca network for mechanism diagnostic...", flush=True)
        gen = ProceduralEpisodeGenerator.from_release(load_network=True)
        for regime in args.regimes:
            for ep in range(int(args.n_episodes)):
                seed = _dev_seed(master, regime, ep, bank=bank)
                episode = gen.make_episode(
                    regime=regime,
                    seed=seed,
                    n_vehicles=3,
                    master_seed=master,
                    episode_index=ep,
                    energy_binding=False,
                    seed_bank=bank,
                )
                spread = regime == "conflict_dense"
                staging_mode = "depot_neighbors" if spread else "all_depot"
                staging_seed = (
                    0
                    if staging_mode == "all_depot"
                    else _stable_u32("staging", bank, episode["scenario_id"], staging_mode, 0)
                )
                ep_clean = {k: v for k, v in episode.items() if k != "fixed_starts"}
                for delay in (0.0, 30.0):
                    sim_seed = _stable_u32("sim", seed, delay, 0.0)
                    cell_hashes: set[str] = set()
                    for variant in VARIANT_IDS:
                        row = _run_one(
                            ep_clean,
                            variant=variant,
                            delay_s=delay,
                            sim_seed=sim_seed,
                            staging_seed=int(staging_seed),
                            staging_mode=staging_mode,
                        )
                        cell_hashes.add(row["init_fleet_hash"])
                        row["regime"] = regime
                        row["ep"] = ep
                        row["split"] = bank
                        rows.append(row)
                    if len(cell_hashes) != 1:
                        raise SystemExit(
                            f"casablanca init mismatch regime={regime} ep={ep} d={delay}: {cell_hashes}"
                        )

    summary = _summarize(rows)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "rows.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    payload = {
        "schema_version": "research_v2.corrective_mechanism.v1",
        "run_id": "corrective_mechanism_v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "n_rows": len(rows),
        "variants": list(VARIANT_IDS),
        "summary": summary,
        "notes": [
            "V0 immediate no-comm; V1 causal timing no-comm; V2 causal+peer; V3 value no-comm; V4 value+peer",
            "placebo: send enabled, ignore_peer_bids=True; nosend: allow_send=False, no artificial wait",
            "No confirmatory bank access.",
        ],
    }
    (args.out / "summary.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload["summary"], indent=2))
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
