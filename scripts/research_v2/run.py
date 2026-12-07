#!/usr/bin/env python3
"""Canonical research_v2 runner (Stage 01).

Jobs come from a JSON jobs file (default ``configs/research_v2/stage01_jobs.json``). Each job has a
deterministic key ``sha256(canonical_json({"job": job, "config_sha256": ...}))``.

* Each job writes one record ``<out>/jobs/<key>.json`` (atomic write: temp file, then rename).
* ``--resume`` skips jobs whose record has ``status == "ok"`` and never overwrites them. Missing and failed
  jobs are executed again.
* A job that raises, or whose checks return ``ok = false``, is recorded as ``failed`` with the exception
  type, message and traceback (or the failed check list).
* The run manifest ``<out>/run_manifest.json`` lists planned, completed, failed and skipped jobs, the config
  hash, the git HEAD and the Python version.

The confirmatory namespace is refused. Stage 01 implements only the ``c3_replay`` job kind on the ``dev``
namespace. Outputs go to ``data/casablanca/online_results/research_v2/<run_id>/``.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import platform
import subprocess
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_JOBS = ROOT / "configs/research_v2/stage01_jobs.json"
RESULTS_ROOT = ROOT / "data/casablanca/online_results/research_v2"
FORBIDDEN_SPLITS = {"confirmatory", "locked_final", "val"}  # val has no Stage-01 job kind yet


def canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def job_key(job: dict[str, Any], config_sha256: str) -> str:
    return sha256_bytes(canonical({"job": job, "config_sha256": config_sha256}).encode("utf-8"))


def atomic_write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def _git_head() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "UNKNOWN"


def expand_jobs(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """Expand the jobs file into one canonical job dict per (regime, method, delay)."""
    if spec.get("job_kind") != "c3_replay":
        raise ValueError(f"unsupported job_kind {spec.get('job_kind')!r} (Stage 01 supports c3_replay)")
    if spec.get("split") in FORBIDDEN_SPLITS or spec.get("split") != "dev":
        raise ValueError(f"split {spec.get('split')!r} is not permitted in the Stage 01 runner")
    jobs = []
    for regime in spec["regimes"]:
        for method_id in spec["methods"]:
            for delay_s in spec["delays_s"]:
                jobs.append(
                    {
                        "kind": "c3_replay",
                        "split": "dev",
                        "regime": str(regime),
                        "method_id": str(method_id),
                        "delay_s": float(delay_s),
                        "master_seed": int(spec["master_seed"]),
                        "n_vehicles": int(spec["n_vehicles"]),
                        "soc": float(spec["soc"]),
                    }
                )
    return jobs


def run_jobs(
    jobs: list[dict[str, Any]],
    *,
    config_sha256: str,
    out_dir: Path,
    executor: Callable[[dict[str, Any]], dict[str, Any]],
    resume: bool,
) -> dict[str, Any]:
    """Execute jobs with idempotent records. Returns the counts and per-job status."""
    jobs_dir = out_dir / "jobs"
    jobs_dir.mkdir(parents=True, exist_ok=True)
    counts = {"planned": len(jobs), "ok": 0, "failed": 0, "skipped_resumed": 0, "executed": 0}
    per_job = []
    for job in jobs:
        key = job_key(job, config_sha256)
        rec_path = jobs_dir / f"{key}.json"
        if resume and rec_path.exists():
            prev = json.loads(rec_path.read_text(encoding="utf-8"))
            if prev.get("status") == "ok":
                counts["skipped_resumed"] += 1
                counts["ok"] += 1
                per_job.append({"key": key, "status": "ok", "source": "resumed"})
                continue
        t0 = datetime.now(timezone.utc)
        counts["executed"] += 1
        try:
            result = executor(job)
            status = "ok" if bool(result.get("ok")) else "failed"
            record = {"key": key, "job": job, "status": status, "result": result}
            if status == "failed":
                record["error"] = {"type": "CheckFailed", "message": "job checks returned ok=false"}
        except Exception as exc:  # noqa: BLE001 - failures must be recorded, not hidden
            status = "failed"
            record = {
                "key": key,
                "job": job,
                "status": status,
                "error": {
                    "type": type(exc).__name__,
                    "message": str(exc),
                    "traceback": traceback.format_exc(),
                },
            }
        record["started_utc"] = t0.isoformat()
        record["finished_utc"] = datetime.now(timezone.utc).isoformat()
        atomic_write_json(rec_path, record)
        counts["ok" if status == "ok" else "failed"] += 1
        per_job.append({"key": key, "status": status, "source": "executed"})
    return {"counts": counts, "jobs": per_job}


_CACHE: dict[str, Any] = {}


def _load_smoke():
    spec = importlib.util.spec_from_file_location("smoke_replay_casablanca", ROOT / "scripts/research_v2/smoke_replay_casablanca.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # also puts scripts/research_v2 on sys.path (for eval_dev_pilot)
    return mod


def c3_executor(job: dict[str, Any]) -> dict[str, Any]:
    """One C3 job: simulate, export the trace, validate it independently and check ledger identities."""
    smoke = _load_smoke()
    from eval_dev_pilot import _dev_seed, _make_policy, _stable_u32  # type: ignore[import-not-found]
    from race_casablanca.marl.episode_sampler import ProceduralEpisodeGenerator
    from race_casablanca.sim.trace_replay import validate_trace

    if "gen" not in _CACHE:
        _CACHE["gen"] = ProceduralEpisodeGenerator.from_release(load_network=True)
    gen = _CACHE["gen"]
    seed = _dev_seed(job["master_seed"], job["regime"], 0)
    episode = gen.make_episode(
        regime=job["regime"], seed=seed, n_vehicles=int(job["n_vehicles"]), master_seed=job["master_seed"],
        episode_index=0, energy_binding=False, seed_bank="research_v2/dev",
    )
    spread = job["regime"] == "conflict_dense"
    episode["spread_vehicles"] = spread
    sim = smoke._sim_for(
        episode,
        method_id=job["method_id"],
        policy=_make_policy(job["method_id"]),
        soc=float(job["soc"]),
        delay_s=float(job["delay_s"]),
        seed=seed + _stable_u32(job["method_id"], float(job["delay_s"])) % 997,
        spread=spread,
    )
    metrics = sim.run().to_dict()
    export = sim.replay_export()
    rep = validate_trace(
        requests=export["requests"],
        events=export["events"],
        fleet_init=export["fleet_init"],
        usable_battery_kwh=float(sim.energy.battery_kwh_max),
    )
    ident = smoke._ledger_identities(sim)
    identities_equal = all(c["equal"] for c in ident["checks"].values())
    served_agrees = int(metrics["n_served"]) == int(rep.n_served)
    ok = bool(rep.ok) and identities_equal and bool(ident["conservation_ok"]) and served_agrees
    return {
        "ok": ok,
        "validator_ok": bool(rep.ok),
        "validator_violations": [v.code for v in rep.violations],
        "n_served": int(rep.n_served),
        "n_on_time": int(rep.n_on_time),
        "ledger_identities_equal": identities_equal,
        "conservation_ok": bool(ident["conservation_ok"]),
        "served_agrees_with_sim": served_agrees,
        "trace_sha256": sha256_bytes(
            json.dumps(export, sort_keys=True, separators=(",", ":"), allow_nan=False, default=str).encode("utf-8")
        ),
        "seed": int(seed),
    }


EXECUTORS = {"c3_replay": c3_executor}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--jobs-file", type=Path, default=DEFAULT_JOBS)
    p.add_argument("--split", choices=["dev"], required=True, help="only the dev namespace is runnable in Stage 01")
    p.add_argument("--run-id", required=True)
    p.add_argument("--resume", action="store_true", help="skip successful jobs; rerun missing or failed jobs")
    args = p.parse_args(argv)

    if not args.jobs_file.is_file():
        print(f"FAIL: missing jobs file {args.jobs_file}", file=sys.stderr)
        return 2
    config_sha256 = sha256_file(args.jobs_file)
    spec = json.loads(args.jobs_file.read_text(encoding="utf-8"))
    if spec.get("split") != args.split:
        print(f"FAIL: --split {args.split} does not match jobs file split {spec.get('split')!r}", file=sys.stderr)
        return 2
    jobs = expand_jobs(spec)
    out = RESULTS_ROOT / args.run_id
    manifest_path = out / "run_manifest.json"
    if manifest_path.exists() and not args.resume:
        print(f"FAIL: run_id exists ({manifest_path}); use --resume", file=sys.stderr)
        return 3

    executor = EXECUTORS[spec["job_kind"]]
    t0 = datetime.now(timezone.utc)
    summary = run_jobs(jobs, config_sha256=config_sha256, out_dir=out, executor=executor, resume=args.resume)
    counts = summary["counts"]
    manifest = {
        "schema_version": "research_v2.run_manifest.v2",
        "run_id": args.run_id,
        "split": args.split,
        "job_kind": spec["job_kind"],
        "jobs_file": args.jobs_file.resolve().relative_to(ROOT).as_posix(),
        "config_sha256": config_sha256,
        "git_head": _git_head(),
        "python": platform.python_version(),
        "counts": counts,
        "status": "complete" if counts["failed"] == 0 else "incomplete",
        "started_utc": t0.isoformat(),
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "jobs": summary["jobs"],
        "note": "Stage 01 runner. Dev namespace only; no confirmatory or locked evaluation.",
    }
    atomic_write_json(manifest_path, manifest)
    print(json.dumps({"run_id": args.run_id, "status": manifest["status"], "counts": counts}, indent=2))
    return 0 if counts["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
