"""C2: GAE boundaries — no cross-episode leakage; zero elapsed handled."""

from __future__ import annotations

import numpy as np

from race_casablanca.marl.buffer import compute_gae_time


def test_gae_cuts_across_natural_terminal():
    rewards = np.array([1.0, 1.0, 1.0], dtype=np.float32)
    values = np.array([0.0, 0.0, 0.0], dtype=np.float32)
    dones = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    truncs = np.array([0.0, 0.0, 0.0], dtype=np.float32)
    adv, _ = compute_gae_time(rewards, values, dones, truncs, last_value=10.0, gamma=0.99, lam=0.95)
    # Advantage at t=0 should not include reward after terminal at t=1 into t=2.
    adv_no_cut, _ = compute_gae_time(
        rewards,
        values,
        np.zeros(3, dtype=np.float32),
        truncs,
        last_value=10.0,
        gamma=0.99,
        lam=0.95,
    )
    assert float(adv[0]) != float(adv_no_cut[0])


def test_gae_zero_elapsed_uses_gamma_one():
    rewards = np.array([1.0], dtype=np.float32)
    values = np.array([0.0], dtype=np.float32)
    dones = np.array([0.0], dtype=np.float32)
    truncs = np.array([0.0], dtype=np.float32)
    elapsed = np.array([0.0], dtype=np.float32)
    adv, ret = compute_gae_time(
        rewards,
        values,
        dones,
        truncs,
        last_value=2.0,
        gamma=0.5,
        lam=1.0,
        elapsed=elapsed,
        dt_ref=60.0,
    )
    # gamma^(0/dt)=1 → delta = 1 + 1*2 - 0 = 3
    assert abs(float(adv[0]) - 3.0) < 1e-5
    assert abs(float(ret[0]) - 3.0) < 1e-5
