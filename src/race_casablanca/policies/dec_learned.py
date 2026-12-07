"""RACE-DEC-learned (candidate J): a learned send gate on the DEC-rule controller.

Only the send decision (`DECRulePolicy._should_send`) is replaced by a logistic gate.
Everything else is inherited unchanged from `DECRulePolicy`: insertion feasibility,
per-task send cap, cooldown, claims, readiness charging, and the physical checks.

Features use only the local permitted observation: the own insertion check, peer bids
delivered for this request, the number of announced tasks, and own battery. There is no
live simulator access and no future information.

Modes:
- `rule_label`: returns the DEC-rule decision and records (features, label). Used to
  collect behaviour-cloning data.
- `sample`: draws the send decision from the gate and records (features, action, p).
  Used for REINFORCE rollouts.
- `greedy`: sends iff p > 0.5. Used for validation and development evaluation.
"""

from __future__ import annotations

import math
import random
from typing import Any

import numpy as np

from race_casablanca.policies.dec_rule import DECRuleConfig, DECRulePolicy

FEATURE_NAMES = (
    "bias",
    "urgent_lt_deadline_slack",
    "energy_tight_lt_flex",
    "peer_bids_norm",
    "deadline_slack_norm",
    "energy_flex_norm",
    "n_announced_norm",
    "soc",
)
N_FEATURES = len(FEATURE_NAMES)
BATTERY_KWH = 40.0
SLACK_NORM_S = 3600.0
MODES = ("rule_label", "sample", "greedy")


def sigmoid(x: float) -> float:
    if x >= 0:
        return 1.0 / (1.0 + math.exp(-x))
    e = math.exp(x)
    return e / (1.0 + e)


class DECLearnedPolicy(DECRulePolicy):
    name = "v2_J_dec_learned"
    method_id = "v2_J_dec_learned"

    def __init__(
        self,
        weights: Any,
        *,
        mode: str = "greedy",
        rng_seed: int = 7,
        config: DECRuleConfig | None = None,
    ) -> None:
        super().__init__(config=config, rng_seed=rng_seed)
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}, got {mode!r}")
        w = np.asarray(weights, dtype=float).reshape(-1)
        if w.shape != (N_FEATURES,):
            raise ValueError(f"weights must have shape ({N_FEATURES},), got {w.shape}")
        self.weights = w
        self.mode = mode
        self.gate_rng = random.Random(int(rng_seed))
        self.trace: list[tuple[np.ndarray, int, float | None]] = []

    def features(self, obs: Any, chk: Any, n_peers: int) -> np.ndarray:
        cfg = self.config
        slack = float(chk.min_deadline_slack_s or 0.0)
        flex = float(chk.energy_flex_kwh or 0.0)
        return np.array(
            [
                1.0,
                1.0 if slack < cfg.deadline_slack_send_s else 0.0,
                1.0 if flex < cfg.energy_flex_send_kwh else 0.0,
                min(int(n_peers), 2) / 2.0,
                min(max(slack, 0.0), SLACK_NORM_S) / SLACK_NORM_S,
                min(max(flex, 0.0), BATTERY_KWH) / BATTERY_KWH,
                min(len(obs.announced), 10) / 10.0,
                float(obs.self_state.battery_kwh) / BATTERY_KWH,
            ],
            dtype=float,
        )

    def gate_probability(self, phi: np.ndarray) -> float:
        return sigmoid(float(self.weights @ phi))

    def _should_send(self, obs: Any, actions: Any, task: Any) -> bool:
        cfg = self.config
        rid = task.request_id
        key = (obs.vehicle_id, rid)
        # Shield: the same hard checks as the rule, applied before the gate.
        if self._send_counts.get(key, 0) >= cfg.max_local_sends_per_task:
            return False
        if float(obs.now_s) < self._cooldown.get(key, -1e18):
            return False
        chk = actions.check_insertion(obs.vehicle_id, rid)
        if not chk.feasible:
            return False
        peers = (obs.peer_bids or {}).get(rid, {}) or {}
        if len(peers) >= 2:
            return False

        phi = self.features(obs, chk, len(peers))
        if self.mode == "rule_label":
            label = bool(DECRulePolicy._should_send(self, obs, actions, task))
            self.trace.append((phi, int(label), None))
            return label
        p = self.gate_probability(phi)
        if self.mode == "sample":
            a = self.gate_rng.random() < p
            self.trace.append((phi, int(a), p))
            return a
        return p > 0.5
