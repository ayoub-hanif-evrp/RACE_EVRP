#!/usr/bin/env python3
"""Per-regime and per-delay paired breakdown for the Stage 02 dev v2 run (DC-01).

Reads the merged rows of stage02_dev_pilot_v2 and writes breakdown.json next to them.
Units are scenario keys (regime, episode, delay). Bootstrap: 10,000 resamples, seed 0.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze import paired_bootstrap_mean_delta  # noqa: E402

RUN = ROOT / "data/casablanca/online_results/research_v2/stage02_dev_pilot_v2"
COMPARATORS = [
    "v2_A_no_comm",
    "v2_B_full_comm",
    "v2_C_random_matched",
    "v2_D_urgency_gate",
    "v2_E_event",
]
REGIMES = ["baseline", "conflict_dense", "peak_stress", "tight_windows"]


def _contrast(by: dict, keys: list, other: str) -> dict:
    a = np.array([float(by[k]["v2_I_dec_rule"]["on_time_rate_all"]) for k in keys])
    b = np.array([float(by[k][other]["on_time_rate_all"]) for k in keys])
    d = paired_bootstrap_mean_delta(a, b, n_boot=10_000, seed=0)
    return {
        "mean_pp": round(d["mean_delta"] * 100, 3),
        "ci95_pp": [round(d["ci_lo"] * 100, 3), round(d["ci_hi"] * 100, 3)],
        "n": d["n"],
    }


def main() -> int:
    rows = json.loads((RUN / "rows.json").read_text(encoding="utf-8"))
    by: dict = {}
    for r in rows:
        by.setdefault((r["regime"], int(r["episode_index"]), float(r["delay_s"])), {})[r["method_id"]] = r
    keys = sorted(by)

    out: dict = {"schema_version": "research_v2.stage02_dev_v2_breakdown.v1", "run_id": RUN.name, "by_regime": {}, "by_delay": {}}
    for reg in REGIMES:
        ks = [k for k in keys if k[0] == reg]
        out["by_regime"][reg] = {o: _contrast(by, ks, o) for o in COMPARATORS}
    for delay in (0.0, 30.0):
        ks = [k for k in keys if k[2] == delay]
        out["by_delay"][str(int(delay))] = {o: _contrast(by, ks, o) for o in COMPARATORS}

    ib = np.array([float(by[k]["v2_I_dec_rule"]["n_bid_bytes"]) for k in keys])
    bb = np.array([float(by[k]["v2_B_full_comm"]["n_bid_bytes"]) for k in keys])
    cb = np.array([float(by[k]["v2_C_random_matched"]["n_bid_bytes"]) for k in keys])
    out["bytes"] = {
        "I_over_B_ratio_of_sums": round(float(ib.sum() / bb.sum()), 4),
        "I_over_B_mean_of_key_ratios": round(float(np.mean(ib[bb > 0] / bb[bb > 0])), 4),
        "C_over_I_ratio_of_sums": round(float(cb.sum() / ib.sum()), 4),
        "note": "two estimands are reported; v1 used the mean of per-key ratios (about 0.16)",
    }
    (RUN / "breakdown.json").write_text(json.dumps(out, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps(out, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
