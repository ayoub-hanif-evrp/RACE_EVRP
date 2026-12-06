"""research_v2 C2: BC losses finite; empty charge labels → null + reason."""

from __future__ import annotations

import json
import math

import numpy as np

from race_casablanca.marl.bc import behavior_clone, evaluate_bc_accuracy
from race_casablanca.marl.env import BASE_FEAT, K_TASKS, N_COMM, N_OP, OP_CHARGE, OP_DEFER, TASK_FEAT
from race_casablanca.marl.nets import FactorizedActor


def _obs_dim() -> int:
    return BASE_FEAT + K_TASKS * TASK_FEAT


def _random_batch(n: int = 16, *, include_charge: bool = False) -> dict:
    rng = np.random.default_rng(0)
    obs_dim = _obs_dim()
    op = rng.integers(0, OP_DEFER + 1, size=n).astype(np.int64)  # claims + defer only
    if include_charge:
        op[0] = OP_CHARGE
    else:
        # Explicitly exclude charge labels
        op = np.clip(op, 0, OP_DEFER).astype(np.int64)
    return {
        "obs": rng.normal(size=(n, obs_dim)).astype(np.float32),
        "op": op,
        "comm": rng.integers(0, N_COMM, size=n).astype(np.int64),
        "op_mask": np.ones((n, N_OP), dtype=np.float32),
        "comm_mask": np.ones((n, N_COMM), dtype=np.float32),
        "teacher": "unit_test",
    }


def test_evaluate_bc_accuracy_empty_charge_label_set():
    batch = _random_batch(12, include_charge=False)
    assert not np.any(batch["op"] == OP_CHARGE)
    actor = FactorizedActor(obs_dim=_obs_dim(), n_op=N_OP, n_comm=N_COMM)
    acc = evaluate_bc_accuracy(actor, batch, device="cpu")
    assert acc["charge_accuracy"] is None
    assert acc["charge_accuracy_reason"] == "empty_charge_label_set"


def test_behavior_clone_losses_finite():
    batch = _random_batch(8, include_charge=False)
    actor = FactorizedActor(obs_dim=_obs_dim(), n_op=N_OP, n_comm=N_COMM)
    losses = behavior_clone(actor, batch, epochs=3, lr=1e-3, device="cpu")
    assert losses
    for v in losses:
        assert math.isfinite(v), f"non-finite BC loss: {v!r}"


def test_accuracy_dict_json_roundtrip_allow_nan_false():
    batch = _random_batch(10, include_charge=False)
    actor = FactorizedActor(obs_dim=_obs_dim(), n_op=N_OP, n_comm=N_COMM)
    acc = evaluate_bc_accuracy(actor, batch, device="cpu")
    raw = json.dumps(acc, allow_nan=False)
    back = json.loads(raw)
    assert back["charge_accuracy"] is None  # None → null → None
    assert back["charge_accuracy_reason"] == "empty_charge_label_set"
    assert math.isfinite(float(back["op_accuracy"]))
    assert math.isfinite(float(back["comm_accuracy"]))
