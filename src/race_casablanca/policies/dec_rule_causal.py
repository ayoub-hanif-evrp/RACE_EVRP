"""DEC-rule-causal: request-aware wait with a local insertion witness (Prompt 04).

Historical ``DECRulePolicy`` (fixed 60 s wait) is preserved as ``v2_I_legacy_fixed_wait``.
This class is the corrected deterministic candidate: wait only when a useful delayed
peer response can arrive inside a latest-safe-commit bound derived from a concrete
local insertion check. SEND never mutates ownership.
"""

from __future__ import annotations

from dataclasses import dataclass

from race_casablanca.coordination.task_bids import TaskBid, compute_self_bid, self_should_claim
from race_casablanca.marl.staging import stable_u32
from race_casablanca.policies.dec_rule import DECRuleConfig, DECRulePolicy
from race_casablanca.sim.policy_api import (
    ActionInterface,
    AssignWaitContext,
    RestrictedObservation,
)


@dataclass
class DECRuleCausalConfig(DECRuleConfig):
    """Same fields as DECRuleConfig; margins are applied once in w_safe (DC-C02)."""

    # Round-trip latency model for a useful reply under fixed delay channels.
    reply_latency_factor: float = 1.0  # useful response modeled at factor * message_delay


class DECRuleCausalPolicy(DECRulePolicy):
    name = "v2_I_dec_rule_causal"
    method_id = "v2_I_dec_rule_causal"
    two_phase_bidding = True

    def __init__(self, config: DECRuleCausalConfig | None = None, *, rng_seed: int = 0):
        super().__init__(config=config or DECRuleCausalConfig(), rng_seed=rng_seed)
        self.config: DECRuleCausalConfig = self.config  # type: ignore[assignment]
        self.n_wait_zero_delay = 0
        self.n_wait_no_useful = 0
        self.n_wait_bounded = 0

    def expects_delayed_peer_bids(self) -> bool:
        return True

    def assignment_wait_for_request(self, ctx: AssignWaitContext) -> float:
        """Latest-safe wait from local witness; 0 if no useful delayed response fits."""

        cfg = self.config
        delay = float(ctx.message_delay_s)
        if delay <= 1e-12 or not ctx.expects_delayed_peers:
            self.n_wait_zero_delay += 1
            return 0.0
        # Useful response must arrive before we act; modeled one-way delay (broadcast).
        useful_latency = max(delay, delay * float(cfg.reply_latency_factor))
        # Latest safe commit from deadline slack of a feasible local insertion, if any.
        slack = ctx.local_deadline_slack_s
        if slack is None or ctx.local_feasible is False:
            # No local feasible witness → do not invent a wait; decide immediately.
            self.n_wait_no_useful += 1
            return 0.0
        # t_latest = now + slack - margin; w_safe = max(0, min(w_cap, t_latest - now - 0))
        # Margin applied once (not subtracted twice).
        t_latest_offset = float(slack) - float(cfg.safety_margin_s)
        w_safe = max(0.0, min(float(cfg.w_max_s), t_latest_offset))
        if useful_latency > w_safe + 1e-12:
            self.n_wait_no_useful += 1
            return 0.0
        # Wait only until the modeled reply time, never past w_safe.
        w = min(w_safe, useful_latency)
        if w <= 1e-12:
            self.n_wait_no_useful += 1
            return 0.0
        self.n_wait_bounded += 1
        self.n_waits += 1
        return float(w)

    def _battery_max(self, obs: RestrictedObservation) -> float:
        if obs.battery_kwh_max is not None and float(obs.battery_kwh_max) > 0:
            return float(obs.battery_kwh_max)
        return 40.0  # last-resort fallback; logged via feature path only

    def on_decision(
        self,
        obs: RestrictedObservation,
        actions: ActionInterface,
        reason: str,
    ) -> None:
        if not isinstance(obs, RestrictedObservation):
            return
        try:
            actions.get_simulator()
            raise RuntimeError("DECRuleCausalPolicy obtained live simulator access")
        except PermissionError:
            pass

        cfg = self.config
        exchange_only = reason == "bid_exchange"
        assign_only = reason == "bid_assign"
        skip_comm = assign_only or reason == "message"

        if not skip_comm:
            for task in sorted(obs.announced, key=lambda t: t.tw_end_s):
                if not self._should_send(obs, actions, task):
                    continue
                self._seq += 1
                bid = compute_self_bid(
                    obs, actions, task, ttl_s=cfg.bid_ttl_s, seq=self._seq
                )
                if not bid.feasible:
                    continue
                payload = bid.to_payload()
                payload["energy_certificate"] = True
                payload["race_mechanism"] = "dec_rule_causal"
                actions.broadcast_task_bid(obs.vehicle_id, payload)
                key = (obs.vehicle_id, task.request_id)
                self._send_counts[key] = self._send_counts.get(key, 0) + 1
                self._cooldown[key] = float(obs.now_s) + cfg.send_cooldown_s
                self.n_sends += 1

        if exchange_only:
            return

        for task in sorted(obs.announced, key=lambda t: t.tw_end_s):
            own = compute_self_bid(obs, actions, task, ttl_s=cfg.bid_ttl_s, seq=self._seq)
            if not own.feasible:
                continue
            peers = self._peer_bids(obs, task.request_id)
            if self_should_claim(own, peers):
                if actions.claim_task(obs.vehicle_id, task.request_id):
                    self.n_claims += 1
                    return

        if reason in (
            "request_release",
            "bid_assign",
            "charge_end",
            "vehicle_idle",
            "service_end",
        ):
            bmax = self._battery_max(obs)
            bat = float(obs.self_state.battery_kwh)
            target = cfg.charge_target_soc * bmax
            if bat >= target - 1e-6:
                return
            for task in obs.announced:
                if actions.check_insertion(obs.vehicle_id, task.request_id).feasible:
                    return
            actions.request_return_depot(
                obs.vehicle_id, charge=True, target_soc=cfg.charge_target_soc
            )
            self.n_charges += 1


class DECRuleLegacyFixedWaitPolicy(DECRulePolicy):
    """Frozen historical I: unconditional fixed wait (for paired historical comparison)."""

    name = "v2_I_legacy_fixed_wait"
    method_id = "v2_I_legacy_fixed_wait"

    def assignment_wait_for_request(self, ctx: AssignWaitContext) -> float:
        # Preserve historical behaviour: min(w_max, safety_margin) ignoring request.
        return float(min(self.config.w_max_s, max(0.0, self.config.safety_margin_s)))

    def expects_delayed_peer_bids(self) -> bool:
        return True
