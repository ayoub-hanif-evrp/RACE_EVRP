"""research_v2 Stage 01 runner: deterministic job keys, refused splits, recorded failures, idempotent resume."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

SPEC = {
    "split": "dev",
    "job_kind": "c3_replay",
    "master_seed": 0,
    "n_vehicles": 3,
    "soc": 0.35,
    "regimes": ["baseline", "conflict_dense"],
    "methods": ["v2_A_no_comm", "v2_I_dec_rule"],
    "delays_s": [0.0, 30.0],
}


def _run_mod():
    spec = importlib.util.spec_from_file_location("research_v2_run", ROOT / "scripts/research_v2/run.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_expand_and_job_keys_are_deterministic_and_config_bound():
    r = _run_mod()
    jobs = r.expand_jobs(SPEC)
    assert len(jobs) == 2 * 2 * 2
    keys = [r.job_key(j, "cfg1") for j in jobs]
    assert keys == [r.job_key(j, "cfg1") for j in jobs]
    assert len(set(keys)) == len(keys)
    assert set(keys).isdisjoint({r.job_key(j, "cfg2") for j in jobs})


def test_confirmatory_and_unsupported_jobs_are_refused():
    r = _run_mod()
    with pytest.raises(ValueError):
        r.expand_jobs({**SPEC, "split": "confirmatory"})
    with pytest.raises(ValueError):
        r.expand_jobs({**SPEC, "split": "val"})
    with pytest.raises(ValueError):
        r.expand_jobs({**SPEC, "job_kind": "other"})


def test_failed_job_is_recorded_with_error_and_check_false_is_failed(tmp_path):
    r = _run_mod()
    jobs = r.expand_jobs(SPEC)[:2]

    def boom(job):
        if job is jobs[0]:
            raise RuntimeError("boom")
        return {"ok": False}

    s = r.run_jobs(jobs, config_sha256="c", out_dir=tmp_path, executor=boom, resume=False)
    assert s["counts"]["failed"] == 2 and s["counts"]["ok"] == 0
    recs = [json.loads(p.read_text(encoding="utf-8")) for p in (tmp_path / "jobs").glob("*.json")]
    assert all(rec["status"] == "failed" for rec in recs)
    assert any("boom" in rec["error"]["message"] for rec in recs)
    assert any(rec["error"]["type"] == "CheckFailed" for rec in recs)


def test_resume_skips_successful_jobs_and_retries_only_failed(tmp_path):
    r = _run_mod()
    jobs = r.expand_jobs(SPEC)[:3]
    state = {"fail": True}
    calls: list[int] = []

    def ex(job):
        calls.append(1)
        if state["fail"] and job is jobs[1]:
            raise RuntimeError("transient")
        return {"ok": True}

    s1 = r.run_jobs(jobs, config_sha256="c", out_dir=tmp_path, executor=ex, resume=False)
    assert s1["counts"]["ok"] == 2 and s1["counts"]["failed"] == 1
    state["fail"] = False
    calls.clear()
    s2 = r.run_jobs(jobs, config_sha256="c", out_dir=tmp_path, executor=ex, resume=True)
    assert len(calls) == 1, "only the failed job may be executed again"
    assert s2["counts"]["ok"] == 3 and s2["counts"]["skipped_resumed"] == 2
    assert len(list((tmp_path / "jobs").glob("*.json"))) == 3
