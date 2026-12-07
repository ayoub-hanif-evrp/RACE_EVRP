"""research_v2 C2/C5: persistent rollout, evaluation isolation, exact resume, lazy marl import."""

from __future__ import annotations

import subprocess
import sys

import torch

from race_casablanca.marl.mappo import MAPPOTrainer
from race_casablanca.marl.seeding import seed_everything

from .test_research_v2_freeze import _small_env


def test_rollout_persists_across_collect_calls():
    # Fixed seed: the two-request fixture ends its episode at a stochastic point, so without a seed
    # the outcome depended on how many random draws earlier tests consumed (order-dependent failure).
    seed_everything(0)
    trainer = MAPPOTrainer(_small_env(), epochs=1, device="cpu")
    _, _, done_first = trainer.collect(2)
    assert not done_first, "fixture episode must still be running after the first collect"
    t_after_first = float(trainer.env.sim.now_s)
    ep_first = int(trainer._roll["ep_seed"])
    trainer.collect(2)
    assert float(trainer.env.sim.now_s) >= t_after_first  # continued, not restarted at shift start
    assert int(trainer._roll["ep_seed"]) == ep_first


def test_evaluation_restores_env_seed_and_drops_rollout():
    trainer = MAPPOTrainer(_small_env(), epochs=1, device="cpu")
    trainer.collect(2)
    seed_before = int(trainer.env.seed)
    trainer.evaluate_deterministic(n_episodes=1)
    assert int(trainer.env.seed) == seed_before
    assert trainer._roll is None


def test_resume_at_rollout_boundary_is_bit_identical(tmp_path):
    seed_everything(0)
    a = MAPPOTrainer(_small_env(), epochs=1, device="cpu")
    buf, bs, _ = a.collect(4)
    a.update(buf, last_value=bs)
    ckpt = tmp_path / "boundary.pt"
    a.save(ckpt)  # rollout-boundary checkpoint: in-flight episode is restarted on resume
    buf, bs, _ = a.collect(4)
    ma = a.update(buf, last_value=bs)

    seed_everything(123)  # different initialisation; must be overwritten by the checkpoint
    b = MAPPOTrainer(_small_env(), epochs=1, device="cpu")
    b.load_training_state(ckpt)
    buf, bs, _ = b.collect(4)
    mb = b.update(buf, last_value=bs)

    sa, sb = a.actor.state_dict(), b.actor.state_dict()
    for k in sa:
        assert torch.equal(sa[k], sb[k]), k
    ca, cb = a.critic.state_dict(), b.critic.state_dict()
    for k in ca:
        assert torch.equal(ca[k], cb[k]), k
    assert ma["loss"] == mb["loss"]


def test_load_for_evaluation_does_not_touch_env_seed(tmp_path):
    seed_everything(0)
    a = MAPPOTrainer(_small_env(), epochs=1, device="cpu")
    a.env.seed = 555
    a.save(tmp_path / "x.pt")
    b = MAPPOTrainer(_small_env(), epochs=1, device="cpu")
    b.load(tmp_path / "x.pt")  # eval-only path: weights only
    assert int(b.env.seed) == 0


def test_marl_staging_import_does_not_require_torch():
    """Core simulator/staging imports must work without importing torch (lazy marl package)."""
    code = (
        "import sys\n"
        "import race_casablanca.marl.staging\n"
        "import race_casablanca.marl.seeding\n"
        "assert 'torch' not in sys.modules, 'torch imported eagerly'\n"
        "print('ok')\n"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "ok"
