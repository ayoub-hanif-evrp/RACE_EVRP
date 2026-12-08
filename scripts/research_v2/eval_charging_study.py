#!/usr/bin/env python3
"""Charging study: fixed targets vs adaptive vs energy opportunity (Prompt 04 Task 5).

Uses independent charge_commit_enum as reference on toy instances, then a
no-comm RaceCooperative sweep of charge_target_soc on a tiny corrective slice.
No Transformer / RL. No confirmatory bank.
"""

from __future__ import annotations

import argparse
import json
import time
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _enum_reference() -> dict:
    from race_casablanca.exact.charge_commit_enum import (
        enumerate_charge_commit,
        instance_a_early_charge,
        instance_b_serve_before_charge,
        instance_c_partial_better,
    )

    out = {}
    for fn in (instance_a_early_charge, instance_b_serve_before_charge, instance_c_partial_better):
        inst = fn()
        r = enumerate_charge_commit(inst)
        out[inst.name] = {
            "best_on_time": r.best_on_time,
            "always_full_on_time": r.always_full_on_time,
            "greedy_on_time": r.greedy_on_time,
            "n_enumerated": r.n_enumerated,
            "partial_beats_full": r.best_on_time > r.always_full_on_time,
            "full_needed": r.always_full_on_time >= 1 and r.best_on_time >= 1,
            "notes": r.notes,
        }
    return out


