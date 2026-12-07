#!/usr/bin/env python3
"""Replay-lite audit of a stratified confirmatory sample (read-only w.r.t. the frozen run).

Re-executes sampled confirmatory jobs with the exact frozen seeds and checks:
  (1) determinism: recomputed on_time_rate_all / n_bid_bytes equal the recorded frozen row
  (2) request-level invariants recomputed from raw final request/vehicle state, independently of
      the policy feasibility code: owner present for served, service_start >= release,
      on_time == (service_end <= tw_end), recomputed OT == reported OT, and zero
      reserve / exhaustion / payload violations.
Coverage is a SAMPLE and request-level (no event-level trace). Reported as such.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"scripts/research_v2/{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-run", default="stage03_confirmatory_R_v1")
    ap.add_argument("--out-run", default="stage03_replay_subset_v1")
    ap.add_argument("--eps", type=int, default=3)
    ap.add_argument("--methods", default="v2_A_no_comm,v2_B_full_comm,v2_I_dec_rule")
    args = ap.parse_args()

    conf = _load("eval_confirmatory")
    import race_casablanca.sim.environment as envmod
    from race_casablanca.marl.episode_sampler import ProceduralEpisodeGenerator
    from race_casablanca.sim.types import RequestStatus

    base = ROOT / "data/casablanca/online_results/research_v2"
    frozen = json.loads((base / args.src_run / "rows.json").read_text(encoding="utf-8"))
    ref = {(r["regime"], r["episode_index"], r["delay_s"], r["method_id"]): r for r in frozen if r["ok"]}
    freeze = json.loads((ROOT / "configs/research_v2/final_freeze_manifest.json").read_text(encoding="utf-8"))
    master = int(freeze["master_seed"])
    methods = [m for m in args.methods.split(",") if m]

    captured = []
    Orig = envmod.OnlineSimulator

    class Capturing(Orig):  # type: ignore[misc, valid-type]
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            captured.append(self)

    envmod.OnlineSimulator = Capturing
    gen = ProceduralEpisodeGenerator.from_release(load_network=True)
    out, t0 = [], time.perf_counter()
    for regime in freeze["regimes"]:
        for ep in range(args.eps):
            seed = conf._conf_seed(master, regime, ep)
            episode = gen.make_episode(
                regime=regime, seed=seed, n_vehicles=int(freeze["n_vehicles"]), master_seed=master,
                episode_index=ep, energy_binding=False, seed_bank="research_v2/confirmatory",
            )
            spread = regime == "conflict_dense"
            for d in [float(x) for x in freeze["delays_s"]]:
                for mid in methods:
                    captured.clear()
                    m = conf._run_policy(
                        episode, method_id=mid, policy=conf._make_policy(mid), soc=float(freeze["soc"]),
                        delay_s=d, seed=seed + conf._stable_u32(mid, d) % 997, spread=spread,
                    )
                    sim = captured[-1]
                    viol = []
                    n_req = len(sim.requests)
                    n_ot = 0
                    for r in sim.requests.values():
                        if r.status == RequestStatus.COMPLETED:
                            if r.owner is None:
                                viol.append(f"no_owner:{r.request_id}")
                            if r.service_start_s is not None and r.service_start_s + 1e-9 < r.release_s:
                                viol.append(f"premature:{r.request_id}")
                            ot = r.service_end_s is not None and r.service_end_s <= r.tw_end_s + 1e-6
                            if bool(r.on_time) != bool(ot):
                                viol.append(f"on_time_mismatch:{r.request_id}")
                            n_ot += int(ot)
                    for v in sim.vehicles.values():
                        if v.reserve_violations or v.battery_exhaustion or v.payload_violations:
                            viol.append(f"vehicle:{v.vehicle_id}:{v.reserve_violations}/{v.battery_exhaustion}/{v.payload_violations}")
                    recomputed = n_ot / n_req if n_req else 0.0
                    if abs(recomputed - m["on_time_rate_all"]) > 1e-9:
                        viol.append(f"ot_identity:{recomputed}!={m['on_time_rate_all']}")
                    fr = ref[(regime, ep, d, mid)]
                    det_ok = (abs(fr["on_time_rate_all"] - m["on_time_rate_all"]) < 1e-12
                              and abs(fr["n_bid_bytes"] - m["n_bid_bytes"]) < 1e-9)
                    out.append({"regime": regime, "episode_index": ep, "delay_s": d, "method_id": mid,
                                "deterministic_match": det_ok, "violations": viol,
                                "ot": m["on_time_rate_all"], "ot_frozen": fr["on_time_rate_all"]})
        print(f"{regime} done ({len(out)} jobs)", flush=True)
    envmod.OnlineSimulator = Orig
    summ = {
        "status": "REPLAY_LITE_SAMPLE", "n_jobs": len(out),
        "n_deterministic_match": sum(o["deterministic_match"] for o in out),
        "n_with_violations": sum(1 for o in out if o["violations"]),
        "wall_s": time.perf_counter() - t0,
        "coverage_note": "stratified sample (first N episodes per regime), request/vehicle-level invariants only",
    }
    d = base / args.out_run
    d.mkdir(parents=True, exist_ok=True)
    (d / "rows.json").write_text(json.dumps(out, indent=2, allow_nan=False), encoding="utf-8")
    (d / "summary.json").write_text(json.dumps(summ, indent=2), encoding="utf-8")
    print(json.dumps(summ, indent=2))
    return 0 if summ["n_with_violations"] == 0 and summ["n_deterministic_match"] == summ["n_jobs"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
