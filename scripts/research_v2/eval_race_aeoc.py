#!/usr/bin/env python3
"""RACE-AEOC validation screen + final development evaluation.

Paired inference is clustered on independent base scenarios (not condition cells).
No confirmatory bank access.
"""

from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[2]

CONDITIONS = [
    {"name": "nominal", "initial_soc": 0.85, "consumption_wh_per_km": 180.0, "usable_battery_kwh": 40.0, "peak_charge_power_kw": 22.0, "n_vehicles": 3},
    {"name": "low_soc", "initial_soc": 0.40, "consumption_wh_per_km": 180.0, "usable_battery_kwh": 40.0, "peak_charge_power_kw": 22.0, "n_vehicles": 3},
    {"name": "stressed_energy", "initial_soc": 0.45, "consumption_wh_per_km": 240.0, "usable_battery_kwh": 32.0, "peak_charge_power_kw": 11.0, "n_vehicles": 3},
    {"name": "slow_charge", "initial_soc": 0.50, "consumption_wh_per_km": 200.0, "usable_battery_kwh": 40.0, "peak_charge_power_kw": 7.0, "n_vehicles": 3},
]


def _make_policy(method_id: str, incumbent: float = 0.30):
    from race_casablanca.policies.charging_controller import ChargingController
    from race_casablanca.policies.greedy import GreedyInsertionPolicy
    from race_casablanca.policies.race_aeoc import AEOC_A, AEOC_B, AEOC_C
    from race_casablanca.policies.race_eo import EOAnticipatoryPolicy, EODeterministicPolicy

    if method_id.startswith("greedy_fixed_"):
        soc = float(method_id.rsplit("_", 1)[-1])
        return GreedyInsertionPolicy(charging=ChargingController(mode="charge_to_target", target_soc=soc))
    if method_id == "adaptive_headroom":
        return GreedyInsertionPolicy(charging=ChargingController(mode="adaptive_headroom", target_soc=1.0, headroom_threshold_kwh=3.0))
    if method_id == "eo_det":
        return EODeterministicPolicy(time_budget_s=0.2)
    if method_id == "eo_ant":
        return EOAnticipatoryPolicy(time_budget_s=0.25, n_scenarios=2, n_synthetic_requests=3)
    if method_id == "aeoc_A":
        return AEOC_A(incumbent_target_soc=incumbent)
    if method_id == "aeoc_B":
        return AEOC_B(incumbent_target_soc=incumbent)
    if method_id == "aeoc_C":
        return AEOC_C(incumbent_target_soc=incumbent, n_scenarios=2, n_synthetic=3)
    raise ValueError(method_id)


def _apply(fleet: dict, cond: dict) -> dict:
    f = dict(fleet)
    for k in ("consumption_wh_per_km", "usable_battery_kwh", "peak_charge_power_kw", "initial_soc", "n_vehicles"):
        if k in cond:
            f[k] = cond[k]
    if "peak_charge_power_kw" in cond:
        curve = dict(f.get("charging_curve") or {})
        curve["peak_power_kw"] = float(cond["peak_charge_power_kw"])
        f["charging_curve"] = curve
    return f


def _run_one(episode: dict, method_id: str, cond: dict, sim_seed: int, staging_seed: int, incumbent: float) -> dict[str, Any]:
    from race_casablanca.marl.staging import stage_vehicles_causal
    from race_casablanca.sim.environment import OnlineSimulator, SimConfig
    from race_casablanca.sim.types import RequestStatus

    policy = _make_policy(method_id, incumbent=incumbent)
    reqs = deepcopy(episode["requests"])
    for r in reqs:
        r.status = RequestStatus.UNRELEASED
        r.owner = None
    fleet = _apply(dict(episode["fleet"]), cond)
    soc = float(fleet.get("initial_soc", 1.0))
    nv = int(fleet.get("n_vehicles", 3))
    sim = OnlineSimulator(
        scenario_id=f"{episode['scenario_id']}/{method_id}/{cond['name']}",
        graph=episode["graph"],
        model=episode["model"],
        requests=reqs,
        fleet=fleet,
        depot_node=episode["depot_node"],
        shift_start_s=episode["shift_start_s"],
        shift_end_s=episode["shift_end_s"],
        config=SimConfig(
            info_mode="full",
            seed=int(sim_seed),
            packet_loss_seed=int(sim_seed),
            initial_soc=soc,
            n_vehicles=nv,
            message_delay_s=0.0,
            packet_loss_p=0.0,
            decision_on_release=True,
            day=str(episode.get("day", "Monday")),
        ),
        policy=policy,
    )
    stage_vehicles_causal(sim, staging_seed=int(staging_seed), mode="all_depot")
    t0 = time.perf_counter()
    m = sim.run().to_dict()
    wall = time.perf_counter() - t0
    return {
        "ok": True,
        "method_id": method_id,
        "condition": cond["name"],
        "base_scenario_id": episode["scenario_id"],
        "regime": episode["metadata"]["regime"],
        "episode_index": episode["metadata"]["episode_index"],
        "on_time_rate_all": float(m["on_time_rate_all"]),
        "n_served": float(m["n_served"]),
        "n_charges": float(m.get("n_charges", 0) or 0),
        "charge_duration_s": float(m.get("charge_duration_s", 0.0) or 0.0),
        "n_strandings": float(getattr(sim, "n_strandings", 0) or 0),
        "wall_s": float(wall),
        "soc": soc,
    }


