#!/usr/bin/env python3
"""Train and evaluate the learned DEC gate (candidate J; DC-02 and DC-02a).

Phases (run in this order):
  prepare   Roll out the DEC rule on the training pool (labels for behaviour cloning) and
            check that label mode reproduces the rule exactly on validation items.
  train     Train all five seeds in lock-step through one worker pool. Each seed gets a
            bootstrap behaviour-cloning init, then REINFORCE with a paired baseline. Greedy
            validation is evaluated at fixed checkpoints.
  select    Choose each seed's checkpoint from validation only (predeclared rule).
  dev       Evaluate the selected checkpoints once on the development bank.

Data use: training uses the procedural train bank (seeds 10M-20M). Checkpoint selection uses
research_v2/val (first 10 episodes per regime). research_v2/dev is used only in the dev
phase. The confirmatory bank is not touched.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
import time
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from eval_dev_pilot import _dev_seed, _run_policy, _stable_u32  # noqa: E402
from race_casablanca.marl.seed_banks import episode_train_seed  # noqa: E402
from race_casablanca.policies import DECRulePolicy  # noqa: E402
from race_casablanca.policies.dec_learned import (  # noqa: E402
    DECLearnedPolicy,
    FEATURE_NAMES,
    N_FEATURES,
)

REGIMES = ["baseline", "conflict_dense", "peak_stress", "tight_windows"]
DELAYS = [0.0, 30.0]
TRAIN_CASES_PER_REGIME = 24  # 96 training scenarios -> 192 items with delay
VAL_EPS_SELECTION = 10  # first 10 validation episodes per regime (DC-02a)
DEV_EPS_PER_REGIME = 12  # matches stage02_dev_pilot_v2
SEEDS = [0, 1, 2, 3, 4]

# Registered hyperparameters (DC-02 and DC-02a). Fixed before training.
LAMBDA_BYTES_PER_1E5 = 0.02  # reward = OT - lambda * bytes / 1e5
ADV_SCALE = 0.01
ADV_CLIP = 3.0
BATCH_K = 8  # learned episodes per seed per update
ITERS = 40
LR = 0.5
ANCHOR_MU = 0.01
CHECKPOINTS = [0, 20, 40]
BC_L2 = 1e-3
BC_ITERS = 3000
BC_LR = 0.5
N_WORKERS_DEFAULT = 4

OUT = ROOT / "data/casablanca/online_results/research_v2/stage02_dec_learned_v1"
MASTER = 0  # generator master seed (same as the dev pilot)


def _reward(ot: float, n_bytes: float) -> float:
    return float(ot) - LAMBDA_BYTES_PER_1E5 * float(n_bytes) / 1e5


def _atomic_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, allow_nan=False), encoding="utf-8")
    tmp.replace(path)


# ---------- worker side ----------

_GEN = None


def _init_worker() -> None:
    global _GEN
    from race_casablanca.marl.episode_sampler import ProceduralEpisodeGenerator

    _GEN = ProceduralEpisodeGenerator.from_release(load_network=True)


def _rollout(job: dict) -> dict:
    ep = _GEN.make_episode(
        regime=job["regime"],
        seed=int(job["seed_ep"]),
        n_vehicles=3,
        master_seed=MASTER,
        episode_index=int(job["idx"]),
        energy_binding=False,
        seed_bank=job["bank"],
    )
    delay = float(job["delay"])
    kind = job["kind"]
    if kind == "rule":
        policy = DECRulePolicy(rng_seed=7)
    elif kind == "label":
        policy = DECLearnedPolicy(np.zeros(N_FEATURES), mode="rule_label", rng_seed=7)
    elif kind == "learned":
        policy = DECLearnedPolicy(np.asarray(job["weights"]), mode=job["mode"], rng_seed=7)
    else:
        raise ValueError(kind)
    # DC-C01: exogenous seeds independent of method_id.
    spread = job["regime"] == "conflict_dense"
    staging_mode = "depot_neighbors" if spread else "all_depot"
    staging_seed = (
        0
        if staging_mode == "all_depot"
        else _stable_u32("staging", job["bank"], ep["scenario_id"], staging_mode, 0)
    )
    sim_seed = _stable_u32("sim", int(job["seed_ep"]), delay, 0.0)
    m = _run_policy(
        ep,
        method_id=policy.method_id,
        policy=policy,
        soc=0.35,
        delay_s=delay,
        scenario_seed=int(job["seed_ep"]),
        staging_seed=int(staging_seed),
        sim_seed=int(sim_seed),
        spread=spread,
        bank=job["bank"],
    )
    trace = [
        {"phi": phi.tolist(), "a": int(a), "p": None if p is None else float(p)}
        for phi, a, p in getattr(policy, "trace", [])
    ]
    return {
        "tag": job.get("tag"),
        "bank": job["bank"],
        "regime": job["regime"],
        "idx": int(job["idx"]),
        "delay": delay,
        "kind": kind,
        "ot": float(m["on_time_rate_all"]),
        "bytes": float(m["n_bid_bytes"]),
        "n_served": float(m["n_served"]),
        "n_decisions": len(trace),
        "trace": trace,
    }


# ---------- job builders ----------


def _train_items() -> list[dict]:
    items = []
    for idx in range(TRAIN_CASES_PER_REGIME * len(REGIMES)):
        regime = REGIMES[idx % len(REGIMES)]
        for d in DELAYS:
            items.append(
                {
                    "item_id": len(items),
                    "bank": "train",
                    "regime": regime,
                    "idx": idx,
                    "seed_ep": episode_train_seed(MASTER, idx),
                    "delay": d,
                }
            )
    return items


def _val_items(n_eps: int) -> list[dict]:
    items = []
    for regime in REGIMES:
        for ep in range(n_eps):
            for d in DELAYS:
                items.append(
                    {
                        "bank": "research_v2/val",
                        "regime": regime,
                        "idx": ep,
                        "seed_ep": _dev_seed(MASTER, regime, ep, bank="research_v2/val"),
                        "delay": d,
                    }
                )
    return items


def _dev_items() -> list[dict]:
    items = []
    for regime in REGIMES:
        for ep in range(DEV_EPS_PER_REGIME):
            for d in DELAYS:
                items.append(
                    {
                        "bank": "research_v2/dev",
                        "regime": regime,
                        "idx": ep,
                        "seed_ep": _dev_seed(MASTER, regime, ep, bank="research_v2/dev"),
                        "delay": d,
                    }
                )
    return items


def _key(r: dict) -> tuple:
    return (r["regime"], int(r["idx"]), float(r["delay"]))


# ---------- learning ----------


def _bc_fit(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    w = np.zeros(X.shape[1])
    n = len(y)
    for _ in range(BC_ITERS):
        p = 1.0 / (1.0 + np.exp(-(X @ w)))
        grad = X.T @ (p - y) / n + BC_L2 * w
        w -= BC_LR * grad
    return w


def _bc_accuracy(w: np.ndarray, X: np.ndarray, y: np.ndarray) -> float:
    return float(np.mean(((X @ w) > 0) == (y > 0.5)))


def _eval_val_many(pool: Pool, weights_by_seed: dict[int, np.ndarray]) -> dict[int, dict]:
    val_items = _val_items(VAL_EPS_SELECTION)
    jobs = []
    for s, w in weights_by_seed.items():
        for it in val_items:
            jobs.append(
                {**it, "kind": "learned", "mode": "greedy", "weights": w.tolist(), "tag": s}
            )
    res = pool.map(_rollout, jobs, chunksize=1)
    out: dict[int, dict] = {}
    for s in weights_by_seed:
        rs = [r for r in res if r["tag"] == s]
        rewards = [_reward(r["ot"], r["bytes"]) for r in rs]
        out[s] = {
            "n": len(rs),
            "mean_reward": float(np.mean(rewards)),
            "mean_ot": float(np.mean([r["ot"] for r in rs])),
            "mean_bytes": float(np.mean([r["bytes"] for r in rs])),
        }
    return out


def phase_prepare(workers: int) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    items = _train_items()
    print(f"prepare: {len(items)} training items (label mode = rule decisions)", flush=True)
    with Pool(workers, initializer=_init_worker) as pool:
        res = pool.map(
            _rollout, [{**it, "kind": "label"} for it in items], chunksize=1
        )
        check_items = _val_items(1)[:4]
        label_checks = pool.map(
            _rollout, [{**it, "kind": "label"} for it in check_items], chunksize=1
        )
        rule_checks = pool.map(
            _rollout, [{**it, "kind": "rule"} for it in check_items], chunksize=1
        )
    mismatches = [
        (a["regime"], a["idx"], a["delay"])
        for a, b in zip(label_checks, rule_checks)
        if a["ot"] != b["ot"] or a["bytes"] != b["bytes"]
    ]
    if mismatches:
        raise SystemExit(f"label mode does not reproduce the rule: {mismatches}")

    X_rows, y_rows, item_rows, cache = [], [], [], []
    for it, r in zip(items, res):
        cache.append(
            {
                "item_id": it["item_id"],
                "regime": it["regime"],
                "idx": it["idx"],
                "delay": it["delay"],
                "seed_ep": it["seed_ep"],
                "rule_ot": r["ot"],
                "rule_bytes": r["bytes"],
                "n_decisions": r["n_decisions"],
            }
        )
        for step in r["trace"]:
            X_rows.append(step["phi"])
            y_rows.append(step["a"])
            item_rows.append(it["item_id"])
    X = np.asarray(X_rows, dtype=float)
    y = np.asarray(y_rows, dtype=float)
    item = np.asarray(item_rows, dtype=int)
    np.savez(OUT / "bc_dataset.npz", X=X, y=y, item=item)
    _atomic_json(
        OUT / "train_rule_cache.json",
        {
            "schema_version": "research_v2.dec_learned_train_cache.v1",
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "split": "train",
            "feature_names": list(FEATURE_NAMES),
            "label_equivalence_checked_on": [
                {"regime": it["regime"], "idx": it["idx"], "delay": it["delay"]} for it in check_items
            ],
            "items": cache,
            "n_bc_decisions": int(len(y)),
            "bc_send_rate": float(np.mean(y)) if len(y) else None,
            "bc_dataset_sha256": hashlib.sha256((OUT / "bc_dataset.npz").read_bytes()).hexdigest(),
        },
    )
    print(f"prepare: {len(cache)} items, {len(y)} gate decisions, send rate {np.mean(y):.3f}", flush=True)
    return 0


def _load_cache() -> tuple[list[dict], np.ndarray, np.ndarray, np.ndarray]:
    cache = json.loads((OUT / "train_rule_cache.json").read_text(encoding="utf-8"))
    d = np.load(OUT / "bc_dataset.npz")
    return cache["items"], d["X"], d["y"], d["item"]


def phase_train(workers: int) -> int:
    items, X, y, item_arr = _load_cache()
    rule_R = {it["item_id"]: _reward(it["rule_ot"], it["rule_bytes"]) for it in items}
    train_items = {it["item_id"]: it for it in items}
    st: dict[int, dict] = {}
    for s in SEEDS:
        rng = random.Random(10_000 + s)
        ids = [it["item_id"] for it in items]
        boot = set(rng.choices(ids, k=len(ids)))
        mask = np.isin(item_arr, list(boot))
        w0 = _bc_fit(X[mask], y[mask])
        st[s] = {
            "rng": random.Random(20_000 + s),
            "w0": w0,
            "w": w0.copy(),
            "bc_acc": _bc_accuracy(w0, X, y),
            "bootstrap_unique_items": len(boot),
            "log": [],
            "ckpts": {},
        }
        print(f"seed {s}: BC init, accuracy on all gate decisions {st[s]['bc_acc']:.3f}", flush=True)

    t0 = time.time()
    with Pool(workers, initializer=_init_worker) as pool:
        vals = _eval_val_many(pool, {s: st[s]["w"] for s in SEEDS})
        for s in SEEDS:
            st[s]["ckpts"][0] = {"iteration": 0, "weights": st[s]["w"].tolist(), "val": vals[s]}
        print(f"it 0 val: {[round(vals[s]['mean_reward'], 4) for s in SEEDS]} ({time.time()-t0:.0f}s)", flush=True)

        for it in range(1, ITERS + 1):
            jobs, meta = [], []
            for s in SEEDS:
                for _ in range(BATCH_K):
                    iid = st[s]["rng"].randrange(len(items))
                    it_ = train_items[iid]
                    jobs.append(
                        {
                            "bank": "train",
                            "regime": it_["regime"],
                            "idx": it_["idx"],
                            "seed_ep": it_["seed_ep"],
                            "delay": it_["delay"],
                            "kind": "learned",
                            "mode": "sample",
                            "weights": st[s]["w"].tolist(),
                            "tag": s,
                            "item_id": iid,
                        }
                    )
            res = pool.map(_rollout, jobs, chunksize=1)
            for s in SEEDS:
                grad = np.zeros(N_FEATURES)
                advs, ots, bys, decs = [], [], [], []
                for j, r in zip(jobs, res):
                    if j["tag"] != s:
                        continue
                    R = _reward(r["ot"], r["bytes"])
                    A = float(np.clip((R - rule_R[j["item_id"]]) / ADV_SCALE, -ADV_CLIP, ADV_CLIP))
                    advs.append(A)
                    ots.append(r["ot"])
                    bys.append(r["bytes"])
                    decs.append(r["n_decisions"])
                    if r["trace"]:
                        score = np.zeros(N_FEATURES)
                        for step in r["trace"]:
                            score += (step["a"] - step["p"]) * np.asarray(step["phi"])
                        grad += A * score / len(r["trace"])
                grad = grad / max(1, len(advs))
                grad -= ANCHOR_MU * (st[s]["w"] - st[s]["w0"])
                st[s]["w"] = st[s]["w"] + LR * grad
                st[s]["log"].append(
                    {
                        "iteration": it,
                        "mean_advantage": float(np.mean(advs)),
                        "mean_ot": float(np.mean(ots)),
                        "mean_bytes": float(np.mean(bys)),
                        "mean_decisions": float(np.mean(decs)),
                        "weight_norm": float(np.linalg.norm(st[s]["w"])),
                    }
                )
            print(
                f"it {it}/{ITERS} ({time.time()-t0:.0f}s) mean_adv per seed "
                f"{[round(st[s]['log'][-1]['mean_advantage'], 3) for s in SEEDS]}",
                flush=True,
            )
            if it in CHECKPOINTS:
                vals = _eval_val_many(pool, {s: st[s]["w"] for s in SEEDS})
                for s in SEEDS:
                    st[s]["ckpts"][it] = {"iteration": it, "weights": st[s]["w"].tolist(), "val": vals[s]}
                print(
                    f"it {it} val reward per seed {[round(vals[s]['mean_reward'], 4) for s in SEEDS]}",
                    flush=True,
                )

    for s in SEEDS:
        out = {
            "schema_version": "research_v2.dec_learned_train.v1",
            "seed": s,
            "feature_names": list(FEATURE_NAMES),
            "bootstrap_unique_items": st[s]["bootstrap_unique_items"],
            "bc_accuracy_on_all_gate_decisions": st[s]["bc_acc"],
            "hyperparameters": {
                "lambda_bytes_per_1e5": LAMBDA_BYTES_PER_1E5,
                "adv_scale": ADV_SCALE,
                "adv_clip": ADV_CLIP,
                "batch_k": BATCH_K,
                "iters": ITERS,
                "lr": LR,
                "anchor_mu": ANCHOR_MU,
                "checkpoints": CHECKPOINTS,
                "val_episodes_per_regime_for_selection": VAL_EPS_SELECTION,
                "bc_l2": BC_L2,
                "bc_iters": BC_ITERS,
                "bc_lr": BC_LR,
            },
            "train_episodes_learned": ITERS * BATCH_K,
            "checkpoints": [st[s]["ckpts"][c] for c in sorted(st[s]["ckpts"])],
            "log": st[s]["log"],
            "created_utc": datetime.now(timezone.utc).isoformat(),
        }
        _atomic_json(OUT / f"train_seed{s}.json", out)
    print(f"wrote train_seed{{0..4}}.json ({time.time()-t0:.0f}s)", flush=True)
    return 0


def phase_select() -> int:
    sel = {}
    for s in SEEDS:
        d = json.loads((OUT / f"train_seed{s}.json").read_text(encoding="utf-8"))
        # Predeclared rule: max validation mean reward; ties to fewer bytes, then earlier iteration.
        best = sorted(
            d["checkpoints"],
            key=lambda c: (-c["val"]["mean_reward"], c["val"]["mean_bytes"], c["iteration"]),
        )[0]
        sel[str(s)] = {
            "iteration": best["iteration"],
            "weights": best["weights"],
            "val": best["val"],
            "all_checkpoints_val": [
                {
                    "iteration": c["iteration"],
                    "mean_reward": c["val"]["mean_reward"],
                    "mean_ot": c["val"]["mean_ot"],
                    "mean_bytes": c["val"]["mean_bytes"],
                }
                for c in d["checkpoints"]
            ],
        }
    _atomic_json(
        OUT / "selected_checkpoints.json",
        {
            "schema_version": "research_v2.dec_learned_selection.v1",
            "rule": "max mean validation reward; ties to fewer bytes then earlier iteration",
            "seeds": sel,
        },
    )
    for s, v in sel.items():
        print(f"seed {s}: selected iteration {v['iteration']} val {v['val']}", flush=True)
    return 0


def phase_dev(workers: int) -> int:
    sel = json.loads((OUT / "selected_checkpoints.json").read_text(encoding="utf-8"))["seeds"]
    out_dir = ROOT / "data/casablanca/online_results/research_v2/stage02_dev_J_v1"
    out_dir.mkdir(parents=True, exist_ok=True)
    dev = _dev_items()
    jobs = []
    for s in SEEDS:
        for it in dev:
            jobs.append({**it, "kind": "learned", "mode": "greedy", "weights": sel[str(s)]["weights"], "tag": s})
    with Pool(workers, initializer=_init_worker) as pool:
        res = pool.map(_rollout, jobs, chunksize=1)
    rows = []
    for j, r in zip(jobs, res):
        rows.append(
            {
                "seed": j["tag"],
                "method_id": "v2_J_dec_learned",
                "split": "research_v2/dev",
                "regime": r["regime"],
                "episode_index": r["idx"],
                "delay_s": r["delay"],
                "on_time_rate_all": r["ot"],
                "n_bid_bytes": r["bytes"],
                "n_served": r["n_served"],
                "n_decisions": r["n_decisions"],
                "ok": True,
                "error": None,
            }
        )
    payload = json.dumps(rows, indent=2, allow_nan=False)
    (out_dir / "rows.json").write_text(payload, encoding="utf-8")
    print(
        f"wrote {out_dir / 'rows.json'} ({len(rows)} rows) sha256 "
        f"{hashlib.sha256(payload.encode('utf-8')).hexdigest()}",
        flush=True,
    )
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["prepare", "train", "select", "dev"])
    p.add_argument("--workers", type=int, default=N_WORKERS_DEFAULT)
    args = p.parse_args()
    if args.phase == "prepare":
        return phase_prepare(args.workers)
    if args.phase == "train":
        return phase_train(args.workers)
    if args.phase == "select":
        return phase_select()
    return phase_dev(args.workers)


if __name__ == "__main__":
    raise SystemExit(main())
