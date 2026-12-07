"""research_v2 C2: BC never trains on teacher labels that the legal mask forbids.

Historical HIST-BC-NAN mechanism: a teacher label on a masked-out action gets a logit of
~finfo.min/2; its cross-entropy is ~1e35 and, under class weights, overflows to inf.
The pre-fix code mapped the non-finite loss to NaN; the current code refuses such batches.
"""

from __future__ import annotations

import numpy as np
import pytest
import torch
import torch.nn.functional as F

from race_casablanca.marl import bc as bcm
from race_casablanca.marl.nets import FactorizedActor

N, OBS, N_OP, N_COMM = 256, 16, 7, 6


def _batch(conflict_frac: float = 0.0, seed: int = 0) -> dict:
    r = np.random.default_rng(seed)
    op = r.integers(0, 4, size=N)
    comm = r.integers(0, N_COMM, size=N)
    opm = np.ones((N, N_OP), dtype=np.float32)
    cmm = np.ones((N, N_COMM), dtype=np.float32)
    bad = r.random(N) < conflict_frac
    opm[bad, op[bad]] = 0.0
    return {
        "obs": r.standard_normal((N, OBS)).astype(np.float32),
        "op": op,
        "comm": comm,
        "op_mask": opm,
        "comm_mask": cmm,
        "teacher": "synthetic",
    }


def test_clean_batch_has_no_conflicts_and_trains_finite():
    torch.manual_seed(0)
    b = _batch(0.0)
    assert bcm.label_mask_conflicts(b) == {"op": 0, "comm": 0}
    losses = bcm.behavior_clone(FactorizedActor(OBS, N_OP, N_COMM), b, epochs=3, device="cpu")
    assert all(np.isfinite(x) for x in losses)


def test_single_label_mask_conflict_is_refused():
    b = _batch(0.0)
    i = 5
    b["op_mask"][i, b["op"][i]] = 0.0
    assert bcm.label_mask_conflicts(b)["op"] == 1
    with pytest.raises(ValueError, match="legal action mask"):
        bcm.behavior_clone(FactorizedActor(OBS, N_OP, N_COMM), b, epochs=1, device="cpu")


def test_evaluation_reports_conflict_counts():
    torch.manual_seed(0)
    b = _batch(0.0)
    out = bcm.evaluate_bc_accuracy(FactorizedActor(OBS, N_OP, N_COMM), b, device="cpu")
    assert out["label_mask_conflicts"] == {"op": 0, "comm": 0}
    assert out["charge_accuracy"] is None
    assert out["charge_accuracy_reason"] == "empty_charge_label_set"


def test_masked_label_cross_entropy_overflows_mechanism():
    """Documents the mechanism: masked labels drive the raw CE to ~1e35 and then to inf."""
    torch.manual_seed(0)
    b = _batch(0.30, seed=1)
    actor = FactorizedActor(OBS, N_OP, N_COMM)
    obs = torch.as_tensor(b["obs"])
    op_logits, _ = actor(obs, torch.as_tensor(b["op_mask"]), torch.as_tensor(b["comm_mask"]))
    counts = np.bincount(b["op"], minlength=N_OP).astype(np.float32)
    w = counts.sum() / (counts + 1.0)
    w = w / max(float(w.mean()), 1e-6)
    loss = F.cross_entropy(op_logits, torch.as_tensor(b["op"]), weight=torch.as_tensor(w))
    assert (not torch.isfinite(loss)) or float(loss) > 1e30


class _St:
    def __init__(self, opm, cmm):
        self.op_mask = np.asarray(opm, dtype=np.float32)
        self.comm_mask = np.asarray(cmm, dtype=np.float32)


def test_teacher_projection_maps_illegal_labels_to_always_legal_actions():
    """Teacher labels outside the learner mask are projected to DEFER / SUPPRESS (dataset only)."""
    # op 1 is masked out; comm 0 is masked out; SUPPRESS (last index) is always legal.
    st = _St([1, 0, 1, 0, 0, 0, 0], [0, 1, 0, 0, 0, 1])
    op, comm, pj_op, pj_comm = bcm._project_to_legal(1, 0, st)
    assert (op, comm) == (bcm.OP_DEFER, bcm.COMM_SUPPRESS)
    assert pj_op and pj_comm
    op, comm, pj_op, pj_comm = bcm._project_to_legal(2, 1, st)
    assert (op, comm) == (2, 1)
    assert not pj_op and not pj_comm


def test_projected_labels_train_without_conflicts():
    """A batch whose raw teacher labels violated the mask becomes conflict-free after projection."""
    torch.manual_seed(0)
    b = _batch(0.0)
    raw_op = b["op"].copy()
    b["op_mask"][:, :] = 1.0
    b["op_mask"][np.arange(N), raw_op] = 0.0  # every raw teacher op label is now illegal
    proj = [bcm._project_to_legal(int(raw_op[i]), int(b["comm"][i]), _St(b["op_mask"][i], b["comm_mask"][i]))
            for i in range(N)]
    b["op"] = np.asarray([p[0] for p in proj], dtype=np.int64)
    b["comm"] = np.asarray([p[1] for p in proj], dtype=np.int64)
    assert bcm.label_mask_conflicts(b) == {"op": 0, "comm": 0}
    losses = bcm.behavior_clone(FactorizedActor(OBS, N_OP, N_COMM), b, epochs=2, device="cpu")
    assert all(np.isfinite(x) for x in losses)
