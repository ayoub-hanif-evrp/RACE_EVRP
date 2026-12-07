#!/usr/bin/env python3
"""Validate the research_v2 Stage-01 gate file, its evidence and recorded hashes.

Checks (any violation -> exit 1):

* ``schema_version`` is present and gates ``C1`` ... ``C6`` all exist;
* each gate status is one of ``PASS``, ``FAIL``, ``BLOCKED``, ``NOT_RUN``;
* ``PASS`` requires a non-empty exact ``command``, ``exit_status == 0``, a non-empty
  ``evidence`` list whose paths exist, and an ``explanation``;
* any non-PASS status requires an ``explanation``; a non-zero ``exit_status`` is never PASS;
* every required report/config and every listed artifact exists;
* every SHA-256 recorded in ``artifact_sha256`` matches the file on disk.

Stage 01 counts as passed only if every gate is ``PASS`` (otherwise the script prints
``STAGE01 NOT PASSED`` and exits 1). Use ``--allow-open`` to validate structure only.

Modes:

* ``--run-commands``: execute each gate's ``command`` from the repository root, write the
  combined output to ``reports/research_v2/logs/<gate>.log``, and set ``exit_status``,
  ``status`` (PASS iff exit 0, else FAIL) and ``run_utc`` in the gate file.
* ``--record-hashes``: write the SHA-256 of every evidence/report/artifact file (and of the
  command logs) into ``artifact_sha256``. The gate file itself is never hashed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


# Mandatory handoff documents (Prompt 01 section 10), relative to repo root.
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

REQUIRED_GATES = ("C1", "C2", "C3", "C4", "C5", "C6")
VALID_STATUSES = ("PASS", "FAIL", "BLOCKED", "NOT_RUN")
LOG_DIR = "reports/research_v2/logs"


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


def _norm(path: str) -> str:
    return path.replace("\\", "/").strip()


def collect_artifact_refs(gate: dict) -> list[str]:
    """Top-level artifact lists plus every per-gate evidence path, de-duplicated in order."""
    refs: list[str] = []
    for key in ("artifacts", "required_artifacts", "evidence", "evidence_paths", "files", "reports"):
        refs.extend(_as_paths(gate.get(key)))
    gates = gate.get("gates") or {}
    if isinstance(gates, dict):
        for g in gates.values():
            if isinstance(g, dict):
                for key in ("evidence", "artifacts", "paths", "files"):
                    refs.extend(_as_paths(g.get(key)))
    seen: set[str] = set()
    out: list[str] = []
    for r in refs:
        r = _norm(r)
        if r and r not in seen:
            seen.add(r)
            out.append(r)
    return out


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _gate_errors(gid: str, g: dict, root: Path) -> list[str]:
    errs: list[str] = []
    status = g.get("status")
    if status not in VALID_STATUSES:
        return [f"{gid}: status {status!r} not in {VALID_STATUSES}"]
    if status != "PASS" and not str(g.get("explanation", "")).strip():
        errs.append(f"{gid}: {status} gate needs an explanation")
    if status == "PASS":
        cmd = g.get("command")
        if not isinstance(cmd, str) or not cmd.strip():
            errs.append(f"{gid}: PASS needs a non-empty command")
        ex = g.get("exit_status")
        if not isinstance(ex, int) or isinstance(ex, bool):
            errs.append(f"{gid}: PASS needs integer exit_status")
        elif ex != 0:
            errs.append(f"{gid}: PASS with non-zero exit_status {ex}")
        ev = _as_paths(g.get("evidence"))
        if not ev:
            errs.append(f"{gid}: PASS needs non-empty evidence")
        for rel in ev:
            if not (root / _norm(rel)).exists():
                errs.append(f"{gid}: evidence missing {rel}")
        if not str(g.get("explanation", "")).strip():
            errs.append(f"{gid}: PASS needs an explanation")
    return errs


def resolve_gate_key(gates: dict, short: str) -> str:
    """Map a short id such as ``C1`` to its gate key (``C1`` or ``C1_information``)."""
    for key in gates:
        if key == short or key.startswith(short + "_"):
            return key
    raise KeyError(f"gate {short} missing")


def run_commands(gate: dict, root: Path, ids: tuple[str, ...]) -> None:
    """Execute each gate's command, capture logs, and update status/exit_status in place."""
    log_dir = root / LOG_DIR
    log_dir.mkdir(parents=True, exist_ok=True)
    for short in ids:
        key = resolve_gate_key(gate["gates"], short)
        g = gate["gates"][key]
        cmd = g.get("command")
        if not isinstance(cmd, str) or not cmd.strip():
            g["status"], g["exit_status"] = "NOT_RUN", None
            continue
        proc = subprocess.run(
            cmd, shell=True, cwd=str(root), capture_output=True, text=True,
            encoding="utf-8", errors="replace",
        )
        log_rel = f"{LOG_DIR}/{key}.log"
        (root / log_rel).write_text(
            f"$ {cmd}\n# exit_status={proc.returncode}\n\n--- stdout ---\n{proc.stdout}\n--- stderr ---\n{proc.stderr}\n",
            encoding="utf-8",
        )
        g["exit_status"] = int(proc.returncode)
        g["status"] = "PASS" if proc.returncode == 0 else "FAIL"
        g["run_utc"] = datetime.now(timezone.utc).isoformat()
        g["log"] = log_rel
        print(f"ran {key}: exit={proc.returncode} status={g['status']}")