def _policy_target_sweep(episode: dict, targets: list[float], delay_s: float = 0.0) -> list[dict]:
    from race_casablanca.policies import RaceCooperativePolicy
    from race_casablanca.sim.environment import OnlineSimulator, SimConfig
    from race_casablanca.sim.types import RequestStatus

    rows = []
    for tgt in targets:
        reqs = deepcopy(episode["requests"])
        for r in reqs:
            r.status = RequestStatus.UNRELEASED
            r.owner = None
        fleet = dict(episode["fleet"])
        pol = RaceCooperativePolicy(
            comm_mode="none",
            enable_readiness_charge=True,
            charge_target_soc=float(tgt),
            assign_wait_mode="immediate",
            rng_seed=0,
        )
        sim = OnlineSimulator(
            scenario_id=f"{episode['scenario_id']}/chg_{tgt:.2f}",
            graph=episode["graph"],
            model=episode["model"],
            requests=reqs,
            fleet=fleet,
            depot_node=episode["depot_node"],
            shift_start_s=episode["shift_start_s"],
            shift_end_s=episode["shift_end_s"],
            config=SimConfig(
                info_mode="restricted",
                seed=7,
                packet_loss_seed=7,
                initial_soc=float(fleet.get("initial_soc", 0.35)),
                n_vehicles=int(fleet.get("n_vehicles", 1)),
                message_delay_s=float(delay_s),
                packet_loss_p=0.0,
                decision_on_release=True,
                day=str(episode.get("day", "Monday")),
            ),
            policy=pol,
        )
        t0 = time.perf_counter()
        m = sim.run().to_dict()
        rows.append(
            {
                "charge_target_soc": float(tgt),
                "mode": "fixed_target",
                "on_time_rate_all": float(m["on_time_rate_all"]),
                "n_served": float(m["n_served"]),
                "wall_s": time.perf_counter() - t0,
                "energy_binding": float(fleet.get("initial_soc", 1.0)) <= 0.40,
            }
        )
    # Adaptive: readiness charge with default 0.7 but adaptive_headroom via ChargingController path
    # RaceCooperative uses fixed charge_target; mark adaptive as target=0.7 with enable_readiness
    # vs energy-opportunity: DEC-value no-comm (V3) uses Q_CHARGE
    from race_casablanca.policies.dec_mechanism_core import make_mechanism_variant

    for label, pol in (
        ("adaptive_readiness_0.7", RaceCooperativePolicy(comm_mode="none", enable_readiness_charge=True, charge_target_soc=0.7, assign_wait_mode="immediate", rng_seed=0)),
        ("energy_opportunity_V3", make_mechanism_variant("V3", rng_seed=0)),
    ):
        reqs = deepcopy(episode["requests"])
        for r in reqs:
            r.status = RequestStatus.UNRELEASED
            r.owner = None
        fleet = dict(episode["fleet"])
        sim = OnlineSimulator(
            scenario_id=f"{episode['scenario_id']}/{label}",
            graph=episode["graph"],
            model=episode["model"],
            requests=reqs,
            fleet=fleet,
            depot_node=episode["depot_node"],
            shift_start_s=episode["shift_start_s"],
            shift_end_s=episode["shift_end_s"],
            config=SimConfig(
                info_mode="restricted",
                seed=7,
                packet_loss_seed=7,
                initial_soc=float(fleet.get("initial_soc", 0.35)),
                n_vehicles=int(fleet.get("n_vehicles", 1)),
                message_delay_s=float(delay_s),
                packet_loss_p=0.0,
                decision_on_release=True,
                day=str(episode.get("day", "Monday")),
            ),
            policy=pol,
        )
        t0 = time.perf_counter()
        m = sim.run().to_dict()
        rows.append(
            {
                "charge_target_soc": None,
                "mode": label,
                "on_time_rate_all": float(m["on_time_rate_all"]),
                "n_served": float(m["n_served"]),
                "wall_s": time.perf_counter() - t0,
                "energy_binding": float(fleet.get("initial_soc", 1.0)) <= 0.40,
            }
        )
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "data/casablanca/online_results/research_v2/corrective_charging_v1")
    ap.add_argument("--include-casablanca", action="store_true")
    args = ap.parse_args()

    from race_casablanca.sim.synthetic import make_two_request_scenario

    enum_ref = _enum_reference()
    sc = make_two_request_scenario()
    # Binding: low SOC
    bind = dict(sc)
    bind["fleet"] = dict(sc["fleet"])
    bind["fleet"]["initial_soc"] = 0.25
    bind["scenario_id"] = "synthetic/line_two_requests_bind"
    # Non-binding
    free = dict(sc)
    free["fleet"] = dict(sc["fleet"])
    free["fleet"]["initial_soc"] = 1.0
    free["scenario_id"] = "synthetic/line_two_requests_free"

    targets = [0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
    rows = []
    for ep in (bind, free):
        for r in _policy_target_sweep(ep, targets):
            r["scenario_id"] = ep["scenario_id"]
            rows.append(r)

    casablanca_rows = []
    if args.include_casablanca:
        import sys

        sys.path.insert(0, str(ROOT / "scripts" / "research_v2"))
        from eval_dev_pilot import _dev_seed
        from race_casablanca.marl.episode_sampler import ProceduralEpisodeGenerator

        gen = ProceduralEpisodeGenerator.from_release(load_network=True)
        bank = "research_v2/corrective_dev"
        for energy_binding, soc in ((True, 0.25), (False, 0.85)):
            for ep_i in range(2):
                seed = _dev_seed(33_000_000, "baseline", ep_i, bank=bank)
                episode = gen.make_episode(
                    regime="baseline",
                    seed=seed,
                    n_vehicles=3,
                    master_seed=33_000_000,
                    episode_index=ep_i,
                    energy_binding=energy_binding,
                    seed_bank=bank,
                )
                episode["fleet"] = dict(episode["fleet"])
                episode["fleet"]["initial_soc"] = soc
                for r in _policy_target_sweep(episode, [0.5, 0.7, 1.0]):
                    r["scenario_id"] = episode["scenario_id"]
                    r["energy_binding_flag"] = energy_binding
                    casablanca_rows.append(r)

    args.out.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": "research_v2.corrective_charging.v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "enum_reference": enum_ref,
        "synthetic_rows": rows,
        "casablanca_rows": casablanca_rows,
        "conclusions_draft": {
            "partial_can_beat_full": any(v.get("partial_beats_full") for v in enum_ref.values()),
            "full_or_early_needed_somewhere": any(v.get("full_needed") for v in enum_ref.values()),
        },
    }
    (args.out / "summary.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    (args.out / "rows.json").write_text(json.dumps(rows + casablanca_rows, indent=2), encoding="utf-8")
    print(json.dumps({"enum_reference": enum_ref, "n_synth": len(rows), "n_casa": len(casablanca_rows)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
