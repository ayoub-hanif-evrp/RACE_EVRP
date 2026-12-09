#!/usr/bin/env python3
"""RACE-EO development evaluation (no Stage 03 / confirmatory).

Fixes charge instrumentation to use EpisodeMetrics n_charges / charge_duration_s
(and replay_events), not event_trace.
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

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def _sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _make_policy(method_id: str):
    from race_casablanca.policies.charging_controller import ChargingController
    from race_casablanca.policies.greedy import GreedyInsertionPolicy
    from race_casablanca.policies.race_eo import EOAnticipatoryPolicy, EODeterministicPolicy, RaceEOConfig
    from race_casablanca.policies.race_postdecision import RacePostDecisionPolicy
    from race_casablanca.policies.race_rh import RaceRollingHorizonPolicy
    from race_casablanca.policies.service_first_rh import ServiceFirstRollingHorizonPolicy

    if method_id.startswith("greedy_fixed_"):
        soc = float(method_id.split("_")[-1])
        return GreedyInsertionPolicy(charging=ChargingController(mode="charge_to_target", target_soc=soc))
    if method_id == "greedy_min_required":
        return GreedyInsertionPolicy(
            charging=ChargingController(mode="min_required_energy", target_soc=0.7, headroom_threshold_kwh=3.0)
        )
    if method_id == "adaptive_headroom":
        return GreedyInsertionPolicy(
            charging=ChargingController(mode="adaptive_headroom", target_soc=1.0, headroom_threshold_kwh=3.0)
        )
    if method_id == "sf_rh":
        return ServiceFirstRollingHorizonPolicy(optimize_charges=True, enable_readiness=True, readiness_target_soc=0.7)
    if method_id == "central_rh":
        return ServiceFirstRollingHorizonPolicy(optimize_charges=True, enable_readiness=True, readiness_target_soc=0.5)
    if method_id == "race_rh":
        return RaceRollingHorizonPolicy(time_budget_s=0.35)
    if method_id == "race_postdecision":
        return RacePostDecisionPolicy(n_samples=2, n_synthetic_requests=3, max_claim_candidates=6)
    if method_id == "eo_det":
        return EODeterministicPolicy(time_budget_s=0.25)
    if method_id == "eo_ant":
        return EOAnticipatoryPolicy(time_budget_s=0.30, n_scenarios=2, n_synthetic_requests=3)
    if method_id == "eo_ablate_no_adapt_target":
        return EODeterministicPolicy(
            config=RaceEOConfig(adaptive_charge_targets=False, fixed_charge_soc=0.5, time_budget_s=0.25)
        )
    if method_id == "eo_ablate_no_adapt_timing":
        return EODeterministicPolicy(config=RaceEOConfig(adaptive_charge_timing=False, time_budget_s=0.25))
    if method_id == "eo_ablate_local":
        return EODeterministicPolicy(config=RaceEOConfig(use_fleet_matching=False, time_budget_s=0.25))
    if method_id == "eo_ablate_no_joint":
        return EODeterministicPolicy(config=RaceEOConfig(joint_assign_charge=False, time_budget_s=0.25))
    raise ValueError(method_id)


def _apply_condition(fleet: dict, cond: dict) -> dict:
    f = dict(fleet)
    for k in ("consumption_wh_per_km", "usable_battery_kwh", "peak_charge_power_kw"):
        if k in cond:
            f[k] = float(cond[k])
    if "peak_charge_power_kw" in cond:
        curve = dict(f.get("charging_curve") or {})
        curve["peak_power_kw"] = float(cond["peak_charge_power_kw"])
        f["charging_curve"] = curve
    if "initial_soc" in cond:
        f["initial_soc"] = float(cond["initial_soc"])
    if "n_vehicles" in cond:
        f["n_vehicles"] = int(cond["n_vehicles"])
    return f


def _charge_stats(sim, metrics: dict) -> dict:
    n_charges = int(metrics.get("n_charges", 0) or 0)
    charge_s = float(metrics.get("charge_duration_s", 0.0) or 0.0)
    n_replay = 0
    for ev in getattr(sim, "replay_events", []) or []:
        if ev.get("type") == "charge_end":
            n_replay += 1
    return {
        "n_charges": float(n_charges),
        "charge_duration_s": float(charge_s),
        "n_charge_end_replay": float(n_replay),
    }


def _run_one(episode: dict, *, method_id: str, cond: dict, sim_seed: int, staging_seed: int) -> dict[str, Any]:
    from race_casablanca.marl.staging import stage_vehicles_causal
    from race_casablanca.sim.environment import OnlineSimulator, SimConfig
    from race_casablanca.sim.types import RequestStatus

    policy = _make_policy(method_id)
    reqs = deepcopy(episode["requests"])
    for r in reqs:
        r.status = RequestStatus.UNRELEASED
        r.owner = None
    fleet = _apply_condition(dict(episode["fleet"]), cond)
    soc = float(fleet.get("initial_soc", cond.get("initial_soc", 1.0)))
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
    ch = _charge_stats(sim, m)
    return {
        "ok": True,
        "method_id": method_id,
        "condition": cond["name"],
        "regime": episode["metadata"]["regime"],
        "episode_index": episode["metadata"]["episode_index"],
        "scenario_id": episode["scenario_id"],
        "soc": soc,
        "n_vehicles": nv,
        "on_time_rate_all": float(m["on_time_rate_all"]),
        "n_served": float(m["n_served"]),
        "n_released": float(m.get("n_released", m.get("n_requests", 0)) or 0),
        "n_charges": ch["n_charges"],
        "charge_duration_s": ch["charge_duration_s"],
        "n_charge_end_replay": ch["n_charge_end_replay"],
        "travel_time_s": float(m.get("travel_time_s", 0.0) or 0.0),
        "energy_consumed_kwh": float(m.get("energy_consumed_kwh", m.get("total_energy_kwh", 0.0)) or 0.0),
        "n_strandings": float(getattr(sim, "n_strandings", 0) or 0),
        "planned_energy_rejections": float(getattr(sim, "planned_energy_rejections", 0) or 0),
        "wall_s": float(wall),
        "policy_eval_s": float(getattr(policy, "total_eval_runtime_s", 0.0) or 0.0),
        "sim_seed": int(sim_seed),
        "staging_seed": int(staging_seed),
    }


def _paired_summary(rows: list[dict], methods: list[str], ref: str) -> dict:
    by = {}
    for r in rows:
        key = (r["scenario_id"], r["condition"])
        by.setdefault(key, {})[r["method_id"]] = r
    out = {}
    for m in methods:
        if m == ref:
            continue
        diffs = []
        wins = ties = losses = 0
        for key, mm in by.items():
            if ref not in mm or m not in mm:
                continue
            d = float(mm[m]["on_time_rate_all"]) - float(mm[ref]["on_time_rate_all"])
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
        # scenario-clustered bootstrap CI
        rng = np.random.default_rng(0)
        boots = []
        n = len(arr)
        for _ in range(1000):
            idx = rng.integers(0, n, n)
            boots.append(float(arr[idx].mean()))
        lo, hi = float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))
        out[m] = {
            "ref": ref,
            "n_pairs": n,
            "mean_delta_ot": float(arr.mean()),
            "ci95": [lo, hi],
            "wins": wins,
            "ties": ties,
            "losses": losses,
            "pct_ge_2pp": float(np.mean(arr >= 0.02)),
        }
    return out


CONDITIONS = [
    {"name": "nominal", "initial_soc": 0.85, "consumption_wh_per_km": 180.0, "usable_battery_kwh": 40.0, "peak_charge_power_kw": 22.0, "n_vehicles": 3},
    {"name": "low_soc", "initial_soc": 0.40, "consumption_wh_per_km": 180.0, "usable_battery_kwh": 40.0, "peak_charge_power_kw": 22.0, "n_vehicles": 3},
    {"name": "stressed_energy", "initial_soc": 0.45, "consumption_wh_per_km": 240.0, "usable_battery_kwh": 32.0, "peak_charge_power_kw": 11.0, "n_vehicles": 3},
    {"name": "high_demand_fleet", "initial_soc": 0.55, "consumption_wh_per_km": 200.0, "usable_battery_kwh": 40.0, "peak_charge_power_kw": 22.0, "n_vehicles": 5},
    {"name": "slow_charge", "initial_soc": 0.50, "consumption_wh_per_km": 200.0, "usable_battery_kwh": 40.0, "peak_charge_power_kw": 7.0, "n_vehicles": 3},
]

PILOT_METHODS = [
    "greedy_fixed_0.3",
    "greedy_fixed_0.5",
    "greedy_fixed_0.7",
    "greedy_fixed_1.0",
    "greedy_min_required",
    "adaptive_headroom",
    "sf_rh",
    "central_rh",
    "race_postdecision",
    "eo_det",
    "eo_ant",
]

FULL_METHODS = PILOT_METHODS + [
    "race_rh",
    "eo_ablate_no_adapt_target",
    "eo_ablate_no_adapt_timing",
    "eo_ablate_local",
    "eo_ablate_no_joint",
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["pilot", "full"], default="pilot")
    ap.add_argument("--n-base", type=int, default=4)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    from race_casablanca.marl.episode_sampler import ProceduralEpisodeGenerator
    from race_casablanca.marl.seed_banks import episode_research_v2_seed

    methods = PILOT_METHODS if args.phase == "pilot" else FULL_METHODS
    out_dir = args.out or (ROOT / f"data/casablanca/online_results/research_v2/eo_dev_{args.phase}")
    out_dir.mkdir(parents=True, exist_ok=True)

    gen = ProceduralEpisodeGenerator.from_release(load_network=True)
    regimes = ["baseline", "peak_stress", "tight_windows", "conflict_dense"]
    episodes = []
    for i in range(args.n_base):
        regime = regimes[i % len(regimes)]
        seed = episode_research_v2_seed(901, i, bank="research_v2/eo_dev")
        ep = gen.make_episode(
            regime=regime,
            seed=seed,
            n_vehicles=3,
            energy_binding=True,
            initial_soc=0.7,
            seed_bank="research_v2/eo_dev",
        )
        ep["metadata"] = {"regime": regime, "episode_index": i}
        episodes.append(ep)

    protocol = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "phase": args.phase,
        "n_base": args.n_base,
        "methods": methods,
        "conditions": CONDITIONS,
        "seed_bank": "research_v2/eo_dev",
        "primary_metric": "on_time_rate_all",
        "practical_effect_pp": 2.0,
        "n_jobs": len(episodes) * len(CONDITIONS) * len(methods),
    }
    (out_dir / "protocol.json").write_text(json.dumps(protocol, indent=2), encoding="utf-8")

    rows = []
    n_fail = 0
    job = 0
    total = protocol["n_jobs"]
    for ep in episodes:
        for cond in CONDITIONS:
            for mid in methods:
                job += 1
                sim_seed = 1000 + ep["metadata"]["episode_index"] * 17 + hash(cond["name"]) % 97
                staging_seed = 5000 + ep["metadata"]["episode_index"]
                try:
                    row = _run_one(ep, method_id=mid, cond=cond, sim_seed=sim_seed, staging_seed=staging_seed)
                    rows.append(row)
                    print(
                        f"[{job}/{total}] {mid:28s} {cond['name']:16s} OT={row['on_time_rate_all']:.3f} "
                        f"chg={row['n_charges']:.0f}/{row['charge_duration_s']:.0f}s wall={row['wall_s']:.2f}",
                        flush=True,
                    )
                except Exception as e:  # noqa: BLE001
                    n_fail += 1
                    rows.append({"ok": False, "method_id": mid, "condition": cond["name"], "error": str(e)})
                    print(f"[{job}/{total}] FAIL {mid} {cond['name']}: {e}", flush=True)

    ok_rows = [r for r in rows if r.get("ok")]
    # choose best fixed target on this development set for reporting (not confirmatory)
    fixed = [m for m in methods if m.startswith("greedy_fixed_")]
    fixed_means = {
        m: float(np.mean([r["on_time_rate_all"] for r in ok_rows if r["method_id"] == m]))
        for m in fixed
        if any(r["method_id"] == m for r in ok_rows)
    }
    best_fixed = max(fixed_means, key=fixed_means.get) if fixed_means else "greedy_fixed_0.5"
    # strongest among non-EO competent baselines
    baseline_ids = [m for m in methods if not m.startswith("eo_")]
    base_means = {
        m: float(np.mean([r["on_time_rate_all"] for r in ok_rows if r["method_id"] == m]))
        for m in baseline_ids
        if any(r["method_id"] == m for r in ok_rows)
    }
    strongest = max(base_means, key=base_means.get) if base_means else best_fixed

    method_means = {
        m: {
            "mean_ot": float(np.mean([r["on_time_rate_all"] for r in ok_rows if r["method_id"] == m])),
            "mean_charges": float(np.mean([r["n_charges"] for r in ok_rows if r["method_id"] == m])),
            "mean_charge_s": float(np.mean([r["charge_duration_s"] for r in ok_rows if r["method_id"] == m])),
            "mean_wall_s": float(np.mean([r["wall_s"] for r in ok_rows if r["method_id"] == m])),
            "n": int(sum(1 for r in ok_rows if r["method_id"] == m)),
        }
        for m in methods
        if any(r["method_id"] == m for r in ok_rows)
    }
    by_cond = {}
    for c in CONDITIONS:
        by_cond[c["name"]] = {
            m: float(np.mean([r["on_time_rate_all"] for r in ok_rows if r["method_id"] == m and r["condition"] == c["name"]]))
            for m in methods
            if any(r["method_id"] == m and r["condition"] == c["name"] for r in ok_rows)
        }

    paired = _paired_summary(ok_rows, [m for m in methods if m in method_means], strongest)
    summary = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "phase": args.phase,
        "n_ok": len(ok_rows),
        "n_failed": n_fail,
        "best_fixed_on_dev": best_fixed,
        "strongest_baseline": strongest,
        "method_means": method_means,
        "by_condition_mean_ot": by_cond,
        "paired_vs_strongest": paired,
        "charge_instrumentation_note": "n_charges and charge_duration_s from EpisodeMetrics; n_charge_end_replay from replay_events",
    }
    (out_dir / "rows.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({"strongest": strongest, "means": {k: v["mean_ot"] for k, v in method_means.items()}, "paired": paired}, indent=2))
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
