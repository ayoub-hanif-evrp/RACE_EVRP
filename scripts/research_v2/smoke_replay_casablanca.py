#!/usr/bin/env python3
"""Stage-01 C3 smoke: independent trace replay on real Casablanca episodes.

Runs methods A (no comm), B (full comm) and I (DEC rule) on research_v2/DEV seeds
(the development namespace only; never confirmatory or locked_final), at delays 0 s and 30 s,
on the procedural Casablanca network. For every run it:

* exports the executed event trace and request states (``OnlineSimulator.replay_export``),
* validates them with the independent validator ``sim.trace_replay.validate_trace``,
* checks the message ledger against the legacy bid counters (identity, not tolerance),
* records event-type counts, served / on-time counts and any violation codes.

Outputs go to ``data/casablanca/online_results/research_v2/stage01_c3_replay_smoke_v1/``.
Exit code 0 only if every run validates and every ledger identity holds.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))


def _sim_for(episode: dict, *, method_id: str, policy, soc: float, delay_s: float, seed: int, spread: bool):
    """Same construction as eval_dev_pilot._run_policy, but returns the simulator for replay."""
    from race_casablanca.marl.staging import stage_vehicles_causal, stable_u32
    from race_casablanca.sim.environment import OnlineSimulator, SimConfig
    from race_casablanca.sim.types import RequestStatus

    reqs = deepcopy(episode["requests"])
    for r in reqs:
        r.status = RequestStatus.UNRELEASED
        r.owner = None
    fleet = dict(episode["fleet"])
    nv = int(fleet.get("n_vehicles", 3))
    sim = OnlineSimulator(
        scenario_id=f"{episode['scenario_id']}/{method_id}",
        graph=episode["graph"],
        model=episode["model"],
        requests=reqs,
        fleet=fleet,
        depot_node=episode["depot_node"],
        shift_start_s=episode["shift_start_s"],
        shift_end_s=episode["shift_end_s"],
        config=SimConfig(
            info_mode="restricted",
            seed=seed,
            initial_soc=float(fleet.get("initial_soc", soc)),
            n_vehicles=nv,
            message_delay_s=float(delay_s),
            packet_loss_p=0.0,
            periodic_state_broadcast=False,
            decision_on_release=True,
            day=str(episode.get("day", "Monday")),
        ),
        policy=policy,
    )
    if spread:
        stage_vehicles_causal(
            sim,
            staging_seed=stable_u32("staging", "research_v2/dev", seed, episode["scenario_id"]),
            mode="depot_neighbors",
        )
    else:
        stage_vehicles_causal(sim, staging_seed=0, mode="all_depot")
    return sim


def _ledger_identities(sim) -> dict[str, Any]:
    bids = [e for e in sim.ledger.entries if e.msg_type == "task_bid"]
    attempted = sum(e.encoded_bytes for e in bids)
    dropped = sum(e.encoded_bytes for e in bids if e.dropped)
    delivered = sum(e.encoded_bytes for e in bids if e.delivered)
    scheduled = sum(e.encoded_bytes for e in bids if not e.dropped)
    checks = {
        "bid_attempted_bytes": (attempted, sim.n_bid_attempted_bytes),
        "bid_dropped_bytes": (dropped, sim.n_bid_dropped_bytes),
        "bid_scheduled_bytes": (scheduled, sim.n_bid_bytes),
        "bid_delivered_bytes": (delivered, sim.n_bid_delivered_bytes),
    }
    return {
        "checks": {k: {"ledger": int(a), "legacy": int(b), "equal": int(a) == int(b)} for k, (a, b) in checks.items()},
        "conservation_ok": bool(sim.ledger.conservation_ok()),
        "ledger_summary": sim.ledger_summary(),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-id", default="stage01_c3_replay_smoke_v1")
    p.add_argument("--master-seed", type=int, default=0)
    p.add_argument("--regimes", default="baseline,conflict_dense")
    p.add_argument("--methods", default="v2_A_no_comm,v2_B_full_comm,v2_I_dec_rule")
    p.add_argument("--delays", default="0,30")
    p.add_argument("--n-vehicles", type=int, default=3)
    p.add_argument("--soc", type=float, default=0.35)
    args = p.parse_args(argv)

    from eval_dev_pilot import _dev_seed, _make_policy, _stable_u32
    from race_casablanca.marl.episode_sampler import ProceduralEpisodeGenerator
    from race_casablanca.sim.trace_replay import validate_trace

    out_dir = ROOT / "data/casablanca/online_results/research_v2" / args.run_id
    out_dir.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    gen = ProceduralEpisodeGenerator.from_release(load_network=True)
    results: list[dict[str, Any]] = []
    for regime in [r.strip() for r in args.regimes.split(",") if r.strip()]:
        seed = _dev_seed(args.master_seed, regime, 0)
        episode = gen.make_episode(
            regime=regime,
            seed=seed,
            n_vehicles=int(args.n_vehicles),
            master_seed=args.master_seed,
            episode_index=0,
            energy_binding=False,
            seed_bank="research_v2/dev",
        )
        spread = regime == "conflict_dense"
        episode["spread_vehicles"] = spread
        for delay_s in [float(x) for x in args.delays.split(",") if x.strip()]:
            for method_id in [m.strip() for m in args.methods.split(",") if m.strip()]:
                t_run = time.perf_counter()
                sim = _sim_for(
                    episode,
                    method_id=method_id,
                    policy=_make_policy(method_id),
                    soc=float(args.soc),
                    delay_s=delay_s,
                    seed=seed + _stable_u32(method_id, delay_s) % 997,
                    spread=spread,
                )
                metrics = sim.run().to_dict()
                export = sim.replay_export()
                rep = validate_trace(
                    requests=export["requests"],
                    events=export["events"],
                    fleet_init=export["fleet_init"],
                    usable_battery_kwh=float(sim.energy.battery_kwh_max),
                )
                ident = _ledger_identities(sim)
                run_id = f"{regime}_{method_id}_d{int(delay_s)}"
                trace_path = out_dir / f"trace_{run_id}.json"
                trace_path.write_text(
                    json.dumps(export, indent=1, allow_nan=False, default=str) + "\n", encoding="utf-8"
                )
                results.append(
                    {
                        "run": run_id,
                        "regime": regime,
                        "method_id": method_id,
                        "delay_s": delay_s,
                        "scenario_id": episode["scenario_id"],
                        "seed": int(seed),
                        "validator_ok": bool(rep.ok),
                        "validator_violations": [{"code": v.code, "detail": v.detail} for v in rep.violations],
                        "n_served_validator": int(rep.n_served),
                        "n_on_time_validator": int(rep.n_on_time),
                        "n_released_validator": int(rep.n_released),
                        "event_counts": dict(Counter(e["type"] for e in export["events"])),
                        "sim_on_time_rate_all": float(metrics["on_time_rate_all"]),
                        "sim_n_served": float(metrics["n_served"]),
                        "ledger": ident,
                        "trace_file": trace_path.name,
                        "trace_sha256": __import__("hashlib").sha256(trace_path.read_bytes()).hexdigest(),
                        "wall_s": round(time.perf_counter() - t_run, 3),
                    }
                )
                print(
                    f"{run_id}: validator_ok={rep.ok} served={rep.n_served} on_time={rep.n_on_time} "
                    f"violations={[v.code for v in rep.violations]} "
                    f"ledger_equal={all(c['equal'] for c in ident['checks'].values())}",
                    flush=True,
                )

    def _run_ok(r: dict) -> bool:
        ledger_ok = all(c["equal"] for c in r["ledger"]["checks"].values()) and r["ledger"]["conservation_ok"]
        # Sim-reported served count must agree with the independent validator's count.
        served_ok = int(r["sim_n_served"]) == int(r["n_served_validator"])
        return bool(r["validator_ok"]) and ledger_ok and served_ok

    summary = {
        "schema_version": "research_v2.c3_replay_smoke.v1",
        "run_id": args.run_id,
        "split": "research_v2/dev",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "wall_s": round(time.perf_counter() - t0, 3),
        "n_runs": len(results),
        "n_runs_ok": sum(1 for r in results if _run_ok(r)),
        "all_ok": all(_run_ok(r) for r in results) and len(results) > 0,
        "runs": results,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"wrote {out_dir.relative_to(ROOT).as_posix()}/summary.json; all_ok={summary['all_ok']} ({summary['n_runs_ok']}/{summary['n_runs']})")
    return 0 if summary["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
