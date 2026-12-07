#!/usr/bin/env python3
"""Archive an auditable record of the uncommitted research_v2 working tree.

Writes two files under ``reports/research_v2/logs/``:

* ``stage01_tracked_changes.patch``: ``git diff --binary HEAD`` for tracked files (exact bytes).
* ``stage01_source_manifest.json``: HEAD, branch, the status digest, and the SHA-256 and size of every
  tracked-modified and untracked research file under the source, script, test, config, report and paper
  trees. Caches, data outputs and the logs directory itself are excluded.

No commit is created and nothing is reset or staged.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOG_DIR = ROOT / "reports/research_v2/logs"
INCLUDE_PREFIXES = (
    "src/",
    "scripts/",
    "tests/",
    "configs/",
    "reports/research_v2/",
    "paper/research_v2/",
    ".github/",
)
INCLUDE_FILES = ("README.md", "NOTICE", "CITATION.cff")
EXCLUDE_PARTS = ("__pycache__", ".pytest_cache", "logs")
# The gate file records this manifest's hash, so it cannot also be hashed inside it.
EXCLUDE_FILES = ("reports/research_v2/stage01_gate.json",)


def _git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout


def _wanted(rel: str) -> bool:
    if rel.endswith(".pyc") or rel in EXCLUDE_FILES:
        return False
    parts = rel.split("/")
    if any(p in EXCLUDE_PARTS for p in parts):
        return False
    return rel in INCLUDE_FILES or rel.startswith(INCLUDE_PREFIXES)


def main() -> int:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    patch = _git("diff", "--binary", "HEAD")
    (LOG_DIR / "stage01_tracked_changes.patch").write_bytes(patch)

    modified = [p for p in _git("diff", "--name-only", "HEAD").decode("utf-8").splitlines() if p]
    untracked = [p for p in _git("ls-files", "--others", "--exclude-standard").decode("utf-8").splitlines() if p]
    rels = sorted({p.replace("\\", "/") for p in modified + untracked if _wanted(p.replace("\\", "/"))})

    files = {}
    for rel in rels:
        path = ROOT / rel
        if path.is_file():
            data = path.read_bytes()
            files[rel] = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
        else:
            files[rel] = {"sha256": None, "bytes": None, "note": "deleted in working tree"}

    status = _git("status", "--porcelain").decode("utf-8")
    manifest = {
        "schema_version": "research_v2.source_manifest.v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "head": _git("rev-parse", "HEAD").decode("utf-8").strip(),
        "branch": _git("rev-parse", "--abbrev-ref", "HEAD").decode("utf-8").strip(),
        "status_porcelain_sha256": hashlib.sha256(status.encode("utf-8")).hexdigest(),
        "tracked_patch": {
            "path": "reports/research_v2/logs/stage01_tracked_changes.patch",
            "sha256": hashlib.sha256(patch).hexdigest(),
            "bytes": len(patch),
        },
        "n_files": len(files),
        "files": files,
        "policy": "Uncommitted work preserved. No commit, reset or push was performed.",
    }
    (LOG_DIR / "stage01_source_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(f"wrote patch ({len(patch)} bytes) and manifest with {len(files)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
