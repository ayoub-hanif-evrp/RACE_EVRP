#!/usr/bin/env python3
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "research_v2"))
import eval_race_aeoc as E
E.CONDITIONS = [
    c for c in E.CONDITIONS if c["name"] in ("nominal", "stressed_energy", "slow_charge")
]
sys.argv = [
    "eval_race_aeoc.py",
    "--phase", "final",
    "--n-base", "30",
    "--workers", "3",
    "--incumbent", "0.3",
    "--out", str(ROOT / "data/casablanca/online_results/research_v2/aeoc_final_v1"),
]
raise SystemExit(E.main())
