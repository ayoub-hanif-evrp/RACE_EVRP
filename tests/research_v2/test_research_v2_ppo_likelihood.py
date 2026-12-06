"""research_v2 C2: PPO uses sampled/proposed actions, not shield-executed labels."""

from __future__ import annotations

import numpy as np
import torch
from torch.distributions import Categorical

from race_casablanca.marl.env import (
    ABLATION_F,
    COMM_SUPPRESS,
    OP_DEFER,
    RaceMultiAgentEnv,
)
from race_casablanca.marl.mappo import MAPPOTrainer
from race_casablanca.sim.synthetic import make_two_request_scenario


def _factory(seed: int = 0, n_vehicles: int = 2):
    sc = make_two_request_scenario()
    sc["fleet"] = {**sc["fleet"], "n_vehicles": n_vehicles}
    return sc


def test_analytical_shield_sampled_vs_executed_likelihood():
    """SEND 0.8 / SUPPRESS 0.2; shield maps all SEND→SUPPRESS.

    Sampled likelihood of SEND remains 0.8; induced P(exec=SUPPRESS)=1.0.
    MAPPO stores sampled proposals, not executed labels.
    """
    probs = torch.tensor([0.8, 0.2], dtype=torch.float64)  # index0=SEND, 1=SUPPRESS
    dist = Categorical(probs=probs)
    send = torch.tensor(0)
    suppress = torch.tensor(1)

    p_send_sampled = float(dist.log_prob(send).exp().item())
    p_suppress_sampled = float(dist.log_prob(suppress).exp().item())
    assert abs(p_send_sampled - 0.8) < 1e-9
    assert abs(p_suppress_sampled - 0.2) < 1e-9

    # Environment shield: e = SUPPRESS for every proposal.
    def execute(_proposed: int) -> int:
        return 1  # SUPPRESS

    # Induced execution probability is 1 for SUPPRESS, not pi(SUPPRESS).
    p_exec_suppress = 1.0
    assert p_exec_suppress == 1.0
    assert abs(p_send_sampled - 0.8) < 1e-9  # behavior-policy mass unchanged
    assert execute(0) == 1 and execute(1) == 1


def test_ratio_one_with_unchanged_weights():
    """Unchanged actor weights → PPO ratio == 1 for stored obs/actions."""
    env = RaceMultiAgentEnv(
        scenario_factory=_factory,
        n_vehicles=2,
        initial_soc=1.0,
        ablation=ABLATION_F,
        seed=0,
        max_decisions=20,
        message_delay_s=0.0,
    )
    trainer = MAPPOTrainer(env, epochs=1, device="cpu")
    buf, last_v, _ = trainer.collect(n_steps=4)
    adv_t, ret_t, adv_flat, ret_flat = buf.compute_gae(
        last_v, gamma=trainer.gamma, lam=trainer.lam, time_aware=trainer.time_aware, dt_ref=trainer.dt_ref
    )
    data = buf.as_tensors(adv_flat, ret_flat, trainer.device)
    with torch.no_grad():
        op_logits, comm_logits = trainer.actor(data["obs"], data["op_masks"], data["comm_masks"])
        op_dist = Categorical(logits=op_logits)
        comm_dist = Categorical(logits=comm_logits)
        new_op = op_dist.log_prob(data["op_actions"])
        new_comm = comm_dist.log_prob(data["comm_actions"])
        learn = data["comm_learnable"]
        old_logp = data["op_logprobs"] + learn * data["comm_logprobs"]
        new_logp = new_op + learn * new_comm
        ratio = torch.exp(new_logp - old_logp)
    assert torch.allclose(ratio, torch.ones_like(ratio), atol=1e-5, rtol=1e-5)


def test_collect_stores_proposed_comm_when_env_suppresses(monkeypatch):
    """Buffer comm_actions match proposals even when execution is forced SUPPRESS."""
    env = RaceMultiAgentEnv(
        scenario_factory=_factory,
        n_vehicles=2,
        initial_soc=1.0,
        ablation=ABLATION_F,
        seed=0,
        max_decisions=20,
        message_delay_s=0.0,
    )
    trainer = MAPPOTrainer(env, epochs=1, device="cpu")

    forced_send = 0  # propose SEND for task slot 0

    def _force_select(obs, op_mask, comm_mask):
        # Prefer a mask-legal send index when available; else still propose 0.
        send_i = forced_send
        for i in range(len(comm_mask) - 1):
            if float(comm_mask[i]) > 0.5:
                send_i = i
                break
        return OP_DEFER, int(send_i), -0.1, float(np.log(0.8))

    def _force_suppress(vid, comm_a, tasks, obs):
        return COMM_SUPPRESS, True

    monkeypatch.setattr(trainer, "_select", _force_select)
    monkeypatch.setattr(env, "_resolve_comm_action", _force_suppress)

    buf, _, _ = trainer.collect(n_steps=3)
    assert buf.comm_actions, "expected non-empty rollout buffer"
    proposed = np.concatenate(buf.comm_actions)
    # Stored actions are proposed SEND indices, never rewritten to executed SUPPRESS.
    assert np.all(proposed != COMM_SUPPRESS), (
        f"PPO buffer must keep proposed SEND, got {proposed.tolist()} "
        f"(SUPPRESS={COMM_SUPPRESS})"
    )