def _paired_by_base(rows: list[dict], methods: list[str], ref: str) -> dict:
    # Average over conditions within each base scenario, then pair
    by_base_method = {}
    for r in rows:
        key = (r["base_scenario_id"], r["method_id"])
        by_base_method.setdefault(key, []).append(float(r["on_time_rate_all"]))
    bases = sorted({r["base_scenario_id"] for r in rows})
    out = {}
    for m in methods:
        if m == ref:
            continue
        diffs = []
        wins = ties = losses = 0
        for b in bases:
            if (b, ref) not in by_base_method or (b, m) not in by_base_method:
                continue
            a = float(np.mean(by_base_method[(b, m)]))
            r0 = float(np.mean(by_base_method[(b, ref)]))
            d = a - r0
            diffs.append(d)
            if d > 1e-12:
                wins += 1
            elif d < -1e-12:
                losses += 1
            else:
                ties += 1
        if not diffs:
            continue
        arr = np.asarray(diffs, dtype=float)
        rng = np.random.default_rng(0)
        boots = [float(arr[rng.integers(0, len(arr), len(arr))].mean()) for _ in range(2000)]
        out[m] = {
            "ref": ref,
            "n_base_scenarios": len(arr),
            "mean_delta_ot": float(arr.mean()),
            "ci95": [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))],
            "wins": wins,
            "ties": ties,
            "losses": losses,
            "pct_ge_2pp": float(np.mean(arr >= 0.02)),
        }
    return out


def _build_episodes(n_base: int, bank: str, master: int):
    from race_casablanca.marl.episode_sampler import ProceduralEpisodeGenerator
    from race_casablanca.marl.seed_banks import episode_research_v2_seed

    gen = ProceduralEpisodeGenerator.from_release(load_network=True)
    regimes = ["baseline", "peak_stress", "tight_windows", "conflict_dense"]
    eps = []
    for i in range(n_base):
        regime = regimes[i % len(regimes)]
        seed = episode_research_v2_seed(master, i, bank=bank)
        ep = gen.make_episode(
            regime=regime,
            seed=seed,
            n_vehicles=3,
            energy_binding=True,
            initial_soc=0.7,
            seed_bank=bank,
        )
        ep["metadata"] = {"regime": regime, "episode_index": i}
        eps.append(ep)
    return eps


def _run_matrix(episodes, methods, conditions, incumbent: float, workers: int = 1) -> list[dict]:
    jobs = []
    for ep in episodes:
        for cond in conditions:
            for mid in methods:
                sim_seed = 7000 + ep["metadata"]["episode_index"] * 31 + (hash(cond["name"]) % 89)
                staging = 9000 + ep["metadata"]["episode_index"]
                jobs.append((ep, mid, cond, sim_seed, staging))

    rows = []
    total = len(jobs)

    def _one(job):
        ep, mid, cond, sim_seed, staging = job
        try:
            return _run_one(ep, mid, cond, sim_seed, staging, incumbent)
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "method_id": mid, "condition": cond["name"], "base_scenario_id": ep["scenario_id"], "error": str(e)}

    if workers <= 1:
        for i, job in enumerate(jobs, 1):
            row = _one(job)
            rows.append(row)
            if row.get("ok"):
                print(f"[{i}/{total}] {row['method_id']:16s} {row['condition']:16s} OT={row['on_time_rate_all']:.3f} chg={row['n_charges']:.0f} wall={row['wall_s']:.2f}", flush=True)
            else:
                print(f"[{i}/{total}] FAIL {row}", flush=True)
    else:
        done = 0
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(_one, j) for j in jobs]
            for fut in as_completed(futs):
                row = fut.result()
                rows.append(row)
                done += 1
                if row.get("ok"):
                    print(f"[{done}/{total}] {row['method_id']:16s} {row['condition']:16s} OT={row['on_time_rate_all']:.3f}", flush=True)
                else:
                    print(f"[{done}/{total}] FAIL {row.get('error')}", flush=True)
    return rows


