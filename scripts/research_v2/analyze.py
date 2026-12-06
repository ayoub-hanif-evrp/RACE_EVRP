#!/usr/bin/env python3
"""Paired bootstrap analysis for research_v2 (scenario-level units)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


def paired_bootstrap_mean_delta(
    a: np.ndarray,
    b: np.ndarray,
    *,
    n_boot: int = 10_000,
    seed: int = 0,
) -> dict:
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if a.shape != b.shape:
        raise ValueError("paired arrays must match")
    n = len(a)
    if n == 0:
        return {"n": 0, "mean_delta": None, "ci_lo": None, "ci_hi": None}
    d = a - b
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_boot, n))
    boots = d[idx].mean(axis=1)
    return {
        "n": int(n),
        "mean_delta": float(d.mean()),
        "ci_lo": float(np.quantile(boots, 0.025)),
        "ci_hi": float(np.quantile(boots, 0.975)),
        "n_boot": int(n_boot),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rows", type=Path, required=True, help="JSON list of {scenario_id, metric_a, metric_b}")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--n-boot", type=int, default=10_000)
    p.add_argument("--seed", type=int, default=0)
    args = p.parse_args(argv)
    rows = json.loads(args.rows.read_text(encoding="utf-8"))
    a = np.array([float(r["metric_a"]) for r in rows], dtype=float)
    b = np.array([float(r["metric_b"]) for r in rows], dtype=float)
    out = paired_bootstrap_mean_delta(a, b, n_boot=args.n_boot, seed=args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
