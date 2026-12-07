#!/usr/bin/env python3
"""Paired analysis of the DEC-learned candidate J on the Stage 02 development bank.

Reads:
  stage02_dev_J_v1/rows.json           (J, 5 training seeds x 96 scenario keys)
  stage02_dev_pilot_v2/rows.json       (A, B, C, D, E, I on the same 96 keys)

Estimand: J minus a comparator, averaged over the five training seeds and the 96 scenario
keys. Uncertainty uses a crossed bootstrap: training seeds and scenario keys are resampled
independently (10,000 draws, seed 0). The comparators are deterministic given the key, so
they are not resampled as training replicates.

Writes stage02_dev_J_v1/analysis.json.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "data/casablanca/online_results/research_v2"
J_RUN = RUNS / "stage02_dev_J_v1"
V2_RUN = RUNS / "stage02_dev_pilot_v2"
COMPARATORS = [
    "v2_I_dec_rule",
    "v2_A_no_comm",
    "v2_B_full_comm",
    "v2_C_random_matched",
    "v2_D_urgency_gate",
    "v2_E_event",
]
N_BOOT = 10_000


def _key(r: dict) -> tuple:
    return (r["regime"], int(r["episode_index"]), float(r["delay_s"]))


def _crossed_ci(diff: np.ndarray, rng: np.random.Generator) -> tuple[float, float]:
    """diff[s, k] = J_s,k - X_k. Resample seeds and keys independently."""
    S, K = diff.shape
    means = np.empty(N_BOOT)
    for b in range(N_BOOT):
        si = rng.integers(0, S, size=S)
        ki = rng.integers(0, K, size=K)
        means[b] = diff[np.ix_(si, ki)].mean()
    return float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def main() -> int:
    J = json.loads((J_RUN / "rows.json").read_text(encoding="utf-8"))
    V2 = json.loads((V2_RUN / "rows.json").read_text(encoding="utf-8"))
    v2 = {}
    for r in V2:
        if r.get("ok") and r["method_id"] in COMPARATORS:
            v2[(r["method_id"], _key(r))] = r
    keys = sorted({_key(r) for r in J})
    seeds = sorted({int(r["seed"]) for r in J})
    jmap = {(int(r["seed"]), _key(r)): r for r in J}

    def jarr(field: str) -> np.ndarray:
        return np.array([[float(jmap[(s, k)][field]) for k in keys] for s in seeds])

    def xarr(method: str, field: str) -> np.ndarray:
        return np.array([float(v2[(method, k)][field]) for k in keys])

    j_ot = jarr("on_time_rate_all")
    j_by = jarr("n_bid_bytes")

    summary: dict = {
        "schema_version": "research_v2.stage02_dev_J_analysis.v1",
        "decision": "DC-02 / DC-02a",
        "n_seeds": len(seeds),
        "n_keys": len(keys),
        "per_seed": {},
        "comparators": {},
        "note": "crossed bootstrap over (seeds, keys); comparators are deterministic per key",
    }
    for i, s in enumerate(seeds):
        summary["per_seed"][str(s)] = {
            "mean_ot": float(j_ot[i].mean()),
            "mean_bytes": float(j_by[i].mean()),
        }
    summary["J_pooled"] = {
        "mean_ot": float(j_ot.mean()),
        "mean_bytes": float(j_by.mean()),
        "across_seed_sd_ot": float(j_ot.mean(axis=1).std(ddof=1)),
    }

    rng = np.random.default_rng(0)
    for m in COMPARATORS:
        x_ot = xarr(m, "on_time_rate_all")
        x_by = xarr(m, "n_bid_bytes")
        diff = j_ot - x_ot[None, :]
        lo, hi = _crossed_ci(diff, rng)
        summary["comparators"][m] = {
            "J_minus_ot_pp": round(float(diff.mean()) * 100, 3),
            "ci95_pp": [round(lo * 100, 3), round(hi * 100, 3)],
            "comparator_mean_ot": round(float(x_ot.mean()), 5),
            "comparator_mean_bytes": round(float(x_by.mean()), 1),
            "J_over_comparator_bytes_ratio_of_sums": round(float(j_by.sum() / x_by.sum() / len(seeds)), 4)
            if x_by.sum() > 0
            else None,
        }
    out = J_RUN / "analysis.json"
    out.write_text(json.dumps(summary, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
