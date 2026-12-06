#!/usr/bin/env python3
"""Verify research_v2 stage gates and regression suites."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stage", type=int, choices=[1, 2, 3], required=True)
    args = p.parse_args(argv)
    rc = 0
    if args.stage >= 1:
        r = subprocess.run(
            [sys.executable, str(ROOT / "scripts/research_v2/validate_stage01_gates.py")],
            cwd=ROOT,
        )
        rc = max(rc, r.returncode)
        r2 = subprocess.run(
            [sys.executable, "-m", "pytest", "tests/research_v2", "-q", "--tb=line"],
            cwd=ROOT,
            env={**dict(**{k: v for k, v in __import__("os").environ.items()}), "PYTHONPATH": str(ROOT / "src")},
        )
        rc = max(rc, r2.returncode)
    if args.stage >= 2:
        gate = ROOT / "reports/research_v2/stage02_gate.json"
        if not gate.is_file():
            print("FAIL: missing stage02_gate.json")
            return 1
        g = json.loads(gate.read_text(encoding="utf-8"))
        print(f"stage02 route={g.get('route')} ready={g.get('ready_for_stage03')}")
        required = [
            "reports/research_v2/NOVELTY_MATRIX.md",
            "reports/research_v2/METHOD_FORMULATION.md",
            "reports/research_v2/DEVELOPMENT_RESULTS.md",
            "configs/research_v2/method_registry.json",
            "src/race_casablanca/policies/dec_rule.py",
        ]
        for rel in required:
            if not (ROOT / rel).is_file():
                print(f"FAIL: missing {rel}")
                rc = 1
    if args.stage >= 3:
        g = json.loads((ROOT / "reports/research_v2/stage02_gate.json").read_text(encoding="utf-8"))
        if not g.get("ready_for_stage03"):
            print("FAIL: Stage 02 not READY_FOR_STAGE03 — refusing Stage 03 verify")
            return 1
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
