"""RACE-CARL: counterfactual residual advantage learning.

Learns incremental team-service advantage over greedy+fixed-charge incumbent.
Individual A_i and pairwise I_ij estimated from paired simulator forks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import torch
import torch.nn as nn

from race_casablanca.marl.carl_headroom import (
    Deviation,
    HeadroomConfig,
    enumerate_deviations,
    mean_score,
    rollout_score,
    _apply_deviation,
    _incumbent_policy,
)
from race_casablanca.demand.synthetic_futures import SyntheticFutureModel
from race_casablanca.policies.charging_controller import ChargingController
from race_casablanca.policies.greedy import GreedyInsertionPolicy
from race_casablanca.sim.policy_api import ActionInterface, FullInfoObservation, RestrictedObservation
from race_casablanca.sim.types import RequestStatus, VehicleMode

FEAT_DIM = 12


def _soc(sim, v) -> float:
    bmax = float(sim.energy.battery_kwh_max)
    return float(v.battery_kwh) / bmax if bmax > 0 else 1.0


def candidate_features(sim, dev: Deviation) -> np.ndarray:
    """Heuristic-informed candidate encoding (Wang-style compatibility cues)."""
    vids = list(sim.vehicles.keys())
    announced = [r for r in sim.requests.values() if r.status == RequestStatus.AVAILABLE]
    n_ann = float(len(announced))
    mean_soc = float(np.mean([_soc(sim, v) for v in sim.vehicles.values()])) if sim.vehicles else 1.0
    urgent = sum(1 for r in announced if r.tw_end_s <= sim.now_s + 1800.0)

    v = sim.vehicles[dev.vehicle_id]
    soc = _soc(sim, v)
    travel = 0.0
    slack = 1800.0
    charge_dur = 0.0
    is_claim = 1.0 if dev.kind == "claim" else 0.0
    is_charge = 1.0 if "charge" in dev.kind and dev.kind != "defer_charge" else 0.0
    is_pair = 1.0 if dev.kind.startswith("pair") else 0.0
    is_defer = 1.0 if dev.kind == "defer_charge" else 0.0

    if dev.kind == "claim" and dev.request_id in sim.requests:
        req = sim.requests[dev.request_id]
        try:
            rt = sim.router.route(int(v.node), int(req.snap_node), float(max(v.ready_s, sim.now_s)))
            travel = float(rt.duration_s)
        except Exception:  # noqa: BLE001
            travel = 900.0
        slack = float(req.tw_end_s - sim.now_s)
    if is_charge and dev.target_soc is not None:
        charge_dur = float(
            sim.energy.charge_duration_s(soc_from=soc, soc_to=float(dev.target_soc))
        )
    if dev.kind == "pair_charge_charge" and dev.target_soc_b is not None:
        vb = sim.vehicles[dev.vehicle_id_b]
        charge_dur += float(
            sim.energy.charge_duration_s(soc_from=_soc(sim, vb), soc_to=float(dev.target_soc_b))
        )

    peak = float(getattr(sim.energy, "peak_charge_power_kw", 22.0) or 22.0)
    x = np.asarray(
        [
            soc,
            mean_soc,
            min(n_ann, 40.0) / 40.0,
            min(urgent, 20.0) / 20.0,
            min(travel, 3600.0) / 3600.0,
            min(max(slack, -3600.0), 7200.0) / 7200.0,
            min(charge_dur, 14400.0) / 14400.0,
            min(peak, 50.0) / 50.0,
            is_claim,
            is_charge,
            is_pair,
            is_defer,
        ],
        dtype=np.float32,
    )
    assert x.shape[0] == FEAT_DIM
    return x


class ResidualAdvantageNet(nn.Module):
    """f_theta individual + g_theta pairwise on concatenated features."""

    def __init__(self, in_dim: int = FEAT_DIM, hidden: int = 64):
        super().__init__()
        self.f = nn.Sequential(
            nn.Linear(in_dim, hidden), nn.ReLU(), nn.Linear(hidden, hidden), nn.ReLU(), nn.Linear(hidden, 1)
        )
        self.g = nn.Sequential(
            nn.Linear(2 * in_dim, hidden), nn.ReLU(), nn.Linear(hidden, hidden), nn.ReLU(), nn.Linear(hidden, 1)
        )

    def individual(self, x: torch.Tensor) -> torch.Tensor:
        return self.f(x).squeeze(-1)

    def pairwise(self, x_i: torch.Tensor, x_j: torch.Tensor) -> torch.Tensor:
        return self.g(torch.cat([x_i, x_j], dim=-1)).squeeze(-1)

    def joint_from_parts(self, indiv: torch.Tensor, pair: torch.Tensor | None = None) -> torch.Tensor:
        out = indiv
        if pair is not None:
            out = out + pair
        return out


@dataclass
class LabelExample:
    x: np.ndarray
    x_b: np.ndarray | None
    target_A: float
    target_I: float
    kind: str
    label: str


def generate_counterfactual_labels(sim, cfg: HeadroomConfig, *, n_futures: int = 3) -> list[LabelExample]:
    """Build A_i / I_ij style labels from paired forks (eval futures)."""
    model = SyntheticFutureModel.from_training()
    rng = np.random.default_rng(cfg.seed + int(sim.now_s) // 60)
    futures = [
        model.sample_continuation(
            rng, now_s=float(sim.now_s), shift_end_s=float(sim.shift_end_s), n_requests=cfg.n_synthetic, prefix=f"lab{k}"
        )
        for k in range(n_futures)
    ]
    base = mean_score(sim, None, futures, cfg)
    if base["ok"] <= 0:
        return []
    q0 = float(base["on_time"])
    examples: list[LabelExample] = []
    singles = [d for d in enumerate_deviations(sim, cfg) if not d.kind.startswith("pair")]
    pairs = [d for d in enumerate_deviations(sim, cfg) if d.kind.startswith("pair")]

    # Individual deviations -> A_i ≈ Q(a_i, inc_-i) - Q(inc)
    scored_single: dict[str, float] = {}
    for d in singles[:12]:
        sc = mean_score(sim, d, futures, cfg)
        if sc["ok"] <= 0:
            continue
        A = float(sc["on_time"] - q0)
        scored_single[d.label] = A
        examples.append(
            LabelExample(x=candidate_features(sim, d), x_b=None, target_A=A, target_I=0.0, kind=d.kind, label=d.label)
        )

    # Pairwise: I_ij = Q(ai,aj)-Q(ai)-Q(aj)+Q0
    for d in pairs[:6]:
        sc = mean_score(sim, d, futures, cfg)
        if sc["ok"] <= 0:
            continue
        # approximate single parts if matching singles exist
        # construct pseudo singles
        if d.kind == "pair_charge_charge":
            d_i = Deviation(kind="charge", vehicle_id=d.vehicle_id, target_soc=d.target_soc, label="tmp_i")
            d_j = Deviation(kind="charge", vehicle_id=d.vehicle_id_b, target_soc=d.target_soc_b, label="tmp_j")
        else:
            d_i = Deviation(
                kind="claim",
                vehicle_id=d.vehicle_id,
                request_id=d.request_id,
                position=d.position,
                label="tmp_i",
            )
            d_j = Deviation(kind="charge", vehicle_id=d.vehicle_id_b, target_soc=d.target_soc_b, label="tmp_j")
        qi = mean_score(sim, d_i, futures, cfg)
        qj = mean_score(sim, d_j, futures, cfg)
        if qi["ok"] <= 0 or qj["ok"] <= 0:
            continue
        I = float(sc["on_time"] - qi["on_time"] - qj["on_time"] + q0)
        A_joint = float(sc["on_time"] - q0)
        examples.append(
            LabelExample(
                x=candidate_features(sim, d_i),
                x_b=candidate_features(sim, d_j),
                target_A=A_joint,
                target_I=I,
                kind=d.kind,
                label=d.label,
            )
        )
    return examples


def train_residual_model(
    examples: list[LabelExample],
    *,
    epochs: int = 80,
    lr: float = 1e-3,
    seed: int = 0,
) -> tuple[ResidualAdvantageNet, dict[str, float]]:
    rng = np.random.default_rng(seed)
    if len(examples) < 8:
        raise ValueError("need more label examples")
    idx = rng.permutation(len(examples))
    n_val = max(1, len(examples) // 5)
    val_i, tr_i = idx[:n_val], idx[n_val:]
    torch.manual_seed(seed)
    net = ResidualAdvantageNet()
    opt = torch.optim.Adam(net.parameters(), lr=lr)

    def batch(ids):
        xs, As, pairs_x, pairs_xb, Is = [], [], [], [], []
        for i in ids:
            e = examples[int(i)]
            xs.append(e.x)
            As.append(e.target_A)
            if e.x_b is not None:
                pairs_x.append(e.x)
                pairs_xb.append(e.x_b)
                Is.append(e.target_I)
        return (
            torch.from_numpy(np.stack(xs)),
            torch.tensor(As, dtype=torch.float32),
            torch.from_numpy(np.stack(pairs_x)) if pairs_x else None,
            torch.from_numpy(np.stack(pairs_xb)) if pairs_xb else None,
            torch.tensor(Is, dtype=torch.float32) if Is else None,
        )

    Xtr, ytr, Px, Py, Itr = batch(tr_i)
    Xva, yva, _, _, _ = batch(val_i)
    loss_fn = nn.MSELoss()
    for _ in range(epochs):
        net.train()
        pred = net.individual(Xtr)
        loss = loss_fn(pred, ytr)
        if Px is not None and Itr is not None and len(Itr) > 0:
            loss = loss + 0.5 * loss_fn(net.pairwise(Px, Py), Itr)
        # soft baseline-zero: discourage constant bias
        loss = loss + 0.01 * (pred.mean() ** 2)
        opt.zero_grad()
        loss.backward()
        opt.step()

    net.eval()
    with torch.no_grad():
        pva = net.individual(Xva).numpy()
        y = yva.numpy()
        mse = float(np.mean((pva - y) ** 2))
        rank = float(np.mean((pva > 0) == (y > 0)))
    return net, {"val_mse": mse, "ranking_acc": rank, "n_train": int(len(tr_i)), "n_val": int(len(val_i)), "n_examples": len(examples)}


@dataclass
class RaceCARLConfig:
    incumbent_target_soc: float = 0.30
    margin: float = 0.15
    use_pairwise: bool = True
    use_fallback: bool = True
    headroom: HeadroomConfig = field(default_factory=HeadroomConfig)
    seed: int = 0


@dataclass
class RaceCARLPolicy:
    """Coordinator-assisted residual policy over greedy incumbent."""

    net: ResidualAdvantageNet
    config: RaceCARLConfig = field(default_factory=RaceCARLConfig)
    name: str = "race_carl"
    n_overrides: int = 0
    decision_log: list[dict[str, Any]] = field(default_factory=list)

    def on_decision(self, obs, actions: ActionInterface, reason: str) -> None:
        if not isinstance(obs, FullInfoObservation):
            return
        if reason == "message":
            return
        sim = actions._sim
        cfg = self.config.headroom
        cfg.incumbent_target_soc = self.config.incumbent_target_soc
        devs = enumerate_deviations(sim, cfg)
        if not devs:
            _incumbent_policy(self.config.incumbent_target_soc).on_decision(obs, actions, reason)
            return

        self.net.eval()
        best = None
        best_score = 0.0
        with torch.no_grad():
            for d in devs:
                x = torch.from_numpy(candidate_features(sim, d)).unsqueeze(0)
                score = float(self.net.individual(x).item())
                if d.kind.startswith("pair") and self.config.use_pairwise and d.vehicle_id_b:
                    # approximate pairwise additive using same vector twice-split not available; use individual only for pairs
                    score = score  # individual head already trained with joint A for pair examples
                if score > best_score:
                    best_score = score
                    best = d

        if best is not None and best_score >= float(self.config.margin):
            if best.kind == "defer_charge":
                GreedyInsertionPolicy(charging=ChargingController(mode="none")).on_decision(obs, actions, reason)
                self.n_overrides += 1
                self.decision_log.append({"t": sim.now_s, "chosen": best.label, "score": best_score})
                return
            if _apply_deviation(sim, best):
                self.n_overrides += 1
                self.decision_log.append({"t": sim.now_s, "chosen": best.label, "score": best_score})
            if self.config.use_fallback:
                _incumbent_policy(self.config.incumbent_target_soc).on_decision(obs, actions, reason)
            else:
                GreedyInsertionPolicy(charging=ChargingController(mode="none")).on_decision(obs, actions, reason)
            return

        # Retain incumbent
        _incumbent_policy(self.config.incumbent_target_soc).on_decision(obs, actions, reason)