def capture_environment(root: Path) -> dict:
    """Record the interpreter and compare the live ``pip freeze`` with the committed freeze file."""
    import platform

    proc = subprocess.run(
        [sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True,
        encoding="utf-8", errors="replace", cwd=str(root),
    )
    live = {ln.strip() for ln in proc.stdout.splitlines() if "==" in ln}
    freeze_path = root / "reports/research_v2/environment_freeze.txt"
    # The freeze file may start with a UTF-8 byte-order mark; strip it before parsing.
    text = freeze_path.read_text(encoding="utf-8-sig")
    pinned = {ln.strip().lstrip("\ufeff") for ln in text.splitlines() if "==" in ln}
    return {
        "python_executable": sys.executable,
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "pip_freeze_lines": len(live),
        "pip_freeze_sha256": hashlib.sha256("\n".join(sorted(live)).encode("utf-8")).hexdigest(),
        "pinned_freeze_file": freeze_path.relative_to(root).as_posix(),
        "pinned_lines": len(pinned),
        "pinned_lines_exact_match": len(pinned & live),
        "pinned_lines_missing_in_live": sorted(pinned - live),
        "live_lines_not_pinned": sorted(live - pinned),
        "pip_freeze_exit_status": int(proc.returncode),
        "captured_utc": datetime.now(timezone.utc).isoformat(),
    }


def record_hashes(gate: dict, root: Path) -> None:
    """Record SHA-256 of every referenced file plus the command logs (never the gate file)."""
    paths: list[str] = []
    paths.extend(REQUIRED_REPORTS + REQUIRED_CONFIGS)
    paths.extend(collect_artifact_refs(gate))
    for g in (gate.get("gates") or {}).values():
        if isinstance(g, dict) and g.get("log"):
            paths.append(g["log"])
    out: dict[str, str] = {}
    for rel in dict.fromkeys(_norm(p) for p in paths):
        if rel == "reports/research_v2/stage01_gate.json":
            continue
        p = root / rel
        if p.is_file():
            out[rel] = _sha256(p)
    gate["artifact_sha256"] = out


def check_hashes(gate: dict, root: Path) -> list[str]:
    errs: list[str] = []
    recorded = gate.get("artifact_sha256")
    if recorded is None:
        return errs
    if not isinstance(recorded, dict):
        return ["artifact_sha256 must be an object"]
    for rel, digest in recorded.items():
        p = root / _norm(rel)
        if not p.is_file():
            errs.append(f"hash target missing: {rel}")
        elif _sha256(p) != digest:
            errs.append(f"SHA-256 mismatch: {rel}")
    return errs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=None, help="Repository root (default: inferred)")
    parser.add_argument("--gate", type=Path, default=None, help="Gate JSON path")
    parser.add_argument("--run-commands", action="store_true", help="Execute gate commands and record exit status")
    parser.add_argument("--only", default=None, help="Comma-separated gate ids to run (with --run-commands)")
    parser.add_argument("--record-hashes", action="store_true", help="Record SHA-256 of referenced artifacts")
    parser.add_argument(
        "--capture-environment", action="store_true",
        help="Re-capture the interpreter and pip-freeze comparison without running gate commands",
    )
    parser.add_argument("--allow-open", action="store_true", help="Validate structure without requiring all PASS")
    args = parser.parse_args(argv)

    root = (args.root or _repo_root()).resolve()
    gate_path = (args.gate or (root / "reports" / "research_v2" / "stage01_gate.json")).resolve()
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

    gates = gate.get("gates")
    if not isinstance(gates, dict):
        print("FAIL: gates must be an object")
        return 1

    if args.run_commands or args.record_hashes or args.capture_environment:
        if args.capture_environment and not args.run_commands:
            gate["environment"] = capture_environment(root)
        if args.run_commands:
            ids = tuple(x.strip() for x in args.only.split(",")) if args.only else REQUIRED_GATES
            gate["environment"] = capture_environment(root)
            run_commands(gate, root, ids)
        if args.record_hashes or args.run_commands:
            record_hashes(gate, root)
        gate["validated_utc"] = datetime.now(timezone.utc).isoformat()
        gate_path.write_text(json.dumps(gate, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
        print(f"wrote {gate_path.relative_to(root).as_posix()}")

    if not gate.get("schema_version"):
        errors.append("schema_version missing")
    for gid in REQUIRED_GATES:
        if gid not in gates and not any(k.startswith(gid + "_") for k in gates):
            errors.append(f"gate {gid} missing")
    for name, g in gates.items():
        if not isinstance(g, dict):
            errors.append(f"{name}: gate must be an object")
            continue
        errors.extend(_gate_errors(name, g, root))

    for rel in REQUIRED_REPORTS + REQUIRED_CONFIGS:
        if not (root / rel).is_file():
            errors.append(f"missing required artifact {rel}")
    for rel in collect_artifact_refs(gate):
        p = Path(rel)
        p = p if p.is_absolute() else root / rel
        if not p.exists():
            errors.append(f"missing artifact {rel}")
    errors.extend(check_hashes(gate, root))

    if errors:
        print("FAIL: validation errors:")
        for e in errors:
            print(f"  - {e}")
        return 1

    statuses = {name: g["status"] for name, g in gates.items()}
    all_pass = all(s == "PASS" for s in statuses.values())
    print(f"gate statuses: {statuses}")
    if not all_pass and not args.allow_open:
        print("STAGE01 NOT PASSED (structure valid; some gates are not PASS)")
        return 1
    if all_pass:
        print(f"PASS: stage01 gate OK ({gate_path.relative_to(root).as_posix()})")
    else:
        print(f"OPEN: structure valid; gates not all PASS ({gate_path.relative_to(root).as_posix()})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
