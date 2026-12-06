#!/usr/bin/env python3
"""Write immutable confirmatory freeze manifest from clean git tree."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

TRACKED_HASH_PATHS = [
    "src/race_casablanca/policies/dec_rule.py",
    "src/race_casablanca/marl/staging.py",
    "src/race_casablanca/marl/seed_banks.py",
    "src/race_casablanca/sim/environment.py",
    "scripts/research_v2/eval_dev_pilot.py",
    "configs/research_v2/final_freeze.json",
    "reports/research_v2/CONFIRMATORY_PROTOCOL.md",
    "reports/research_v2/stage02_gate.json",
]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, default=ROOT / "configs/research_v2/final_freeze.json")
    args = p.parse_args()
    status = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True)
    # Allow only freeze output file dirty after write; require clean before.
    dirty = [ln for ln in status.splitlines() if ln.strip()]
    # Ignore untracked freeze output if present
    dirty = [ln for ln in dirty if "final_freeze_manifest.json" not in ln]
    if dirty:
        print("FAIL: working tree not clean; refuse freeze:")
        print("\n".join(dirty[:20]))
        return 2
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    hashes = {}
    for rel in TRACKED_HASH_PATHS:
        path = ROOT / rel
        if not path.is_file():
            print(f"FAIL: missing {rel}")
            return 3
        hashes[rel] = _sha(path)
    manifest = {
        **cfg,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "git_head": head,
        "source_sha256": hashes,
        "status": "FROZEN",
        "external_preregistration": False,
        "disclosure": "Internal prospective freeze only; no independent custodian salt.",
    }
    out = ROOT / "configs/research_v2/final_freeze_manifest.json"
    out.write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding="utf-8")
    reports = ROOT / "reports/research_v2/final_freeze_manifest.json"
    reports.write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps({"git_head": head, "out": str(out)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
