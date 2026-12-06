#!/usr/bin/env python3
"""Validate research_v2 stage-01 gate JSON and required artifact files.

Loads ``reports/research_v2/stage01_gate.json`` and checks that every listed
artifact path exists. Exit code 1 on any missing file or malformed gate.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


# Mandatory handoff documents (Prompt 01 §10), relative to repo root.
REQUIRED_REPORTS = (
    "reports/research_v2/AUDIT_REGISTER.md",
    "reports/research_v2/FORMULATION_AND_INFORMATION_CONTRACT.md",
    "reports/research_v2/PHYSICAL_VALIDATION.md",
    "reports/research_v2/COMMUNICATION_ACCOUNTING.md",
    "reports/research_v2/DATA_AND_SPLIT_PROTOCOL.md",
    "reports/research_v2/LITERATURE_REGISTER.md",
    "reports/research_v2/HISTORICAL_ARTIFACT_INDEX.md",
    "reports/research_v2/REPRODUCTION.md",
    "reports/research_v2/STAGE01_HANDOFF.md",
    "reports/research_v2/stage01_gate.json",
)

REQUIRED_CONFIGS = (
    "configs/research_v2/split_protocol.json",
)


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _as_paths(raw) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, dict):
        out: list[str] = []
        for v in raw.values():
            out.extend(_as_paths(v))
        return out
    if isinstance(raw, (list, tuple)):
        out = []
        for item in raw:
            if isinstance(item, str):
                out.append(item)
            elif isinstance(item, dict):
                for key in ("path", "file", "artifact", "evidence"):
                    if key in item and isinstance(item[key], str):
                        out.append(item[key])
                        break
                else:
                    out.extend(_as_paths(item))
            else:
                out.extend(_as_paths(item))
        return out
    return []


def collect_artifact_refs(gate: dict) -> list[str]:
    refs: list[str] = []
    for key in (
        "artifacts",
        "required_artifacts",
        "evidence",
        "evidence_paths",
        "files",
        "reports",
    ):
        refs.extend(_as_paths(gate.get(key)))
    gates = gate.get("gates") or gate.get("correctness_gates") or {}
    if isinstance(gates, dict):
        for g in gates.values():
            if isinstance(g, dict):
                for key in ("evidence", "artifacts", "paths", "files"):
                    refs.extend(_as_paths(g.get(key)))
    # Deduplicate preserving order
    seen: set[str] = set()
    out: list[str] = []
    for r in refs:
        r = r.replace("\\", "/").strip()
        if not r or r in seen:
            continue
        seen.add(r)
        out.append(r)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Repository root (default: inferred from script location)",
    )
    parser.add_argument(
        "--gate",
        type=Path,
        default=None,
        help="Path to stage01_gate.json (default: reports/research_v2/stage01_gate.json)",
    )
    args = parser.parse_args(argv)
    root = (args.root or _repo_root()).resolve()
    gate_path = (args.gate or (root / "reports" / "research_v2" / "stage01_gate.json")).resolve()

    missing: list[str] = []
    errors: list[str] = []

    if not gate_path.is_file():
        print(f"FAIL: missing gate file {gate_path}")
        return 1

    try:
        gate = json.loads(gate_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"FAIL: invalid JSON in {gate_path}: {exc}")
        return 1

    if not isinstance(gate, dict):
        print("FAIL: stage01_gate.json root must be an object")
        return 1

    for rel in REQUIRED_REPORTS + REQUIRED_CONFIGS:
        p = root / rel
        if not p.is_file():
            missing.append(rel)

    for rel in collect_artifact_refs(gate):
        p = Path(rel)
        if not p.is_absolute():
            p = root / rel
        if not p.exists():
            missing.append(rel)

    if missing:
        print("FAIL: missing required artifacts:")
        for m in missing:
            print(f"  - {m}")
        return 1

    print(f"PASS: stage01 gate OK ({gate_path.relative_to(root).as_posix()})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
