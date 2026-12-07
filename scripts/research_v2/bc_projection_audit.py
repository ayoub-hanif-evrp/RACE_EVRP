#!/usr/bin/env python3
"""Diagnostic: how often the native teacher's labels fall outside the learner's legal mask.

Uses the same construction as ``tests/test_marl_bc_smoke.py`` (first eval scenario, native_execute
teacher, ablation D) and reports the raw-vs-projected label counts returned by ``collect_bc_batch``.
This is a diagnostic of the BC dataset, not a performance result. Writes
``reports/research_v2/logs/bc_projection_audit.json``.
"""

from __future__ import annotations

import json
import sys
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def main() -> int:
    from race_casablanca.marl.bc import collect_bc_batch, label_mask_conflicts
    from race_casablanca.marl.env import ABLATION_D, RaceMultiAgentEnv
    from race_casablanca.marl.scenarios import resolve_eval_dirs
    from race_casablanca.sim.scenario_loader import load_congestion_model, load_drive_graph, load_scenario
    from race_casablanca.sim.types import RequestStatus

    paths = resolve_eval_dirs()
    if not paths:
        print("BLOCKED: no eval scenarios available")
        return 2
    graph = load_drive_graph()
    model = load_congestion_model()
    sc = load_scenario(paths[0], load_network=False, graph=graph, model=model)
    reqs0 = deepcopy(sc.requests)

    def factory(seed=0, n_vehicles=3):
        reqs = deepcopy(reqs0)
        for r in reqs:
            r.status = RequestStatus.UNRELEASED
            r.owner = None
        return {
            "scenario_id": sc.scenario_id,
            "graph": graph,
            "model": model,
            "requests": reqs,
            "fleet": {**sc.fleet, "n_vehicles": 3},
            "depot_node": sc.depot_node,
            "shift_start_s": sc.shift_start_s,
            "shift_end_s": sc.shift_end_s,
            "day": getattr(sc, "day", "Monday"),
        }

    env = RaceMultiAgentEnv(
        scenario_factory=factory,
        n_vehicles=3,
        ablation=ABLATION_D,
        seed=0,
        max_decisions=2000,
        initial_soc=0.35,
        claim_resolve_mode="sequential_native",
    )
    batch = collect_bc_batch(env, n_steps=128, seed=0, teacher="native_execute")
    n = int(batch["n_label_samples"])
    result = {
        "schema_version": "research_v2.bc_projection_audit.v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "scenario_id": str(sc.scenario_id),
        "scenario_path": str(paths[0]),
        "ablation": ABLATION_D,
        "teacher": "native_execute",
        "n_steps": 128,
        "n_label_samples": n,
        "n_projected_op": int(batch["n_projected_op"]),
        "n_projected_comm": int(batch["n_projected_comm"]),
        "projected_op_rate": (int(batch["n_projected_op"]) / n) if n else None,
        "projected_comm_rate": (int(batch["n_projected_comm"]) / n) if n else None,
        "residual_label_mask_conflicts": label_mask_conflicts(batch),
    }
    out = ROOT / "reports/research_v2/logs/bc_projection_audit.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["residual_label_mask_conflicts"] == {"op": 0, "comm": 0} else 1


if __name__ == "__main__":
    raise SystemExit(main())
