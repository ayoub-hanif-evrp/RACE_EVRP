#!/usr/bin/env python3
"""RACE-CARL counterfactual headroom experiment (first gate)."""

from __future__ import annotations

import argparse
import json
import time
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def _run_probe_episode(episode: dict, *, sim_seed: int, staging_seed: int, cfg) -> dict:
    from race_casablanca.marl.carl_headroom import HeadroomProbePolicy
    from race_casablanca.marl.staging import stage_vehicles_causal
    from race_casablanca.sim.environment import OnlineSimulator, SimConfig
    from race_casablanca.sim.types import RequestStatus

    policy = HeadroomProbePolicy(config=cfg)
    reqs = deepcopy(episode["requests"])
    for r in reqs:
        r.status = RequestStatus.UNRELEASED
        r.owner = None
    fleet = dict(episode["fleet"])
    fleet["initial_soc"] = float(fleet.get("initial_soc", 0.7))
    sim = OnlineSimulator(
        scenario_id=f"{episode['scenario_id']}/probe",
        graph=episode["graph"],
        model=episode["model"],
        requests=reqs,
        fleet=fleet,
        depot_node=episode["depot_node"],
        shift_start_s=episode["shift_start_s"],
        shift_end_s=episode["shift_end_s"],
        config=SimConfig(
            info_mode="full",
            seed=sim_seed,
            packet_loss_seed=sim_seed,
            initial_soc=float(fleet["initial_soc"]),
            n_vehicles=int(fleet.get("n_vehicles", 3)),
            message_delay_s=0.0,
            packet_loss_p=0.0,
            decision_on_release=True,
            day=str(episode.get("day", "Monday")),
        ),
        policy=policy,
    )
    stage_vehicles_causal(sim, staging_seed=staging_seed, mode="all_depot")
    t0 = time.perf_counter()
    m = sim.run().to_dict()
    return {
        "ok": True,
        "phase": "probe",
        "scenario_id": episode["scenario_id"],
        "regime": episode["metadata"]["regime"],
        "episode_index": episode["metadata"]["episode_index"],
        "on_time_rate_all": float(m["on_time_rate_all"]),
        "n_on_time": float(m.get("n_on_time", 0) or 0),
        "n_served": float(m["n_served"]),
        "n_probes": int(policy.n_probes),
        "n_records": len(policy.records),
        "records": policy.records,
        "wall_s": float(time.perf_counter() - t0),
    }


