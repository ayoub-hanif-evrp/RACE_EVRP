#!/usr/bin/env python3
"""Stage-02 development pilot: paired A/B/C/D/E/I on causal-staged episodes.

Uses research_v2/dev seed namespace only. Never touches confirmatory or locked_final.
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


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _stable_u32(*parts: Any) -> int:
    h = hashlib.sha256()
    for p in parts:
        h.update(str(p).encode("utf-8"))
        h.update(b"\0")
    return int.from_bytes(h.digest()[:4], "big")


def _dev_seed(master: int, regime: str, ep: int, bank: str = "research_v2/dev") -> int:
    from race_casablanca.marl.seed_banks import episode_research_v2_seed

    # Distinct index per (regime, ep) so seeds do not collide across regimes.
    idx = _stable_u32("idx", master, regime, ep) % 50000 + ep * 4
    return episode_research_v2_seed(master, idx, bank=bank)


def _run_policy(
    episode: dict,
    *,
    method_id: str,
    policy,
    soc: float,
    delay_s: float,
    seed: int,
    spread: bool,
) -> dict[str, Any]:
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
    t0 = time.perf_counter()
    m = sim.run().to_dict()
    wall = time.perf_counter() - t0
    return {
        "method_id": method_id,
        "on_time_rate_all": float(m["on_time_rate_all"]),
        "n_served": float(m["n_served"]),
        "n_released": float(m.get("n_released", m.get("n_requests", 0)) or 0),
        "n_bid_messages": float(getattr(sim, "n_bid_messages", 0) or 0),
        "n_bid_bytes": float(getattr(sim, "n_bid_bytes", 0) or 0),
        "wall_s": float(wall),
        "n_decisions": float(getattr(sim, "n_decisions", 0) or 0),
    }


def _make_policy(method_id: str, c_budget_bytes: float | None = None, n_recipients: int = 2):
    from race_casablanca.policies import DECRulePolicy, RaceCooperativePolicy

    if method_id == "v2_A_no_comm":
        return RaceCooperativePolicy(comm_mode="none", enable_readiness_charge=True, rng_seed=7)
    if method_id == "v2_B_full_comm":
        return RaceCooperativePolicy(comm_mode="full", enable_readiness_charge=True, rng_seed=7)
    if method_id == "v2_C_random_matched":
        # DC-01: byte-matched random control. The v1 zero-budget construction produced a
        # silent zero-send policy (stage02_dev_pilot_v1), so a missing budget is refused.
        if c_budget_bytes is None:
            raise ValueError("v2_C_random_matched requires a validation-calibrated byte budget (DC-01)")
        return RaceCooperativePolicy(
            comm_mode="random_matched_bytes",
            matched_byte_budget=float(c_budget_bytes),
            matched_n_recipients=int(n_recipients),
            enable_readiness_charge=True,
            rng_seed=7,
        )
    if method_id == "v2_D_urgency_gate":
        return RaceCooperativePolicy(comm_mode="selective", enable_readiness_charge=True, rng_seed=7)
    if method_id == "v2_E_event":
        return RaceCooperativePolicy(
            comm_mode="event_triggered", enable_readiness_charge=True, rng_seed=7
        )
    if method_id == "v2_I_dec_rule":
        return DECRulePolicy(rng_seed=7)
    raise ValueError(method_id)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-id", default="stage02_dev_pilot_v1")
    p.add_argument("--master-seed", type=int, default=0)
    p.add_argument("--n-per-regime", type=int, default=12)
    p.add_argument("--n-vehicles", type=int, default=3)
    p.add_argument("--soc", type=float, default=0.35)
    p.add_argument(
        "--regimes",
        default="baseline,conflict_dense,peak_stress,tight_windows",
    )
    p.add_argument("--delays", default="0,30")
    p.add_argument(
        "--methods",
        default="v2_A_no_comm,v2_B_full_comm,v2_C_random_matched,v2_D_urgency_gate,v2_E_event,v2_I_dec_rule",
    )
    p.add_argument(
        "--split",
        default="research_v2/dev",
        choices=["research_v2/dev", "research_v2/val"],
        help="Seed bank. Calibration uses research_v2/val; comparisons use research_v2/dev.",
    )
    p.add_argument(
        "--c-budget-registry",
        default="",
        help="JSON from build_matched_budget.py (DC-01). Required when v2_C_random_matched is run.",
    )
    args = p.parse_args()

    budgets: dict[str, float] = {}
    if args.c_budget_registry:
        reg = json.loads(Path(args.c_budget_registry).read_text(encoding="utf-8"))
        budgets = {k: float(v["budget_bytes"]) for k, v in reg["entries"].items()}
    if "v2_C_random_matched" in [m.strip() for m in args.methods.split(",")] and not budgets:
        raise SystemExit("v2_C_random_matched needs --c-budget-registry (DC-01); refusing to run")

    from race_casablanca.marl.episode_sampler import ProceduralEpisodeGenerator

    out_dir = ROOT / "data/casablanca/online_results/research_v2" / args.run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    regimes = [r.strip() for r in args.regimes.split(",") if r.strip()]
    delays = [float(x) for x in args.delays.split(",") if x.strip()]
    methods = [m.strip() for m in args.methods.split(",") if m.strip()]

    print(f"Loading network for run_id={args.run_id} ...", flush=True)
    gen = ProceduralEpisodeGenerator.from_release(load_network=True)
    rows: list[dict[str, Any]] = []
    t_all = time.perf_counter()
    planned = len(regimes) * int(args.n_per_regime) * len(delays) * len(methods)
    done = 0
    failures: list[dict[str, Any]] = []

    for regime in regimes:
        for ep in range(int(args.n_per_regime)):
            seed = _dev_seed(args.master_seed, regime, ep, bank=args.split)
            episode = gen.make_episode(
                regime=regime,
                seed=seed,
                n_vehicles=int(args.n_vehicles),
                master_seed=args.master_seed,
                episode_index=ep,
                energy_binding=False,
                seed_bank=args.split,
            )
            # Force causal staging flag; never legacy request snaps in research_v2.
            spread = regime == "conflict_dense"
            episode["spread_vehicles"] = spread
            for delay_s in delays:
                for method_id in methods:
                    job = {
                        "regime": regime,
                        "episode_index": ep,
                        "scenario_id": episode["scenario_id"],
                        "seed": seed,
                        "delay_s": delay_s,
                        "method_id": method_id,
                        "n_vehicles": int(args.n_vehicles),
                        "soc": float(args.soc),
                        "split": args.split,
                    }
                    try:
                        c_budget = budgets.get(f"{regime}|{int(delay_s)}")
                        pol = _make_policy(
                            method_id,
                            c_budget_bytes=c_budget,
                            n_recipients=int(args.n_vehicles) - 1,
                        )
                        job["c_budget_bytes"] = c_budget if method_id == "v2_C_random_matched" else None
                        metrics = _run_policy(
                            episode,
                            method_id=method_id,
                            policy=pol,
                            soc=float(args.soc),
                            delay_s=delay_s,
                            seed=seed + _stable_u32(method_id, delay_s) % 997,
                            spread=spread,
                        )
                        row = {**job, **metrics, "ok": True, "error": None}
                    except Exception as exc:  # noqa: BLE001 — capture per-job failures
                        row = {
                            **job,
                            "ok": False,
                            "error": f"{type(exc).__name__}: {exc}",
                            "on_time_rate_all": None,
                            "n_bid_bytes": None,
                        }
                        failures.append(row)
                    rows.append(row)
                    done += 1
                    if done % 10 == 0 or done == planned:
                        print(f"  progress {done}/{planned}", flush=True)

    summary: dict[str, Any] = {
        "run_id": args.run_id,
        "split": args.split,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "n_planned": planned,
        "n_completed": sum(1 for r in rows if r.get("ok")),
        "n_failed": len(failures),
        "wall_s": time.perf_counter() - t_all,
        "methods": methods,
        "regimes": regimes,
        "delays": delays,
        "n_per_regime": int(args.n_per_regime),
        "by_method": {},
    }
    for mid in methods:
        sub = [r for r in rows if r.get("method_id") == mid and r.get("ok")]
        if not sub:
            summary["by_method"][mid] = {"n": 0}
            continue
        ots = [float(r["on_time_rate_all"]) for r in sub]
        bys = [float(r["n_bid_bytes"]) for r in sub]
        summary["by_method"][mid] = {
            "n": len(sub),
            "mean_ot": sum(ots) / len(ots),
            "mean_bytes": sum(bys) / len(bys),
        }

    # Paired contrasts vs A and B on matching keys
    def key(r: dict) -> tuple:
        return (r["regime"], r["episode_index"], r["delay_s"])

    by = {}
    for r in rows:
        if not r.get("ok"):
            continue
        by.setdefault(key(r), {})[r["method_id"]] = r
    contrasts = []
    for k, d in by.items():
        if "v2_A_no_comm" in d and "v2_I_dec_rule" in d:
            contrasts.append(
                {
                    "key": list(k),
                    "I_minus_A_ot": float(d["v2_I_dec_rule"]["on_time_rate_all"])
                    - float(d["v2_A_no_comm"]["on_time_rate_all"]),
                    "I_bytes": float(d["v2_I_dec_rule"]["n_bid_bytes"]),
                    "B_bytes": float(d["v2_B_full_comm"]["n_bid_bytes"]) if "v2_B_full_comm" in d else None,
                    "I_minus_B_ot": (
                        float(d["v2_I_dec_rule"]["on_time_rate_all"])
                        - float(d["v2_B_full_comm"]["on_time_rate_all"])
                        if "v2_B_full_comm" in d
                        else None
                    ),
                    "B_minus_A_ot": (
                        float(d["v2_B_full_comm"]["on_time_rate_all"])
                        - float(d["v2_A_no_comm"]["on_time_rate_all"])
                        if "v2_B_full_comm" in d
                        else None
                    ),
                }
            )
    if contrasts:
        summary["paired"] = {
            "n": len(contrasts),
            "mean_I_minus_A_ot": sum(c["I_minus_A_ot"] for c in contrasts) / len(contrasts),
            "mean_I_minus_B_ot": sum(
                c["I_minus_B_ot"] for c in contrasts if c["I_minus_B_ot"] is not None
            )
            / max(1, sum(1 for c in contrasts if c["I_minus_B_ot"] is not None)),
            "mean_B_minus_A_ot": sum(
                c["B_minus_A_ot"] for c in contrasts if c["B_minus_A_ot"] is not None
            )
            / max(1, sum(1 for c in contrasts if c["B_minus_A_ot"] is not None)),
            "mean_I_bytes": sum(c["I_bytes"] for c in contrasts) / len(contrasts),
            "mean_B_bytes": sum(c["B_bytes"] for c in contrasts if c["B_bytes"] is not None)
            / max(1, sum(1 for c in contrasts if c["B_bytes"] is not None)),
        }

    rows_path = out_dir / "rows.json"
    sum_path = out_dir / "summary.json"
    payload = json.dumps(rows, indent=2, allow_nan=False).encode("utf-8")
    rows_path.write_bytes(payload)
    summary["rows_sha256"] = _sha256_bytes(payload)
    sum_path.write_text(json.dumps(summary, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, allow_nan=False))
    print(f"Wrote {rows_path}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
