#!/usr/bin/env python3
"""Exploratory dev-bank diagnostics (NOT confirmatory; not used for any gate decision).

exp mechanism : A / B / I / I_nosend (same DEC rule with sending disabled -> placebo)
exp staging   : native A vs B on conflict_dense with legacy request-snap staging vs causal staging

Uses the research_v2/dev seed bank only.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load_pilot():
    spec = importlib.util.spec_from_file_location("eval_dev_pilot", ROOT / "scripts/research_v2/eval_dev_pilot.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _legacy_stage(sim, staging_seed=0, mode="depot_neighbors"):
    snaps = [int(r.snap_node) for r in sim.requests.values() if r.snap_node is not None]
    for i, vid in enumerate(sim.vehicles.keys()):
        v = sim.vehicles[vid]
        v.node = int(snaps[i % len(snaps)])
        v.ready_s = float(sim.now_s)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", choices=["mechanism", "staging"], required=True)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--master-seed", type=int, default=2)
    ap.add_argument("--n-per-regime", type=int, default=6)
    args = ap.parse_args()

    pilot = _load_pilot()
    import race_casablanca.marl.staging as staging
    from race_casablanca.marl.episode_sampler import ProceduralEpisodeGenerator
    from race_casablanca.policies import DECRuleConfig, DECRulePolicy

    causal = staging.stage_vehicles_causal
    out_dir = ROOT / "data/casablanca/online_results/research_v2" / args.run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    gen = ProceduralEpisodeGenerator.from_release(load_network=True)
    rows = []
    t0 = time.perf_counter()

    if args.exp == "mechanism":
        regimes = ["baseline", "conflict_dense", "peak_stress", "tight_windows"]
        delays = [0.0, 30.0]
        variants = ["v2_A_no_comm", "v2_B_full_comm", "v2_I_dec_rule", "v2_I_nosend_placebo"]
    else:
        regimes = ["conflict_dense"]
        delays = [0.0]
        variants = ["A_causal", "B_causal", "A_legacy", "B_legacy"]

    for regime in regimes:
        for ep in range(args.n_per_regime):
            seed = pilot._dev_seed(args.master_seed, regime, ep)
            episode = gen.make_episode(
                regime=regime, seed=seed, n_vehicles=3, master_seed=args.master_seed,
                episode_index=ep, energy_binding=False, seed_bank="research_v2/dev",
            )
            spread = regime == "conflict_dense"
            for d in delays:
                for v in variants:
                    if args.exp == "mechanism":
                        pol = (
                            DECRulePolicy(DECRuleConfig(max_local_sends_per_task=0), rng_seed=7)
                            if v == "v2_I_nosend_placebo"
                            else pilot._make_policy(v)
                        )
                        staging.stage_vehicles_causal = causal
                        sp = spread
                    else:
                        base = "v2_A_no_comm" if v.startswith("A_") else "v2_B_full_comm"
                        pol = pilot._make_policy(base)
                        staging.stage_vehicles_causal = _legacy_stage if v.endswith("legacy") else causal
                        sp = True
                    try:
                        staging_mode = "depot_neighbors" if sp else "all_depot"
                        staging_seed = (
                            0
                            if staging_mode == "all_depot"
                            else pilot._stable_u32("staging", "research_v2/dev", episode["scenario_id"], staging_mode, 0)
                        )
                        sim_seed = pilot._stable_u32("sim", seed, d, 0.0)
                        m = pilot._run_policy(
                            episode, method_id=v, policy=pol, soc=0.35, delay_s=d,
                            scenario_seed=seed, staging_seed=staging_seed, sim_seed=sim_seed,
                            spread=sp, bank="research_v2/dev",
                        )
                        rows.append({"regime": regime, "episode_index": ep, "seed": seed, "delay_s": d,
                                     "method_id": v, "ok": True, **{k: m[k] for k in ("on_time_rate_all", "n_bid_bytes", "n_served")}})
                    except Exception as exc:  # noqa: BLE001
                        rows.append({"regime": regime, "episode_index": ep, "seed": seed, "delay_s": d,
                                     "method_id": v, "ok": False, "error": f"{type(exc).__name__}: {exc}"})
            print(f"{regime} ep{ep} done, rows={len(rows)}", flush=True)
    staging.stage_vehicles_causal = causal
    (out_dir / "rows.json").write_text(json.dumps(rows, indent=2, allow_nan=False), encoding="utf-8")
    (out_dir / "meta.json").write_text(json.dumps({
        "exp": args.exp, "split": "research_v2/dev", "status": "EXPLORATORY", "master_seed": args.master_seed,
        "n_per_regime": args.n_per_regime, "wall_s": time.perf_counter() - t0,
        "n_rows": len(rows), "n_failed": sum(1 for r in rows if not r["ok"]),
    }, indent=2), encoding="utf-8")
    print("DONE", out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
