"""DEC-value: explicit local value-of-information controller (Prompt 04 §3.3).

Utility in expected on-time units (local proxy):
  U ≈ S_hat - lambda_b * bytes / B_ref
where S_hat is a finite-horizon local service opportunity estimate.

Actions compared at a decision for request r (finite set):
  COMMIT, WAIT(no new send), SEND (priced broadcast), CHARGE, DEFER.
Q_send uses the expected best *post-observation* decision after a modeled reply
latency, never the unknown reply itself. No live peer truth. No future realizations.

This is a transparent deterministic approximation, not MARL.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from race_casablanca.coordination.task_bids import TaskBid, compute_self_bid, self_should_claim
from race_casablanca.policies.dec_rule_causal import DECRuleCausalConfig, DECRuleCausalPolicy
from race_casablanca.sim.policy_api import ActionInterface, AssignWaitContext, RestrictedObservation


@dataclass
class DECValueConfig(DECRuleCausalConfig):
    lambda_bytes: float = 0.02  # OT units per 1e5 attempted bid bytes
    B_ref: float = 1e5
    # Local opportunity weights (dimensionless, applied to normalized features).
    w_slack: float = 0.35
    w_energy: float = 0.25
    w_peers: float = 0.20
    w_demand: float = 0.10
    w_commit_bonus: float = 0.55  # expected service if we own a feasible request
    # Probability a priced send yields a useful peer bid within the wait bound.
    p_useful_reply: float = 0.45
    # Expected ownership-change benefit (OT units) when a useful reply arrives.
    reply_benefit: float = 0.08
    # Harm if delay consumes slack (OT units).
    delay_harm: float = 0.05
    typical_bid_bytes: float = 400.0
    n_recipients: int = 2


class DECValuePolicy(DECRuleCausalPolicy):
    name = "v2_I_dec_value"
    method_id = "v2_I_dec_value"
    two_phase_bidding = True

    def __init__(self, config: DECValueConfig | None = None, *, rng_seed: int = 0):
        super().__init__(config=config or DECValueConfig(), rng_seed=rng_seed)
        self.config: DECValueConfig = self.config  # type: ignore[assignment]
        self.last_q: dict[str, float] = {}
        self.n_send_by_voi = 0
        self.n_suppress_by_voi = 0
        self.trace: list[dict[str, Any]] = []

    def _byte_cost(self) -> float:
        cfg = self.config
        return cfg.lambda_bytes * (cfg.typical_bid_bytes * max(1, cfg.n_recipients)) / cfg.B_ref

    def _local_service_value(self, chk: Any, n_peers: int, n_announced: int) -> float:
        """Myopic local opportunity score in approximate OT units for one request."""

        cfg = self.config
        if not getattr(chk, "feasible", False):
            return 0.0
        slack = float(chk.min_deadline_slack_s or 0.0)
        flex = float(chk.energy_flex_kwh or 0.0)
        bmax = 40.0
        slack_n = min(max(slack, 0.0), 3600.0) / 3600.0
        flex_n = min(max(flex, 0.0), bmax) / bmax
        peer_n = min(n_peers, 2) / 2.0
        demand_n = min(n_announced, 10) / 10.0
        # Feasible own commit: base service probability proxy.
        s = cfg.w_commit_bonus
        s += cfg.w_slack * slack_n
        s += cfg.w_energy * flex_n
        # More peers → own exclusive value slightly lower (competition), but info more useful.
        s -= 0.08 * peer_n
        s += cfg.w_demand * demand_n * 0.05
        return max(0.0, min(1.0, s))

    def _q_values(
        self,
        obs: RestrictedObservation,
        actions: ActionInterface,
        task,
    ) -> dict[str, float]:
        cfg = self.config
        rid = task.request_id
        chk = actions.check_insertion(obs.vehicle_id, rid)
        peers = (obs.peer_bids or {}).get(rid, {}) or {}
        n_peers = len(peers)
        n_ann = len(obs.announced)
        v_commit = self._local_service_value(chk, n_peers, n_ann) if chk.feasible else 0.0
        # Wait without new send: keep commit option; small delay harm if delay>0.
        delay = 0.0  # unknown here; wait hook handles assign delay. Decision VOI uses config.
        v_wait = max(0.0, v_commit - 0.02)
        # SEND: pay bytes; with p get reply_benefit, else delay_harm.
        byte_cost = self._byte_cost()
        v_send = (
            (1.0 - cfg.p_useful_reply) * (v_commit - cfg.delay_harm)
            + cfg.p_useful_reply * (v_commit + cfg.reply_benefit)
            - byte_cost
        )
        # CHARGE: only valuable if not feasible now and SOC low.
        bmax = float(obs.battery_kwh_max) if obs.battery_kwh_max else 40.0
        soc = float(obs.self_state.battery_kwh) / bmax
        v_charge = 0.15 if (not chk.feasible and soc < cfg.charge_target_soc) else -0.05
        v_defer = 0.0
        return {
            "COMMIT": v_commit,
            "WAIT": v_wait,
            "SEND": v_send,
            "CHARGE": v_charge,
            "DEFER": v_defer,
        }

    def _should_send(self, obs: RestrictedObservation, actions: ActionInterface, task) -> bool:
        cfg = self.config
        rid = task.request_id
        key = (obs.vehicle_id, rid)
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
        q = self._q_values(obs, actions, task)
        self.last_q = dict(q)
        self.trace.append({"request_id": rid, "q": dict(q), "now_s": float(obs.now_s)})
        # SEND only if it strictly beats COMMIT and WAIT (priced VOI).
        if q["SEND"] > q["COMMIT"] + 1e-9 and q["SEND"] > q["WAIT"] + 1e-9:
            self.n_send_by_voi += 1
            return True
        self.n_suppress_by_voi += 1
        return False

    def assignment_wait_for_request(self, ctx: AssignWaitContext) -> float:
        # Same witness-bounded wait as causal rule; VOI does not invent longer waits.
        return super().assignment_wait_for_request(ctx)