def _improved_policy(cfg):
    """One-step counterfactual-improved policy (selection futures only)."""
    from race_casablanca.marl.carl_headroom import (
        HeadroomConfig,
        enumerate_deviations,
        mean_score,
        _apply_deviation,
        _incumbent_policy,
    )
    from race_casablanca.demand.synthetic_futures import SyntheticFutureModel
    from race_casablanca.sim.policy_api import ActionInterface, FullInfoObservation, RestrictedObservation
    from dataclasses import dataclass, field

    @dataclass
    class OneStepImprovedPolicy:
        config: HeadroomConfig = field(default_factory=lambda: cfg)
        name: str = "carl_onestep_improved"
        n_overrides: int = 0
        _model: object | None = None

        def _futures(self, sim):
            if self._model is None:
                self._model = SyntheticFutureModel.from_training()
            rng = np.random.default_rng(self.config.seed + int(sim.now_s) // 60)
            return [
                self._model.sample_continuation(
                    rng,
                    now_s=float(sim.now_s),
                    shift_end_s=float(sim.shift_end_s),
                    n_requests=self.config.n_synthetic,
                    prefix=f"imp{k}",
                )
                for k in range(self.config.n_select_futures)
            ]

        def on_decision(self, obs, actions, reason):
            if not isinstance(obs, FullInfoObservation):
                return
            if reason == "message":
                return
            sim = actions._sim
            futures = self._futures(sim)
            base = mean_score(sim, None, futures, self.config)
            best = None
            best_delta = 0.0
            for d in enumerate_deviations(sim, self.config):
                sc = mean_score(sim, d, futures, self.config)
                if sc["ok"] <= 0:
                    continue
                delta = sc["on_time"] - base["on_time"]
                if delta > best_delta + 1e-9:
                    best_delta = delta
                    best = d
            # Apply only if meaningful (~0.25 pickup on horizon score)
            if best is not None and best_delta >= 0.25:
                if best.kind == 'defer_charge':
                    from race_casablanca.policies.greedy import GreedyInsertionPolicy
                    from race_casablanca.policies.charging_controller import ChargingController
                    GreedyInsertionPolicy(charging=ChargingController(mode='none')).on_decision(obs, actions, reason)
                    self.n_overrides += 1
                    return
                if _apply_deviation(sim, best):
                    self.n_overrides += 1
            _incumbent_policy(self.config.incumbent_target_soc).on_decision(obs, actions, reason)

    return OneStepImprovedPolicy()


def _run_compare_episode(episode: dict, *, method: str, sim_seed: int, staging_seed: int, cfg) -> dict:
    from race_casablanca.marl.carl_headroom import _incumbent_policy
    from race_casablanca.marl.staging import stage_vehicles_causal
    from race_casablanca.sim.environment import OnlineSimulator, SimConfig
    from race_casablanca.sim.types import RequestStatus

    if method == "greedy_incumbent":
        policy = _incumbent_policy(cfg.incumbent_target_soc)
    elif method == "onestep_improved":
        policy = _improved_policy(cfg)
    else:
        raise ValueError(method)
    reqs = deepcopy(episode["requests"])
    for r in reqs:
        r.status = RequestStatus.UNRELEASED
        r.owner = None
    fleet = dict(episode["fleet"])
    fleet["initial_soc"] = float(fleet.get("initial_soc", 0.7))
    # energy stress subset
    if episode["metadata"].get("energy_stress"):
        fleet["initial_soc"] = 0.45
        fleet["consumption_wh_per_km"] = 240.0
        fleet["usable_battery_kwh"] = 32.0
        fleet["peak_charge_power_kw"] = 11.0
        curve = dict(fleet.get("charging_curve") or {})
        curve["peak_power_kw"] = 11.0
        fleet["charging_curve"] = curve
    sim = OnlineSimulator(
        scenario_id=f"{episode['scenario_id']}/{method}",
        graph=episode["graph"],
        model=episode["model"],
        requests=reqs,
        fleet=fleet,
        depot_node=episode["depot_node"],
        shift_start_s=episode["shift_start_s"],
        shift_end_s=episode["shift_end_s"],
        config=SimConfig(
            info_mode="full",
            seed=sim_seed,
            packet_loss_seed=sim_seed,
            initial_soc=float(fleet["initial_soc"]),
            n_vehicles=int(fleet.get("n_vehicles", 3)),
            message_delay_s=0.0,
            packet_loss_p=0.0,
            decision_on_release=True,
            day=str(episode.get("day", "Monday")),
        ),
        policy=policy,
    )
    stage_vehicles_causal(sim, staging_seed=staging_seed, mode="all_depot")
    t0 = time.perf_counter()
    m = sim.run().to_dict()
    return {
        "ok": True,
        "phase": "episode_compare",
        "method_id": method,
        "scenario_id": episode["scenario_id"],
        "regime": episode["metadata"]["regime"],
        "episode_index": episode["metadata"]["episode_index"],
        "energy_stress": bool(episode["metadata"].get("energy_stress")),
        "on_time_rate_all": float(m["on_time_rate_all"]),
        "n_on_time": float(m.get("n_on_time", 0) or 0),
        "n_served": float(m["n_served"]),
        "n_charges": float(m.get("n_charges", 0) or 0),
        "n_overrides": int(getattr(policy, "n_overrides", 0) or 0),
        "wall_s": float(time.perf_counter() - t0),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-probe", type=int, default=8)
    ap.add_argument("--n-compare", type=int, default=12)
    ap.add_argument("--out", type=Path, default=ROOT / "data/casablanca/online_results/research_v2/carl_headroom_v1")
    args = ap.parse_args()

    from race_casablanca.marl.carl_headroom import HeadroomConfig
    from race_casablanca.marl.episode_sampler import ProceduralEpisodeGenerator
    from race_casablanca.marl.seed_banks import episode_train_seed, curriculum_regime

    cfg = HeadroomConfig(
        incumbent_target_soc=0.30,
        horizon_s=1800.0,
        n_select_futures=2,
        n_eval_futures=3,
        n_synthetic=3,
        probe_every_s=600.0,
        enable_pairs=True,
        seed=17,
    )
    gen = ProceduralEpisodeGenerator.from_release(load_network=True)
    out = args.out
    out.mkdir(parents=True, exist_ok=True)

    # --- Probe phase ---
    probe_rows = []
    all_records = []
    for i in range(args.n_probe):
        regime = curriculum_regime(i)
        seed = episode_train_seed(8801, i)
        ep = gen.make_episode(regime=regime, seed=seed, n_vehicles=3, energy_binding=(i % 2 == 1), initial_soc=0.55 if i % 2 == 1 else 0.8, seed_bank="train")
        ep["metadata"] = {"regime": regime, "episode_index": i, "energy_stress": i % 2 == 1}
        row = _run_probe_episode(ep, sim_seed=100 + i, staging_seed=200 + i, cfg=cfg)
        recs = row.pop("records")
        for r in recs:
            r["scenario_id"] = row["scenario_id"]
            r["episode_index"] = i
            r["regime"] = regime
            r["energy_stress"] = ep["metadata"]["energy_stress"]
        all_records.extend(recs)
        probe_rows.append(row)
        n_ben = sum(1 for r in recs if r["beneficial_eval"])
        print(f"[probe {i+1}/{args.n_probe}] {regime} records={len(recs)} beneficial={n_ben} OT={row['on_time_rate_all']:.3f} wall={row['wall_s']:.1f}", flush=True)

    # --- Episode compare phase ---
    compare_rows = []
    for i in range(args.n_compare):
        regime = curriculum_regime(i)
        seed = episode_train_seed(8801, 100 + i)
        stress = i % 3 == 2
        ep = gen.make_episode(
            regime=regime,
            seed=seed,
            n_vehicles=3,
            energy_binding=stress,
            initial_soc=0.45 if stress else 0.75,
            seed_bank="train",
        )
        ep["metadata"] = {"regime": regime, "episode_index": i, "energy_stress": stress}
        for method in ("greedy_incumbent", "onestep_improved"):
            row = _run_compare_episode(ep, method=method, sim_seed=300 + i, staging_seed=400 + i, cfg=cfg)
            compare_rows.append(row)
            print(f"[compare {i+1}/{args.n_compare}] {method:18s} stress={stress} OT={row['on_time_rate_all']:.3f} ov={row['n_overrides']} wall={row['wall_s']:.1f}", flush=True)

    # Summaries
    recs = all_records
    n_rec = len(recs)
    n_ben = sum(1 for r in recs if r["beneficial_eval"])
    by_fam = {}
    for fam in ("assignment", "charge", "pair"):
        fr = [r for r in recs if r["family"] == fam]
        by_fam[fam] = {
            "n": len(fr),
            "n_beneficial": sum(1 for r in fr if r["beneficial_eval"]),
            "mean_delta_eval": float(np.mean([r["delta_on_time_eval"] for r in fr])) if fr else 0.0,
            "p90_delta_eval": float(np.quantile([r["delta_on_time_eval"] for r in fr], 0.9)) if fr else 0.0,
            "mean_delta_when_beneficial": float(np.mean([r["delta_on_time_eval"] for r in fr if r["beneficial_eval"]])) if any(r["beneficial_eval"] for r in fr) else 0.0,
        }

    # paired episode compare by base scenario
    by = {}
    for r in compare_rows:
        by.setdefault(r["scenario_id"], {})[r["method_id"]] = r
    diffs = []
    wins = ties = losses = 0
    for sid, mm in by.items():
        if "greedy_incumbent" not in mm or "onestep_improved" not in mm:
            continue
        d = mm["onestep_improved"]["on_time_rate_all"] - mm["greedy_incumbent"]["on_time_rate_all"]
        diffs.append(d)
        if d > 1e-12:
            wins += 1
        elif d < -1e-12:
            losses += 1
        else:
            ties += 1
    arr = np.asarray(diffs, dtype=float) if diffs else np.zeros(1)
    rng = np.random.default_rng(0)
    boots = [float(arr[rng.integers(0, len(arr), len(arr))].mean()) for _ in range(2000)] if len(arr) else [0.0]

    headroom_supported = bool(n_ben >= max(3, int(0.05 * max(1, n_rec))) and (float(arr.mean()) >= 0.005 or by_fam.get("pair", {}).get("n_beneficial", 0) + by_fam.get("charge", {}).get("n_beneficial", 0) + by_fam.get("assignment", {}).get("n_beneficial", 0) >= 3))

    summary = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "incumbent": "greedy_fixed_0.30",
        "n_probe_episodes": args.n_probe,
        "n_compare_episodes": args.n_compare,
        "n_decision_records": n_rec,
        "n_beneficial_eval": n_ben,
        "frac_beneficial_eval": float(n_ben / max(1, n_rec)),
        "by_family": by_fam,
        "episode_compare": {
            "n_pairs": len(diffs),
            "mean_delta_ot": float(arr.mean()),
            "ci95": [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))],
            "wins": wins,
            "ties": ties,
            "losses": losses,
            "mean_overrides": float(np.mean([r["n_overrides"] for r in compare_rows if r["method_id"] == "onestep_improved"])),
        },
        "decision": "HEADROOM_SUPPORTED" if headroom_supported else "NO_MEANINGFUL_HEADROOM",
        "notes": "Beneficial if held-out-eval delta_on_time > 0.05 pickups on truncated horizon. Episode compare uses selection-only one-step improvement.",
    }
    (out / "probe_rows.json").write_text(json.dumps(probe_rows, indent=2), encoding="utf-8")
    (out / "decision_records.json").write_text(json.dumps(recs, indent=2), encoding="utf-8")
    (out / "compare_rows.json").write_text(json.dumps(compare_rows, indent=2), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
