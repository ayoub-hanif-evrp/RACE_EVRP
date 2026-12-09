#!/usr/bin/env python3
"""Lean RACE-EO development matrix (post-refinement)."""
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "research_v2"))
import eval_race_eo_dev as E

E.FULL_METHODS = [
    "greedy_fixed_0.3",
    "greedy_fixed_0.5",
    "greedy_fixed_0.7",
    "greedy_min_required",
    "adaptive_headroom",
    "sf_rh",
    "central_rh",
    "race_postdecision",
    "eo_det",
    "eo_ant",
    "eo_ablate_local",
    "eo_ablate_no_adapt_target",
]
sys.argv = [
    "eval_race_eo_dev.py",
    "--phase", "full",
    "--n-base", "6",
    "--out", str(ROOT / "data/casablanca/online_results/research_v2/eo_dev_full_v3"),
]
raise SystemExit(E.main())