def _summarize(rows: list[dict], methods: list[str]) -> dict:
    ok = [r for r in rows if r.get("ok")]
    means = {
        m: {
            "mean_ot": float(np.mean([r["on_time_rate_all"] for r in ok if r["method_id"] == m])),
            "mean_charges": float(np.mean([r["n_charges"] for r in ok if r["method_id"] == m])),
            "mean_charge_s": float(np.mean([r["charge_duration_s"] for r in ok if r["method_id"] == m])),
            "mean_wall_s": float(np.mean([r["wall_s"] for r in ok if r["method_id"] == m])),
            "n": int(sum(1 for r in ok if r["method_id"] == m)),
        }
        for m in methods
        if any(r["method_id"] == m for r in ok)
    }
    # strongest among non-aeoc baselines present
    base_ids = [m for m in methods if not m.startswith("aeoc_")]
    base_means = {m: means[m]["mean_ot"] for m in base_ids if m in means}
    strongest = max(base_means, key=base_means.get) if base_means else methods[0]
    by_cond = {}
    for c in sorted({r["condition"] for r in ok}):
        by_cond[c] = {
            m: float(np.mean([r["on_time_rate_all"] for r in ok if r["method_id"] == m and r["condition"] == c]))
            for m in methods
            if any(r["method_id"] == m and r["condition"] == c for r in ok)
        }
    return {
        "n_ok": len(ok),
        "n_failed": sum(1 for r in rows if not r.get("ok")),
        "n_base_scenarios": len({r["base_scenario_id"] for r in ok}),
        "strongest_baseline": strongest,
        "method_means": means,
        "by_condition_mean_ot": by_cond,
        "paired_vs_strongest_base_clustered": _paired_by_base(ok, list(means), strongest),
        "total_strandings": float(sum(r.get("n_strandings", 0) for r in ok)),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["screen", "final"], required=True)
    ap.add_argument("--n-base", type=int, default=0)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--incumbent", type=float, default=0.30)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    if args.phase == "screen":
        n_base = args.n_base or 8
        bank = "research_v2/val"
        master = 311
        methods = [
            "greedy_fixed_0.3",
            "greedy_fixed_0.5",
            "greedy_fixed_0.7",
            "adaptive_headroom",
            "aeoc_A",
            "aeoc_B",
            "aeoc_C",
        ]
        conditions = CONDITIONS  # 8*4*7 = 224
        out = args.out or (ROOT / "data/casablanca/online_results/research_v2/aeoc_screen_v1")
    else:
        n_base = args.n_base or 30
        bank = "research_v2/aeoc_dev"
        master = 3601
        # filled after screen; default keep all aeoc + strong baselines + best eo
        methods = [
            "greedy_fixed_0.3",
            "greedy_fixed_0.5",
            "greedy_fixed_0.7",
            "adaptive_headroom",
            "eo_det",
            "aeoc_C",
        ]
        conditions = CONDITIONS
        out = args.out or (ROOT / "data/casablanca/online_results/research_v2/aeoc_final_v1")

    out.mkdir(parents=True, exist_ok=True)
    episodes = _build_episodes(n_base, bank, master)
    protocol = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "phase": args.phase,
        "n_base": n_base,
        "bank": bank,
        "methods": methods,
        "conditions": [c["name"] for c in conditions],
        "incumbent_target_soc": args.incumbent,
        "inference": "base-scenario clustered (mean over conditions within base)",
        "n_jobs": n_base * len(conditions) * len(methods),
    }
    (out / "protocol.json").write_text(json.dumps(protocol, indent=2), encoding="utf-8")
    rows = _run_matrix(episodes, methods, conditions, incumbent=args.incumbent, workers=args.workers)
    summary = _summarize(rows, methods)
    summary["created_utc"] = datetime.now(timezone.utc).isoformat()
    summary["phase"] = args.phase
    (out / "rows.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({"strongest": summary["strongest_baseline"], "means": {k: v["mean_ot"] for k, v in summary["method_means"].items()}, "paired": summary["paired_vs_strongest_base_clustered"]}, indent=2))
    return 0 if summary["n_failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
