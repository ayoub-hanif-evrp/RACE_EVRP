#!/usr/bin/env python3
"""Train and evaluate RACE-CARL (offline residual + online fallback)."""

from __future__ import annotations

import argparse
import json
import time
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]


def _make_episode(gen, i: int, *, stress: bool = False):
    from race_casablanca.marl.seed_banks import curriculum_regime, episode_train_seed

    regime = curriculum_regime(i)
    seed = episode_train_seed(9901, i)
    ep = gen.make_episode(
        regime=regime,
        seed=seed,
        n_vehicles=3,
        energy_binding=stress,
        initial_soc=0.45 if stress else 0.75,
        seed_bank="train",
    )
    ep["metadata"] = {"regime": regime, "episode_index": i, "energy_stress": stress}
    return ep


def _build_sim(episode, policy, sim_seed: int, staging_seed: int):
    from race_casablanca.marl.staging import stage_vehicles_causal
    from race_casablanca.sim.environment import OnlineSimulator, SimConfig
    from race_casablanca.sim.types import RequestStatus

    reqs = deepcopy(episode["requests"])
    for r in reqs:
        r.status = RequestStatus.UNRELEASED
        r.owner = None
    fleet = dict(episode["fleet"])
    if episode["metadata"].get("energy_stress"):
        fleet["initial_soc"] = 0.45
        fleet["consumption_wh_per_km"] = 240.0
        fleet["usable_battery_kwh"] = 32.0
        fleet["peak_charge_power_kw"] = 11.0
        curve = dict(fleet.get("charging_curve") or {})
        curve["peak_power_kw"] = 11.0
        fleet["charging_curve"] = curve
    else:
        fleet["initial_soc"] = float(fleet.get("initial_soc", 0.75))
    sim = OnlineSimulator(
        scenario_id=f"{episode['scenario_id']}/{getattr(policy,'name','pol')}",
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
    return sim


class LabelCollectorPolicy:
    """Run incumbent while collecting counterfactual labels at intervals."""

    def __init__(self, cfg):
        from race_casablanca.marl.carl_headroom import HeadroomConfig, _incumbent_policy

        self.cfg = cfg
        self.hcfg = HeadroomConfig(
            incumbent_target_soc=0.3,
            horizon_s=1500.0,
            n_synthetic=2,
            probe_every_s=900.0,
            max_claim_alts=5,
            max_charge_alts=3,
            max_pair_alts=3,
            seed=cfg.get("seed", 0),
        )
        self.examples = []
        self._last = -1e18
        self.name = "label_collector"
        self._inc = _incumbent_policy(0.3)

    def on_decision(self, obs, actions, reason):
        from race_casablanca.sim.policy_api import FullInfoObservation
        from race_casablanca.marl.carl import generate_counterfactual_labels

        if not isinstance(obs, FullInfoObservation):
            return
        sim = actions._sim
        if reason != "message" and (sim.now_s - self._last) >= self.hcfg.probe_every_s:
            self._last = float(sim.now_s)
            try:
                self.examples.extend(generate_counterfactual_labels(sim, self.hcfg, n_futures=2))
            except Exception:  # noqa: BLE001
                pass
        self._inc.on_decision(obs, actions, reason)


def collect_labels(gen, n_episodes: int, seed: int = 0):
    from race_casablanca.marl.carl import LabelExample

    all_ex = []
    for i in range(n_episodes):
        ep = _make_episode(gen, i, stress=(i % 3 == 2))
        pol = LabelCollectorPolicy({"seed": seed + i})
        sim = _build_sim(ep, pol, 1000 + i, 2000 + i)
        sim.run()
        all_ex.extend(pol.examples)
        print(f"[label {i+1}/{n_episodes}] examples+={len(pol.examples)} total={len(all_ex)}", flush=True)
    return all_ex


def eval_method(gen, method_id: str, net, n_episodes: int, seed: int, use_pairwise=True, use_fallback=True):
    from race_casablanca.marl.carl import RaceCARLConfig, RaceCARLPolicy
    from race_casablanca.marl.carl_headroom import _incumbent_policy
    from race_casablanca.policies.race_aeoc import AEOC_C
    from race_casablanca.policies.race_eo import EODeterministicPolicy

    rows = []
    for i in range(n_episodes):
        ep = _make_episode(gen, 500 + i, stress=(i % 3 == 2))
        if method_id == "greedy_0.3":
            policy = _incumbent_policy(0.3)
        elif method_id == "greedy_0.5":
            from race_casablanca.policies.greedy import GreedyInsertionPolicy
            from race_casablanca.policies.charging_controller import ChargingController

            policy = GreedyInsertionPolicy(charging=ChargingController(mode="charge_to_target", target_soc=0.5))
        elif method_id == "aeoc_C":
            policy = AEOC_C(incumbent_target_soc=0.3)
        elif method_id == "eo_det":
            policy = EODeterministicPolicy(time_budget_s=0.15)
        elif method_id == "carl":
            policy = RaceCARLPolicy(
                net=net,
                config=RaceCARLConfig(margin=0.15, use_pairwise=use_pairwise, use_fallback=use_fallback, seed=seed),
            )
        elif method_id == "carl_no_fallback":
            policy = RaceCARLPolicy(
                net=net,
                config=RaceCARLConfig(margin=0.05, use_pairwise=use_pairwise, use_fallback=False, seed=seed),
            )
        else:
            raise ValueError(method_id)
        sim = _build_sim(ep, policy, 3000 + i, 4000 + i)
        t0 = time.perf_counter()
        m = sim.run().to_dict()
        rows.append(
            {
                "ok": True,
                "method_id": method_id,
                "scenario_id": ep["scenario_id"],
                "regime": ep["metadata"]["regime"],
                "energy_stress": ep["metadata"]["energy_stress"],
                "episode_index": i,
                "on_time_rate_all": float(m["on_time_rate_all"]),
                "n_on_time": float(m.get("n_on_time", 0) or 0),
                "n_charges": float(m.get("n_charges", 0) or 0),
                "n_strandings": float(getattr(sim, "n_strandings", 0) or 0),
                "n_overrides": int(getattr(policy, "n_overrides", 0) or 0),
                "wall_s": float(time.perf_counter() - t0),
            }
        )
        print(
            f"[eval {method_id:16s} {i+1}/{n_episodes}] OT={rows[-1]['on_time_rate_all']:.3f} "
            f"ov={rows[-1]['n_overrides']} wall={rows[-1]['wall_s']:.1f}",
            flush=True,
        )
    return rows


def paired_vs_ref(rows, methods, ref="greedy_0.3"):
    by = {}
    for r in rows:
        by.setdefault(r["scenario_id"], {})[r["method_id"]] = r
    out = {}
    for m in methods:
        if m == ref:
            continue
        diffs, wins, ties, losses = [], 0, 0, 0
        for sid, mm in by.items():
            if ref not in mm or m not in mm:
                continue
            d = mm[m]["on_time_rate_all"] - mm[ref]["on_time_rate_all"]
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
        boots = [float(arr[rng.integers(0, len(arr), len(arr))].mean()) for _ in range(1500)]
        out[m] = {
            "n": len(arr),
            "mean_delta_ot": float(arr.mean()),
            "ci95": [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))],
            "wins": wins,
            "ties": ties,
            "losses": losses,
        }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-label", type=int, default=6)
    ap.add_argument("--n-eval", type=int, default=12)
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--out", type=Path, default=ROOT / "data/casablanca/online_results/research_v2/carl_dev_v1")
    args = ap.parse_args()

    from race_casablanca.marl.carl import train_residual_model
    from race_casablanca.marl.episode_sampler import ProceduralEpisodeGenerator

    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    gen = ProceduralEpisodeGenerator.from_release(load_network=True)

    # Phase A: collect + train (seed 0), then optional retrain on more labels as "RL-enhanced" bootstrap
    examples = collect_labels(gen, args.n_label, seed=0)
    # serialize light
    ex_dump = [
        {
            "x": e.x.tolist(),
            "x_b": None if e.x_b is None else e.x_b.tolist(),
            "target_A": e.target_A,
            "target_I": e.target_I,
            "kind": e.kind,
            "label": e.label,
        }
        for e in examples
    ]
    (out / "labels.json").write_text(json.dumps(ex_dump), encoding="utf-8")

    seed_rows = []
    seed_summaries = []
    for s in range(args.seeds):
        net, tr = train_residual_model(examples, epochs=100, seed=s)
        torch.save({"state_dict": net.state_dict(), "train": tr}, out / f"carl_seed{s}.pt")
        print(f"[train seed {s}] {tr}", flush=True)

        methods = ["greedy_0.3", "greedy_0.5", "carl", "carl_no_fallback"]
        if s == 0:
            methods.extend(["aeoc_C", "eo_det"])
        rows = []
        for mid in methods:
            rows.extend(eval_method(gen, mid, net, args.n_eval, seed=s))
        seed_rows.extend([{**r, "train_seed": s} for r in rows])
        means = {
            m: float(np.mean([r["on_time_rate_all"] for r in rows if r["method_id"] == m]))
            for m in methods
        }
        paired = paired_vs_ref(rows, methods)
        seed_summaries.append({"train_seed": s, "train": tr, "means": means, "paired_vs_greedy_0.3": paired})
        print(json.dumps({"seed": s, "means": means, "paired": paired}, indent=2), flush=True)

    # Aggregate across seeds for carl vs greedy on overlapping eval scenarios within each seed
    carl_deltas = []
    for ss in seed_summaries:
        p = ss["paired_vs_greedy_0.3"].get("carl")
        if p:
            carl_deltas.append(p["mean_delta_ot"])
    summary = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "n_label_episodes": args.n_label,
        "n_labels": len(examples),
        "n_eval_episodes_per_seed": args.n_eval,
        "n_train_seeds": args.seeds,
        "seed_summaries": seed_summaries,
        "carl_mean_delta_across_seeds": float(np.mean(carl_deltas)) if carl_deltas else None,
        "carl_delta_per_seed": carl_deltas,
        "decision": (
            "CARL_IMPROVES"
            if carl_deltas and float(np.mean(carl_deltas)) >= 0.02
            else (
                "CARL_MARGINAL"
                if carl_deltas and float(np.mean(carl_deltas)) > 0
                else "CARL_NOT_BETTER_THAN_GREEDY"
            )
        ),
        "recommended_method": None,
        "strandings_total": float(sum(r.get("n_strandings", 0) for r in seed_rows)),
    }
    # recommend
    if summary["decision"] == "CARL_IMPROVES":
        summary["recommended_method"] = "race_carl"
    else:
        summary["recommended_method"] = "greedy_fixed_0.3"

    (out / "rows.json").write_text(json.dumps(seed_rows, indent=2), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
