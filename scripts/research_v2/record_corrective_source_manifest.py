#!/usr/bin/env python3
"""Record current source manifest + environment freeze for Prompt 04 continuation."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

TRACKED_GLOBS = [
    "src/race_casablanca/policies/*.py",
    "src/race_casablanca/sim/environment.py",
    "src/race_casablanca/sim/policy_api.py",
    "src/race_casablanca/coordination/*.py",
    "src/race_casablanca/exact/*.py",
    "src/race_casablanca/marl/staging.py",
    "src/race_casablanca/marl/seed_banks.py",
    "scripts/research_v2/eval_dev_pilot.py",
    "scripts/research_v2/eval_mechanism_variants.py",
    "scripts/research_v2/eval_charging_study.py",
    "tests/research_v2/test_corrective_*.py",
    "tests/research_v2/test_corrective_tiny_mechanism_suite.py",
]


def _sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _git(*args: str) -> str:
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return (r.stdout or "").strip()


def main() -> int:
    files: dict[str, str] = {}
    for pattern in TRACKED_GLOBS:
        for p in sorted(ROOT.glob(pattern)):
            if p.is_file():
                rel = p.relative_to(ROOT).as_posix()
                files[rel] = _sha_file(p)
    freeze = ROOT / "reports/research_v2/environment_freeze.txt"
    freeze_sha = _sha_file(freeze) if freeze.exists() else None
    out = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "git_head": _git("rev-parse", "HEAD"),
        "git_branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
        "git_status_short": _git("status", "--short"),
        "dirty": bool(_git("status", "--porcelain")),
        "python": sys.version,
        "environment_freeze_sha256": freeze_sha,
        "n_files": len(files),
        "files": files,
        "aggregate_sha256": hashlib.sha256(
            json.dumps(files, sort_keys=True).encode("utf-8")
        ).hexdigest(),
    }
    dest = ROOT / "reports/research_v2/corrective/snapshots/corrective_source_hashes_continuation.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("git_head", "git_branch", "dirty", "n_files", "aggregate_sha256")}, indent=2))
    print(f"wrote {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
