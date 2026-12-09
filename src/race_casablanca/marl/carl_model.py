"""RACE-CARL offline counterfactual advantage model (Phase A skeleton).

Learns residual advantages over greedy incumbent actions from labeled
fork-rollout targets. Compact MLP; pairwise term optional.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import torch
import torch.nn as nn


def encode_candidate_features(
    *,
    soc: float,
    ready_slack_s: float,
    travel_s: float,
    deadline_slack_s: float,
    charge_duration_s: float,
    n_announced: float,
    is_charge: float,
    is_claim: float,
    is_pair: float,
) -> np.ndarray:
    return np.asarray(
        [
            soc,
            min(ready_slack_s, 7200.0) / 7200.0,
            min(travel_s, 3600.0) / 3600.0,
            min(max(deadline_slack_s, -3600.0), 7200.0) / 7200.0,
            min(charge_duration_s, 14400.0) / 14400.0,
            min(n_announced, 40.0) / 40.0,
            is_charge,
            is_claim,
            is_pair,
        ],
        dtype=np.float32,
    )


class AdvantageMLP(nn.Module):
    def __init__(self, in_dim: int = 9, hidden: int = 64):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_dim, hidden),
            nn.ReLU(),
            nn.Linear(hidden, hidden),
            nn.ReLU(),
            nn.Linear(hidden, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x).squeeze(-1)


@dataclass
class OfflineTrainResult:
    train_mse: float
    val_mse: float
    ranking_acc: float
    n_train: int
    n_val: int
    epochs: int


def train_offline_from_records(
    records: list[dict[str, Any]],
    *,
    epochs: int = 40,
    lr: float = 1e-3,
    seed: int = 0,
) -> tuple[AdvantageMLP, OfflineTrainResult]:
    """Supervise A_hat ≈ delta_on_time_eval from headroom records."""
    rng = np.random.default_rng(seed)
    xs, ys, fam = [], [], []
    for r in records:
        is_charge = 1.0 if r["family"] == "charge" else 0.0
        is_claim = 1.0 if r["family"] == "assignment" else 0.0
        is_pair = 1.0 if r["family"] == "pair" else 0.0
        # proxy features from available fields
        x = encode_candidate_features(
            soc=0.5,
            ready_slack_s=1800.0,
            travel_s=600.0,
            deadline_slack_s=1800.0,
            charge_duration_s=3600.0 if is_charge else 0.0,
            n_announced=10.0,
            is_charge=is_charge,
            is_claim=is_claim,
            is_pair=is_pair,
        )
        xs.append(x)
        ys.append(float(r["delta_on_time_eval"]))
        fam.append(r["family"])
    X = np.stack(xs)
    y = np.asarray(ys, dtype=np.float32)
    idx = rng.permutation(len(y))
    n_val = max(1, len(y) // 5)
    val_idx, tr_idx = idx[:n_val], idx[n_val:]
    Xtr, ytr = X[tr_idx], y[tr_idx]
    Xva, yva = X[val_idx], y[val_idx]

    torch.manual_seed(seed)
    model = AdvantageMLP()
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    loss_fn = nn.MSELoss()
    Xt = torch.from_numpy(Xtr)
    yt = torch.from_numpy(ytr)
    Xv = torch.from_numpy(Xva)
    yv = torch.from_numpy(yva)

    for _ in range(epochs):
        model.train()
        pred = model(Xt)
        loss = loss_fn(pred, yt)
        opt.zero_grad()
        loss.backward()
        opt.step()

    model.eval()
    with torch.no_grad():
        ptr = model(Xt).numpy()
        pva = model(Xv).numpy()
        train_mse = float(np.mean((ptr - ytr) ** 2))
        val_mse = float(np.mean((pva - yva) ** 2))
        # ranking: predicted sign of improvement
        ranking_acc = float(np.mean((pva > 0) == (yva > 0)))

    return model, OfflineTrainResult(
        train_mse=train_mse,
        val_mse=val_mse,
        ranking_acc=ranking_acc,
        n_train=int(len(ytr)),
        n_val=int(len(yva)),
        epochs=epochs,
    )
