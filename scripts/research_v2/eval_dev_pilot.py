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
    scenario_seed: int,
    staging_seed: int,
    sim_seed: int,
    spread: bool,
    packet_loss_p: float = 0.0,
    bank: str = "research_v2/dev",
) -> dict[str, Any]:
    """Run one policy. Exogenous seeds must NOT depend on method_id (DC-C01)."""

    from race_casablanca.marl.staging import stage_vehicles_causal
    from race_casablanca.sim.environment import OnlineSimulator, SimConfig
    from race_casablanca.sim.types import RequestStatus

    reqs = deepcopy(episode["requests"])
    for r in reqs:
        r.status = RequestStatus.UNRELEASED
        r.owner = None
    fleet = dict(episode["fleet"])
    nv = int(fleet.get("n_vehicles", 3))
    info_mode = "full" if method_id == "v2_central_rh" else "restricted"
    periodic = method_id == "v2_periodic"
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
            info_mode=info_mode,
            seed=int(sim_seed),
            packet_loss_seed=int(sim_seed),
            initial_soc=float(fleet.get("initial_soc", soc)),
            n_vehicles=nv,
            message_delay_s=float(delay_s),
            packet_loss_p=float(packet_loss_p),
            periodic_state_broadcast=bool(periodic),
            decision_on_release=True,
            day=str(episode.get("day", "Monday")),
        ),
        policy=policy,
    )
    staging_mode = "depot_neighbors" if spread else "all_depot"
    stage_vehicles_causal(sim, staging_seed=int(staging_seed), mode=staging_mode)
    # Initial fleet hash for paired-run audits (node, SOC only; no method dependence).
    init_parts = []
    for vid in sorted(sim.vehicles):
        v = sim.vehicles[vid]
        init_parts.append(f"{vid}:{int(v.node)}:{float(v.battery_kwh):.6f}")
    init_fleet_hash = _sha256_bytes("|".join(init_parts).encode("utf-8"))
    t0 = time.perf_counter()
    m = sim.run().to_dict()
    wall = time.perf_counter() - t0
    # Ledger attribute is ``sim.ledger`` (MessageLedger). Historical typo looked for
    # ``message_ledger`` and left ledger_peer_bid_bytes null on corrective_baselines_v1.
    ledger_peer = None
    ledger_total = None
    ledger_registry = None
    led = getattr(sim, "ledger", None)
    if led is not None:
        try:
            ledger_peer = float(led.peer_bid_attempted_bytes())
            ledger_total = float(led.attempted_bytes())
            ledger_registry = float(led.registry_attempted_bytes())
        except Exception:  # noqa: BLE001
            ledger_peer = None
    return {
        "method_id": method_id,
        "on_time_rate_all": float(m["on_time_rate_all"]),
        "n_served": float(m["n_served"]),
        "n_released": float(m.get("n_released", m.get("n_requests", 0)) or 0),
        "n_bid_messages": float(getattr(sim, "n_bid_messages", 0) or 0),
        "n_bid_bytes": float(getattr(sim, "n_bid_bytes", 0) or 0),
        "n_bid_attempted_bytes": float(getattr(sim, "n_bid_attempted_bytes", 0) or 0),
        "ledger_peer_bid_bytes": ledger_peer,
        "ledger_attempted_bytes": ledger_total,
        "ledger_registry_bytes": ledger_registry,
        "wall_s": float(wall),
        "n_decisions": float(getattr(sim, "n_decisions", 0) or 0),
        "scenario_seed": int(scenario_seed),
        "staging_seed": int(staging_seed),
        "sim_seed": int(sim_seed),
        "staging_mode": staging_mode,
        "init_fleet_hash": init_fleet_hash,
        "bank": bank,
    }


