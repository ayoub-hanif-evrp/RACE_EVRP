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


def _small_env(n_vehicles: int = 2):
    from race_casablanca.marl.env import ABLATION_F, RaceMultiAgentEnv
    from race_casablanca.sim.synthetic import make_two_request_scenario

    def factory(seed: int = 0, n_vehicles: int = n_vehicles):
        sc = make_two_request_scenario()
        sc["fleet"] = {**sc["fleet"], "n_vehicles": n_vehicles}
        return sc

    return RaceMultiAgentEnv(
        scenario_factory=factory,
        n_vehicles=n_vehicles,
        initial_soc=1.0,
        ablation=ABLATION_F,
        seed=0,
        max_decisions=20,
        message_delay_s=0.0,
    )


def test_trainer_freeze_op_is_bit_identical_across_updates():
    """Trainer-level: freeze_op keeps encoder+op_head fixed through collect()/update() cycles."""
    from race_casablanca.marl.mappo import MAPPOTrainer

    torch.manual_seed(0)
    trainer = MAPPOTrainer(_small_env(), epochs=2, device="cpu", freeze_op=True)
    actor = trainer.actor
    obs = torch.randn(3, trainer.env.obs_dim)
    opm = torch.ones(3, trainer.env.n_op)
    cmm = torch.ones(3, trainer.env.n_comm)
    with torch.no_grad():
        op0, comm0 = actor(obs, opm, cmm)
    op0, comm0 = op0.clone(), comm0.clone()

    opt_params = {id(p) for g in trainer.opt.param_groups for p in g["params"]}
    for p in list(actor.encoder.parameters()) + list(actor.op_head.parameters()):
        assert not p.requires_grad
        assert id(p) not in opt_params

    for _ in range(3):
        buf, bootstrap, _ = trainer.collect(4)
        trainer.update(buf, last_value=bootstrap)

    with torch.no_grad():
        op1, comm1 = actor(obs, opm, cmm)
    assert torch.equal(op0, op1)  # exact, not allclose: operational logits are frozen
    # The communication head is not frozen under freeze_op and must be able to move.
    assert not torch.equal(comm0, comm1)


def test_trainer_freeze_comm_freezes_only_comm_head():
    from race_casablanca.marl.mappo import MAPPOTrainer

    torch.manual_seed(1)
    trainer = MAPPOTrainer(_small_env(), epochs=2, device="cpu", freeze_comm=True)
    comm_ids = {id(p) for p in trainer.actor.comm_head.parameters()}
    opt_params = {id(p) for g in trainer.opt.param_groups for p in g["params"]}
    assert comm_ids.isdisjoint(opt_params)
    # Documented semantics: the shared encoder and op_head remain trainable under freeze_comm.
    assert all(p.requires_grad for p in trainer.actor.encoder.parameters())
    assert all(p.requires_grad for p in trainer.actor.op_head.parameters())
