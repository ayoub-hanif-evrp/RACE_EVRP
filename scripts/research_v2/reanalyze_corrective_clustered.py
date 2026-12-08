#!/usr/bin/env python3
"""Scenario-clustered reanalysis of corrective_dev_pilot_v1 (Prompt 04 Task 1/6).

48 delay×regime×episode keys are NOT independent: cluster by base scenario
(regime, episode_index) across delays. Bootstrap clusters, not rows.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def paired_cluster_ci(
    rows: list[dict],
    method_a: str,
    method_b: str,
    *,
    n_boot: int = 10000,
    seed: int = 0,
) -> dict:
    # cell key -> method -> ot
    cells: dict[tuple, dict[str, float]] = defaultdict(dict)
    for r in rows:
        if not r.get("ok"):
            continue
        key = (r["regime"], int(r["episode_index"]), float(r["delay_s"]))
        cells[key][r["method_id"]] = float(r["on_time_rate_all"])

    # cluster = (regime, episode); average delay variants within cluster for the contrast
    clusters: dict[tuple, list[float]] = defaultdict(list)
    for (regime, ep, delay), methods in cells.items():
        if method_a in methods and method_b in methods:
            clusters[(regime, ep)].append(100.0 * (methods[method_a] - methods[method_b]))
    # per-cluster mean of delay-level deltas
    cluster_means = []
    for ckey, diffs in sorted(clusters.items()):
        cluster_means.append(sum(diffs) / len(diffs))
    if not cluster_means:
        return {"n_clusters": 0}
    rng = random.Random(seed)
    boots = []
    n = len(cluster_means)
    for _ in range(n_boot):
        sample = [cluster_means[rng.randrange(n)] for _ in range(n)]
        boots.append(sum(sample) / n)
    boots.sort()
    lo = boots[int(0.025 * (n_boot - 1))]
    hi = boots[int(0.975 * (n_boot - 1))]
    return {
        "n_clusters": n,
        "n_delay_cells": sum(len(v) for v in clusters.values()),
        "mean_dOT_pp": sum(cluster_means) / n,
        "ci_lo_pp": lo,
        "ci_hi_pp": hi,
        "wins": sum(1 for d in cluster_means if d > 1e-9),
        "losses": sum(1 for d in cluster_means if d < -1e-9),
        "ties": sum(1 for d in cluster_means if abs(d) <= 1e-9),
        "practical_2pp": abs(sum(cluster_means) / n) >= 2.0 - 1e-12,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--rows",
        default=str(ROOT / "data/casablanca/online_results/research_v2/corrective_dev_pilot_v1/rows.json"),
    )
    ap.add_argument(
        "--out",
        default=str(
            ROOT / "data/casablanca/online_results/research_v2/corrective_dev_pilot_v1/clustered_analysis.json"
        ),
    )
    args = ap.parse_args()
    rows = json.loads(Path(args.rows).read_text(encoding="utf-8"))
    pairs = [
        ("v2_I_dec_rule_causal", "v2_I_legacy_fixed_wait"),
        ("v2_I_dec_value", "v2_I_dec_rule_causal"),
        ("v2_I_dec_value", "v2_A_no_comm"),
        ("v2_I_dec_rule_causal", "v2_A_no_comm"),
        ("v2_B_full_comm", "v2_A_no_comm"),
        ("v2_D_urgency_gate", "v2_A_no_comm"),
        ("v2_E_event", "v2_A_no_comm"),
    ]
    out = {
        "note": "48 keys = 24 base scenarios × 2 delays; inference clusters on (regime, episode_index)",
        "n_rows": len(rows),
        "contrasts_clustered_pp": {},
    }
    for a, b in pairs:
        out["contrasts_clustered_pp"][f"{a}_minus_{b}"] = paired_cluster_ci(rows, a, b)
    Path(args.out).write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out["contrasts_clustered_pp"], indent=2))
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
