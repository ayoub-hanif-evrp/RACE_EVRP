#!/usr/bin/env python3
"""Merge per-regime Stage 02 dev v2 runs and compute paired contrasts (DC-01).

The v2 dev matrix is produced by parallel processes (one per regime; control C in a
second pass once its validation-calibrated budget exists). Every process runs the same
eval_dev_pilot.py code with the same seeds, so merging is concatenation. This script
refuses to merge if any (regime, episode, delay) key lacks all six methods, if any row
failed, or if a row's split is not research_v2/dev.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze import paired_bootstrap_mean_delta  # noqa: E402

METHODS = [
    "v2_A_no_comm",
    "v2_B_full_comm",
    "v2_C_random_matched",
    "v2_D_urgency_gate",
    "v2_E_event",
    "v2_I_dec_rule",
]
REGIMES = ["baseline", "conflict_dense", "peak_stress", "tight_windows"]
OUT_ROOT = ROOT / "data/casablanca/online_results/research_v2"


def _load(run_id: str) -> list[dict]:
    path = OUT_ROOT / run_id / "rows.json"
    rows = json.loads(path.read_text(encoding="utf-8"))
    return rows


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core-prefix", default="stage02_dev_pilot_v2_")
    p.add_argument("--c-prefix", default="stage02_dev_pilot_v2_C_")
    p.add_argument("--out-run", default="stage02_dev_pilot_v2")
    p.add_argument("--n-boot", type=int, default=10_000)
    args = p.parse_args()

    rows: list[dict] = []
    for reg in REGIMES:
        rows += _load(f"{args.core_prefix}{reg}")
        rows += _load(f"{args.c_prefix}{reg}")

    bad_split = [r for r in rows if r.get("split") != "research_v2/dev"]
    if bad_split:
        raise SystemExit(f"refusing: {len(bad_split)} rows outside research_v2/dev")
    failed = [r for r in rows if not r.get("ok")]
    if failed:
        raise SystemExit(f"refusing: {len(failed)} failed rows; fix and rerun")

    by_key: dict[tuple, dict[str, dict]] = defaultdict(dict)
    for r in rows:
        by_key[(r["regime"], r["episode_index"], float(r["delay_s"]))][r["method_id"]] = r
    incomplete = [k for k, d in by_key.items() if set(d) != set(METHODS)]
    if incomplete:
        raise SystemExit(f"refusing: {len(incomplete)} keys lack all six methods")

    out_dir = OUT_ROOT / args.out_run
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(rows, indent=2, allow_nan=False).encode("utf-8")
    (out_dir / "rows.json").write_bytes(payload)
    rows_sha = hashlib.sha256(payload).hexdigest()

    def arr(method: str, field: str, keys: list[tuple]) -> np.ndarray:
        return np.array([float(by_key[k][method][field]) for k in keys], dtype=float)

    keys = sorted(by_key)
    by_method = {}
    for m in METHODS:
        by_method[m] = {
            "n": len(keys),
            "mean_ot": float(arr(m, "on_time_rate_all", keys).mean()),
            "mean_bytes": float(arr(m, "n_bid_bytes", keys).mean()),
        }

    contrasts = {}
    for other in ["v2_A_no_comm", "v2_B_full_comm", "v2_C_random_matched", "v2_D_urgency_gate", "v2_E_event"]:
        contrasts[f"I_minus_{other}_ot"] = paired_bootstrap_mean_delta(
            arr("v2_I_dec_rule", "on_time_rate_all", keys),
            arr(other, "on_time_rate_all", keys),
            n_boot=args.n_boot,
            seed=0,
        )
    contrasts["C_minus_A_ot"] = paired_bootstrap_mean_delta(
        arr("v2_C_random_matched", "on_time_rate_all", keys),
        arr("v2_A_no_comm", "on_time_rate_all", keys),
        n_boot=args.n_boot,
        seed=0,
    )
    i_b = arr("v2_I_dec_rule", "n_bid_bytes", keys)
    c_b = arr("v2_C_random_matched", "n_bid_bytes", keys)
    b_b = arr("v2_B_full_comm", "n_bid_bytes", keys)
    summary = {
        "schema_version": "research_v2.stage02_dev_v2.v1",
        "run_id": args.out_run,
        "decision": "DC-01",
        "split": "research_v2/dev",
        "n_keys": len(keys),
        "n_rows": len(rows),
        "rows_sha256": rows_sha,
        "by_method": by_method,
        "contrasts_paired_bootstrap": contrasts,
        "bytes_ratio": {
            "I_over_B_mean": float(i_b.sum() / b_b.sum()) if b_b.sum() > 0 else None,
            "C_over_I_mean": float(c_b.sum() / i_b.sum()) if i_b.sum() > 0 else None,
        },
        "note": "C budget calibrated on research_v2/val (stage02_val_calibration_v1); see DC-01.",
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
