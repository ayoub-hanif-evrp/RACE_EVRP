#!/usr/bin/env python3
"""Canonical research_v2 runner skeleton (Stage 01).

Idempotent job keys; writes under data/casablanca/online_results/research_v2/<run_id>/.
Does not touch confirmatory split materialization.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def _git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
    except Exception:
        return "UNKNOWN"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, default=ROOT / "configs/research_v2/split_protocol.json")
    p.add_argument("--split", choices=["dev", "val"], required=True, help="confirmatory forbidden in Stage 01/02 runners")
    p.add_argument("--run-id", required=True)
    p.add_argument("--resume", action="store_true")
    args = p.parse_args(argv)

    if not args.config.is_file():
        print(f"FAIL: missing config {args.config}", file=sys.stderr)
        return 2

    out = ROOT / "data/casablanca/online_results/research_v2" / args.run_id
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = out / "run_manifest.json"
    if manifest_path.exists() and not args.resume:
        print(f"FAIL: run_id exists ({manifest_path}); use --resume", file=sys.stderr)
        return 3

    manifest = {
        "schema_version": "research_v2.run_manifest.v1",
        "run_id": args.run_id,
        "split": args.split,
        "config": str(args.config).replace("\\", "/"),
        "config_sha256": _sha256_file(args.config),
        "git_head": _git_head(),
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "initialized",
        "note": "Stage 01 skeleton — no confirmatory evaluation; no policy training here.",
    }
    tmp = out / "run_manifest.json.tmp"
    tmp.write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding="utf-8")
    tmp.replace(manifest_path)
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
