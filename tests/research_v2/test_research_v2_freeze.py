"""C2: freeze_op must keep operational logits fixed for identical observations."""

from __future__ import annotations

import torch

from race_casablanca.marl.nets import FactorizedActor


def test_freeze_op_leaves_op_logits_unchanged_for_fixed_obs():
    torch.manual_seed(0)
    actor = FactorizedActor(obs_dim=8, n_op=3, n_comm=3)
    obs = torch.randn(4, 8)
    opm = torch.ones(4, 3)
    cmm = torch.ones(4, 3)
    with torch.no_grad():
        op0, _ = actor(obs, opm, cmm)
        op0 = op0.clone()

    # True freeze_op: encoder + op_head fixed; only comm_head trains.
    for p in actor.encoder.parameters():
        p.requires_grad_(False)
    for p in actor.op_head.parameters():
        p.requires_grad_(False)

    opt = torch.optim.Adam(actor.comm_head.parameters(), lr=1e-2)
    for _ in range(5):
        _, clog = actor(obs, opm, cmm)
        loss = clog.pow(2).mean()
        opt.zero_grad()
        loss.backward()
        opt.step()

    with torch.no_grad():
        op1, _ = actor(obs, opm, cmm)
    assert torch.allclose(op0, op1, atol=1e-6, rtol=0)