def _make_policy(method_id: str, c_budget_bytes: float | None = None, n_recipients: int = 2):
    from race_casablanca.policies import (
        DECRuleCausalPolicy,
        DECRuleLegacyFixedWaitPolicy,
        DECRulePolicy,
        DECValuePolicy,
        RaceCooperativePolicy,
        ServiceFirstRollingHorizonPolicy,
    )
    from race_casablanca.policies.ac_dmta_inspired import ACDMTAInspiredPolicy
    from race_casablanca.policies.cbba_inspired import CBBAInspiredPolicy
    from race_casablanca.policies.dec_mechanism_core import make_mechanism_variant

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
    if method_id == "v2_D_urgency_matched":
        if c_budget_bytes is None:
            raise ValueError("v2_D_urgency_matched requires calibrated byte budget")
        return RaceCooperativePolicy(
            comm_mode="selective",
            matched_byte_budget=float(c_budget_bytes),
            matched_n_recipients=int(n_recipients),
            enable_readiness_charge=True,
            rng_seed=7,
        )
    if method_id == "v2_E_event":
        return RaceCooperativePolicy(
            comm_mode="event_triggered", enable_readiness_charge=True, rng_seed=7
        )
    if method_id == "v2_E_event_matched":
        if c_budget_bytes is None:
            raise ValueError("v2_E_event_matched requires calibrated byte budget")
        return RaceCooperativePolicy(
            comm_mode="event_triggered",
            matched_byte_budget=float(c_budget_bytes),
            matched_n_recipients=int(n_recipients),
            enable_readiness_charge=True,
            rng_seed=7,
        )
    if method_id == "v2_periodic":
        return RaceCooperativePolicy(comm_mode="periodic", enable_readiness_charge=True, rng_seed=7)
    if method_id == "v2_native_race":
        return RaceCooperativePolicy(comm_mode="selective", enable_readiness_charge=True, rng_seed=7)
    if method_id == "v2_cbba_inspired":
        return CBBAInspiredPolicy(rng_seed=7)
    if method_id == "v2_ac_dmta_inspired":
        return ACDMTAInspiredPolicy(rng_seed=7)
    if method_id == "v2_central_rh":
        # Central reference: requires info_mode=full at the simulator (set by caller).
        return ServiceFirstRollingHorizonPolicy(optimize_charges=True, enable_readiness=True)
    if method_id.startswith("mech_"):
        # mech_V0 ... mech_V4_nosend
        vid = method_id.replace("mech_", "", 1)
        return make_mechanism_variant(vid, rng_seed=7)  # type: ignore[arg-type]
    # Historical fixed-wait I (Prompt 02). Kept for paired comparison only.
    if method_id in ("v2_I_dec_rule", "v2_I_legacy_fixed_wait"):
        return DECRuleLegacyFixedWaitPolicy(rng_seed=7) if method_id == "v2_I_legacy_fixed_wait" else DECRulePolicy(rng_seed=7)
    if method_id == "v2_I_dec_rule_causal":
        return DECRuleCausalPolicy(rng_seed=7)
    if method_id == "v2_I_dec_value":
        return DECValuePolicy(rng_seed=7)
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
        choices=["research_v2/dev", "research_v2/val", "research_v2/corrective_dev"],
        help="Seed bank. Prompt 04 corrected comparisons use research_v2/corrective_dev.",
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
                        # DC-C01: exogenous seeds independent of method_id.
                        staging_mode = "depot_neighbors" if spread else "all_depot"
                        staging_seed = (
                            0
                            if staging_mode == "all_depot"
                            else _stable_u32("staging", args.split, episode["scenario_id"], staging_mode, 0)
                        )
                        sim_seed = _stable_u32("sim", seed, delay_s, 0.0)
                        metrics = _run_policy(
                            episode,
                            method_id=method_id,
                            policy=pol,
                            soc=float(args.soc),
                            delay_s=delay_s,
                            scenario_seed=int(seed),
                            staging_seed=int(staging_seed),
                            sim_seed=int(sim_seed),
                            spread=spread,
                            bank=args.split,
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
