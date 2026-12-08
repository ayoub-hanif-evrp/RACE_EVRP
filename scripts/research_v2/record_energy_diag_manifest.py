#!/usr/bin/env python3
"""Source + result manifest for energy_diag_v1."""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILES = [
    "scripts/research_v2/eval_energy_diagnostic.py",
    "src/race_casablanca/exact/energy_opportunity_cases.py",
    "src/race_casablanca/marl/seed_banks.py",
    "src/race_casablanca/sim/environment.py",
    "src/race_casablanca/policies/race_cooperative.py",
    "reports/research_v2/pivot/ENERGY_DIAGNOSTIC_PROTOCOL_FROZEN.json",
]


def main() -> int:
    files = {
        p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest()
        for p in FILES
        if (ROOT / p).is_file()
    }
    rows = ROOT / "data/casablanca/online_results/research_v2/energy_diag_v1/rows.json"
    out = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "git_head": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "files": files,
        "rows_sha256": hashlib.sha256(rows.read_bytes()).hexdigest()
        if rows.is_file()
        else None,
        "aggregate_sha256": hashlib.sha256(
            json.dumps(files, sort_keys=True).encode()
        ).hexdigest(),
    }
    dest = ROOT / "reports/research_v2/pivot/snapshots/energy_diag_v1_manifest.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
