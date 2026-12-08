#!/usr/bin/env python3
"""Bounded energy-constraint diagnostic (AUTHORIZED_ENERGY_DIAGNOSTIC_ONLY).

Frozen matrix: reports/research_v2/pivot/ENERGY_DIAGNOSTIC_PROTOCOL_FROZEN.json
No EO implementation. No confirmatory bank. delay_s=0 primary.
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
PROTO = ROOT / "reports/research_v2/pivot/ENERGY_DIAGNOSTIC_PROTOCOL_FROZEN.json"


def _sha(*parts: Any) -> int:
    h = hashlib.sha256()
    for p in parts:
        h.update(str(p).encode())
        h.update(b"\0")
    return int.from_bytes(h.digest()[:4], "big")


def _sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _make_policy(method_id: str):
    from race_casablanca.policies.charging_controller import ChargingController
    from race_casablanca.policies.greedy import GreedyInsertionPolicy
    from race_casablanca.policies.service_first_rh import ServiceFirstRollingHorizonPolicy
    from race_casablanca.policies.race_cooperative import RaceCooperativePolicy
    from race_casablanca.policies.race_rh import RaceRollingHorizonPolicy
    from race_casablanca.policies.race_postdecision import RacePostDecisionPolicy

    if method_id == "imm_fixed_0.5":
        return GreedyInsertionPolicy(charging=ChargingController(mode="charge_to_target", target_soc=0.5))
    if method_id == "imm_fixed_0.7":
        return GreedyInsertionPolicy(charging=ChargingController(mode="charge_to_target", target_soc=0.7))
    if method_id == "imm_fixed_1.0":
        return GreedyInsertionPolicy(charging=ChargingController(mode="charge_to_target", target_soc=1.0))
    if method_id == "adaptive_headroom":
        return GreedyInsertionPolicy(
            charging=ChargingController(mode="adaptive_headroom", target_soc=1.0, headroom_threshold_kwh=3.0)
        )
    if method_id == "sf_rh_charge_0.7":
        return ServiceFirstRollingHorizonPolicy(optimize_charges=True, enable_readiness=True, readiness_target_soc=0.7)
    if method_id == "race_A_readiness_0.7":
        return RaceCooperativePolicy(
            comm_mode="none", enable_readiness_charge=True, charge_target_soc=0.7, assign_wait_mode="immediate", rng_seed=7
        )
    if method_id == "central_rh":
        return ServiceFirstRollingHorizonPolicy(optimize_charges=True, enable_readiness=True, readiness_target_soc=0.7)
    if method_id == "race_rh":
        return RaceRollingHorizonPolicy(time_budget_s=0.35)
    if method_id == "race_postdecision":
        return RacePostDecisionPolicy()
    raise ValueError(method_id)


def _apply_energy_tier(fleet: dict, tier: dict) -> dict:
    f = dict(fleet)
    f["consumption_wh_per_km"] = float(tier["consumption_wh_per_km"])
    f["usable_battery_kwh"] = float(tier["usable_battery_kwh"])
    f["peak_charge_power_kw"] = float(tier["peak_charge_power_kw"])
    curve = dict(f.get("charging_curve") or {})
    curve["peak_power_kw"] = float(tier["peak_charge_power_kw"])
    f["charging_curve"] = curve
    return f


def _ex_ante_stress_score(episode: dict, fleet: dict) -> float:
    """Scenario-level proxy independent of policy outcomes."""

    n_req = max(1, len(episode["requests"]))
    bmax = float(fleet["usable_battery_kwh"])
    soc = float(fleet.get("initial_soc", 1.0))
    reserve = 0.15 * bmax
    usable = max(0.0, soc * bmax - reserve) * float(fleet.get("n_vehicles", 3))
    # Proxy: 3 km mean leg * Wh/km
    e_leg = 3.0 * float(fleet["consumption_wh_per_km"]) / 1000.0
    return usable / (n_req * max(e_leg, 1e-6))


def _charge_stats(sim) -> dict:
    n_charge = 0
    charge_s = 0.0
    for ev in getattr(sim, "event_trace", []) or []:
        if ev.get("type") == "charge_end":
            n_charge += 1
        if ev.get("type") == "charge_start":
            charge_s += float(ev.get("duration_s") or 0.0)
    # Fallback: count charge_end only
    return {"n_charge_events": n_charge, "charge_time_s_trace": charge_s}


def _run_one(
    episode: dict,
    *,
    method_id: str,
    soc: float,
    energy_tier_name: str,
    energy_tier: dict,
    sim_seed: int,
    staging_seed: int,
    bank: str,
) -> dict[str, Any]:
    from race_casablanca.marl.staging import stage_vehicles_causal
    from race_casablanca.sim.environment import OnlineSimulator, SimConfig
    from race_casablanca.sim.types import RequestStatus

    policy = _make_policy(method_id)
    full_info = method_id in {
        "imm_fixed_0.5",
        "imm_fixed_0.7",
        "imm_fixed_1.0",
        "adaptive_headroom",
        "sf_rh_charge_0.7",
        "central_rh",
        "race_rh",
        "race_postdecision",
    }
    reqs = deepcopy(episode["requests"])
    for r in reqs:
        r.status = RequestStatus.UNRELEASED
        r.owner = None
    fleet = _apply_energy_tier(dict(episode["fleet"]), energy_tier)
    fleet["initial_soc"] = float(soc)
    fleet["n_vehicles"] = int(fleet.get("n_vehicles", 3))
    stress_score = _ex_ante_stress_score({**episode, "requests": reqs}, fleet)

    sim = OnlineSimulator(
        scenario_id=f"{episode['scenario_id']}/{method_id}/soc{soc:.2f}/{energy_tier_name}",
        graph=episode["graph"],
        model=episode["model"],
        requests=reqs,
        fleet=fleet,
        depot_node=episode["depot_node"],
        shift_start_s=episode["shift_start_s"],
        shift_end_s=episode["shift_end_s"],
        config=SimConfig(
            info_mode="full" if full_info else "restricted",
            seed=int(sim_seed),
            packet_loss_seed=int(sim_seed),
            initial_soc=float(soc),
            n_vehicles=int(fleet["n_vehicles"]),
            message_delay_s=0.0,
            packet_loss_p=0.0,
            decision_on_release=True,
            day=str(episode.get("day", "Monday")),
        ),
        policy=policy,
    )
    spread = bool(episode.get("spread_vehicles"))
    mode = "depot_neighbors" if spread else "all_depot"
    stage_vehicles_causal(sim, staging_seed=int(staging_seed), mode=mode)
    init_parts = [f"{vid}:{int(v.node)}:{float(v.battery_kwh):.6f}" for vid, v in sorted(sim.vehicles.items())]
    init_hash = _sha_bytes("|".join(init_parts).encode())
    t0 = time.perf_counter()
    m = sim.run().to_dict()
    wall = time.perf_counter() - t0
    ch = _charge_stats(sim)
    ledger_peer = None
    if getattr(sim, "ledger", None) is not None:
        ledger_peer = float(sim.ledger.peer_bid_attempted_bytes())
    n_rej = float(getattr(sim, "planned_energy_rejections", 0) or 0)
    terminal_soc = {
        vid: float(v.battery_kwh) / float(sim.energy.battery_kwh_max)
        for vid, v in sim.vehicles.items()
    }
    policy_binding = bool(n_rej >= 1 or ch["n_charge_events"] >= 1 and float(m["on_time_rate_all"]) < 0.999)
    # Conservative: energy reject OR (charged and missed something) flagged separately
    missed = float(m.get("n_released", m.get("n_requests", 0)) or 0) - float(m["n_served"])
    return {
        "ok": True,
        "method_id": method_id,
        "regime": episode["metadata"]["regime"],
        "episode_index": episode["metadata"]["episode_index"],
        "scenario_id": episode["scenario_id"],
        "soc": float(soc),
        "energy_tier": energy_tier_name,
        "ex_ante_stress_score": float(stress_score),
        "scenario_stress_flag": energy_tier_name == "stressed" or stress_score < 1.5,
        "info_mode": "full" if full_info else "restricted",
        "on_time_rate_all": float(m["on_time_rate_all"]),
        "n_served": float(m["n_served"]),
        "n_released": float(m.get("n_released", m.get("n_requests", 0)) or 0),
        "missed_requests": float(missed),
        "planned_energy_rejections": n_rej,
        "n_strandings": float(getattr(sim, "n_strandings", 0) or 0),
        "n_charge_events": float(ch["n_charge_events"]),
        "wall_s": float(wall),
        "n_bid_attempted_bytes": float(getattr(sim, "n_bid_attempted_bytes", 0) or 0),
        "ledger_peer_bid_bytes": ledger_peer,
        "n_bid_bytes_legacy": float(getattr(sim, "n_bid_bytes", 0) or 0),
        "init_fleet_hash": init_hash,
        "sim_seed": int(sim_seed),
        "staging_seed": int(staging_seed),
        "terminal_soc_mean": sum(terminal_soc.values()) / max(1, len(terminal_soc)),
        "policy_outcome_binding_loose": bool(n_rej >= 1 or (ch["n_charge_events"] >= 1 and missed > 0)),
        "split": bank,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--protocol", type=Path, default=PROTO)
    ap.add_argument("--out", type=Path, default=ROOT / "data/casablanca/online_results/research_v2/energy_diag_v1")
    ap.add_argument("--tiny-only", action="store_true")
    args = ap.parse_args()

    from race_casablanca.exact.energy_opportunity_cases import run_all as run_tiny
    from race_casablanca.marl.episode_sampler import ProceduralEpisodeGenerator
    from race_casablanca.marl.seed_banks import episode_research_v2_seed

    tiny = [r.__dict__ for r in run_tiny()]
    tiny_ok = all(r["ok"] for r in tiny)
    print("tiny_cases", sum(1 for r in tiny if r["ok"]), "/", len(tiny))
    if args.tiny_only:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "tiny_cases.json").write_text(json.dumps(tiny, indent=2), encoding="utf-8")
        return 0 if tiny_ok else 2

    proto = json.loads(args.protocol.read_text(encoding="utf-8"))
    bank = proto["seed_bank"]
    master = int(proto["master_seed"])
    tiers = proto["scenario_level_energy_stress"]["tiers"]

    print("Loading network...", flush=True)
    gen = ProceduralEpisodeGenerator.from_release(load_network=True)
    rows: list[dict] = []
    failures: list[dict] = []

    def run_block(block: dict, block_name: str) -> None:
        tier_name = block["energy_tier"]
        tier = tiers[tier_name]
        methods = block["methods"]
        planned = (
            len(block["regimes"])
            * int(block["n_episodes_per_regime"])
            * len(block["soc"])
            * len(methods)
        )
        done = 0
        for regime in block["regimes"]:
            for ep in range(int(block["n_episodes_per_regime"])):
                seed = episode_research_v2_seed(master, _sha(regime, ep) % 50000 + ep * 7, bank=bank)
                # Build once at mid SOC then override fleet SOC per cell
                base = gen.make_episode(
                    regime=regime,
                    seed=seed,
                    n_vehicles=3,
                    master_seed=master,
                    episode_index=ep,
                    energy_binding=False,
                    initial_soc=0.35,
                    seed_bank=bank,
                )
                staging_seed = 0 if regime != "conflict_dense" else _sha("staging", bank, base["scenario_id"])
                for soc in block["soc"]:
                    sim_seed = _sha("sim", seed, soc, tier_name)
                    cell_hashes: set[str] = set()
                    for mid in methods:
                        try:
                            row = _run_one(
                                base,
                                method_id=mid,
                                soc=float(soc),
                                energy_tier_name=tier_name,
                                energy_tier=tier,
                                sim_seed=sim_seed,
                                staging_seed=int(staging_seed),
                                bank=bank,
                            )
                            row["block"] = block_name
                            cell_hashes.add(row["init_fleet_hash"])
                            rows.append(row)
                        except Exception as exc:  # noqa: BLE001
                            failures.append(
                                {
                                    "block": block_name,
                                    "regime": regime,
                                    "ep": ep,
                                    "soc": soc,
                                    "method_id": mid,
                                    "error": f"{type(exc).__name__}: {exc}",
                                    "ok": False,
                                }
                            )
                        done += 1
                        if done % 10 == 0 or done == planned:
                            print(f"  [{block_name}] {done}/{planned}", flush=True)
                    if len(cell_hashes) > 1:
                        raise SystemExit(f"init hash mismatch {block_name} {regime} ep={ep} soc={soc}")

    t_all = time.perf_counter()
    run_block(proto["matrix"]["primary"], "primary")
    run_block(proto["matrix"]["stress_overlay"], "stress_overlay")
    run_block(proto["matrix"]["historical_subset"], "historical_subset")

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "tiny_cases.json").write_text(json.dumps(tiny, indent=2), encoding="utf-8")
    (args.out / "rows.json").write_text(json.dumps(rows + failures, indent=2), encoding="utf-8")
    summary = {
        "run_id": "energy_diag_v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "protocol": str(args.protocol.as_posix()),
        "n_ok": sum(1 for r in rows if r.get("ok")),
        "n_failed": len(failures),
        "wall_s": time.perf_counter() - t_all,
        "tiny_all_ok": tiny_ok,
        "by_method": {},
    }
    for mid in sorted({r["method_id"] for r in rows}):
        sub = [r for r in rows if r["method_id"] == mid]
        summary["by_method"][mid] = {
            "n": len(sub),
            "mean_ot": sum(r["on_time_rate_all"] for r in sub) / len(sub),
            "mean_energy_rej": sum(r["planned_energy_rejections"] for r in sub) / len(sub),
            "mean_charges": sum(r["n_charge_events"] for r in sub) / len(sub),
        }
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("n_ok", "n_failed", "wall_s", "tiny_all_ok")}, indent=2))
    print(f"wrote {args.out}")
    return 0 if tiny_ok and not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
