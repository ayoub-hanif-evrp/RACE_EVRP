#!/usr/bin/env python3
"""Analyze Stage-03 confirmatory rows against frozen H1/H2/H3."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def boot_mean(x: list[float], *, n_boot: int = 10000, seed: int = 0):
    d = np.asarray(x, dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(n_boot, len(d)))
    b = d[idx].mean(axis=1)
    return {
        "n": int(len(d)),
        "mean": float(d.mean()),
        "lo": float(np.quantile(b, 0.025)),
        "hi": float(np.quantile(b, 0.975)),
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-id", default="stage03_confirmatory_R_v1")
    p.add_argument(
        "--freeze",
        type=Path,
        default=ROOT / "configs/research_v2/final_freeze_manifest.json",
    )
    args = p.parse_args()
    rows_path = ROOT / "data/casablanca/online_results/research_v2" / args.run_id / "rows.json"
    rows = json.loads(rows_path.read_text(encoding="utf-8"))
    freeze = json.loads(args.freeze.read_text(encoding="utf-8"))
    hyp = freeze["hypotheses"]
    paired: dict[tuple, dict] = defaultdict(dict)
    for r in rows:
        if not r.get("ok"):
            continue
        k = (r["regime"], r["episode_index"], float(r["delay_s"]))
        paired[k][r["method_id"]] = r

    cand = freeze["candidate_method_id"]
    out: dict = {"run_id": args.run_id, "candidate": cand, "hypotheses": {}}

    # H1 I-B
    d_ib = [
        paired[k][cand]["on_time_rate_all"] - paired[k]["v2_B_full_comm"]["on_time_rate_all"]
        for k in paired
        if cand in paired[k] and "v2_B_full_comm" in paired[k]
    ]
    h1 = boot_mean(d_ib)
    h1["pass"] = bool(h1["lo"] > float(hyp["H1_delta"]))
    h1["margin"] = float(hyp["H1_delta"])
    out["hypotheses"]["H1_noninferior_vs_B"] = h1

    # H2 bytes
    ratios = []
    for k, d in paired.items():
        if cand in d and "v2_B_full_comm" in d:
            b = float(d["v2_B_full_comm"]["n_bid_bytes"])
            if b > 0:
                ratios.append(float(d[cand]["n_bid_bytes"]) / b)
    h2 = boot_mean(ratios)
    h2["pass"] = bool(h1["pass"] and h2["hi"] < float(hyp["H2_byte_ratio_max"]))
    h2["threshold"] = float(hyp["H2_byte_ratio_max"])
    out["hypotheses"]["H2_byte_ratio_vs_B"] = h2

    # H3 vs D and E
    h3 = {}
    pvals_like = []
    for other in hyp["H3_require_positive_vs"]:
        d = [
            paired[k][cand]["on_time_rate_all"] - paired[k][other]["on_time_rate_all"]
            for k in paired
            if cand in paired[k] and other in paired[k]
        ]
        st = boot_mean(d)
        st["pass_raw"] = bool(st["lo"] > 0)
        h3[other] = st
        pvals_like.append((other, st["pass_raw"], st))
    # Holm: sort by pass_raw fail first using lo as strength proxy
    ordered = sorted(pvals_like, key=lambda t: t[2]["lo"])
    # Simple Holm on binary CI tests: require both pass
    h3_pass = all(t[1] for t in pvals_like)
    out["hypotheses"]["H3_superior_vs_DE"] = {"contrasts": h3, "pass": h3_pass, "holm_note": "both CIs must exclude 0"}

    # Means
    by_m: dict[str, list] = defaultdict(list)
    for r in rows:
        if r.get("ok"):
            by_m[r["method_id"]].append(r)
    out["by_method"] = {
        m: {
            "n": len(xs),
            "mean_ot": float(np.mean([x["on_time_rate_all"] for x in xs])),
            "mean_bytes": float(np.mean([x["n_bid_bytes"] for x in xs])),
        }
        for m, xs in by_m.items()
    }
    out["gatekeeping"] = {
        "H1": h1["pass"],
        "H2": h2["pass"],
        "H3": h3_pass,
        "overall_primary_pass": bool(h1["pass"] and h2["pass"] and h3_pass),
    }
    out_path = rows_path.parent / "confirmatory_analysis.json"
    out_path.write_text(json.dumps(out, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps(out, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
