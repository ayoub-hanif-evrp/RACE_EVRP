#!/usr/bin/env python3
"""Merge corrective_dev_pilot_v1 regime shards and analyze paired contrasts."""

from __future__ import annotations

import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze import paired_bootstrap_mean_delta  # noqa: E402

OUT = ROOT / "data/casablanca/online_results/research_v2"
REGIMES = ["baseline", "conflict_dense", "peak_stress", "tight_windows"]
METHODS = [
    "v2_A_no_comm",
    "v2_B_full_comm",
    "v2_D_urgency_gate",
    "v2_E_event",
    "v2_I_legacy_fixed_wait",
    "v2_I_dec_rule_causal",
    "v2_I_dec_value",
]
PRIMARY = "v2_I_dec_value"
COMPARATORS = [
    "v2_A_no_comm",
    "v2_B_full_comm",
    "v2_D_urgency_gate",
    "v2_E_event",
    "v2_I_legacy_fixed_wait",
    "v2_I_dec_rule_causal",
]


def main() -> int:
    rows = []
    for r in REGIMES:
        rows += json.loads((OUT / f"corrective_dev_pilot_v1_{r}" / "rows.json").read_text(encoding="utf-8"))
    bad = [r for r in rows if r.get("split") != "research_v2/corrective_dev"]
    if bad:
        raise SystemExit(f"wrong split: {len(bad)}")
    failed = [r for r in rows if not r.get("ok")]
    if failed:
        raise SystemExit(f"failed rows: {len(failed)}")

    # Init fleet hash must match across methods for each (regime, ep, delay)
    by_key: dict[tuple, dict[str, dict]] = defaultdict(dict)
    for r in rows:
        by_key[(r["regime"], int(r["episode_index"]), float(r["delay_s"]))][r["method_id"]] = r
    hash_mismatch = []
    for k, d in by_key.items():
        hashes = {m: d[m].get("init_fleet_hash") for m in d}
        if len(set(hashes.values())) != 1:
            hash_mismatch.append((k, hashes))
    if hash_mismatch:
        raise SystemExit(f"init_fleet_hash mismatch on {len(hash_mismatch)} keys (DC-C01 violated)")

    incomplete = [k for k, d in by_key.items() if set(METHODS) - set(d)]
    if incomplete:
        raise SystemExit(f"incomplete keys: {len(incomplete)}")

    out_dir = OUT / "corrective_dev_pilot_v1"
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(rows, indent=2, allow_nan=False).encode("utf-8")
    (out_dir / "rows.json").write_bytes(payload)

    keys = sorted(by_key)

    def arr(method: str, field: str) -> np.ndarray:
        return np.array([float(by_key[k][method][field]) for k in keys], dtype=float)

    by_method = {
        m: {
            "n": len(keys),
            "mean_ot": float(arr(m, "on_time_rate_all").mean()),
            "mean_bytes": float(arr(m, "n_bid_bytes").mean()),
        }
        for m in METHODS
    }
    contrasts = {}
    for other in COMPARATORS:
        contrasts[f"{PRIMARY}_minus_{other}_ot"] = paired_bootstrap_mean_delta(
            arr(PRIMARY, "on_time_rate_all"),
            arr(other, "on_time_rate_all"),
            n_boot=10_000,
            seed=0,
        )
    contrasts["causal_minus_legacy_ot"] = paired_bootstrap_mean_delta(
        arr("v2_I_dec_rule_causal", "on_time_rate_all"),
        arr("v2_I_legacy_fixed_wait", "on_time_rate_all"),
        n_boot=10_000,
        seed=0,
    )
    summary = {
        "schema_version": "research_v2.corrective_dev_pilot.v1",
        "run_id": "corrective_dev_pilot_v1",
        "split": "research_v2/corrective_dev",
        "n_keys": len(keys),
        "n_rows": len(rows),
        "rows_sha256": hashlib.sha256(payload).hexdigest(),
        "init_fleet_hash_ok": True,
        "by_method": by_method,
        "contrasts_paired_bootstrap": contrasts,
        "protocol": "reports/research_v2/corrective/DEVELOPMENT_PROTOCOL.md",
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
