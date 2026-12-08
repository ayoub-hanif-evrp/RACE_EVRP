"""AC-DMTA-inspired decision-triggered communication (inspired, not a reproduction).

Zhao et al., Drones 2026 (AC-DMTA): send when local information is stale enough
that a fresher peer bid could change the assignment; interval/certificate ideas
simplified here to TTL freshness + claim-stability gate.

This is NOT verified as faithful AC-DMTA. Overlap with DEC-value send suppression
is disclosed in LITERATURE_AND_ADAPTATION.md.
"""

from __future__ import annotations

from race_casablanca.coordination.task_bids import compute_self_bid, self_should_claim
from race_casablanca.policies.dec_rule_causal import DECRuleCausalConfig, DECRuleCausalPolicy
from race_casablanca.sim.policy_api import ActionInterface, RestrictedObservation


class ACDMTAInspiredConfig(DECRuleCausalConfig):
    stale_age_s: float = 45.0  # re-send if best peer bid older than this
    suppress_when_stable: bool = True


class ACDMTAInspiredPolicy(DECRuleCausalPolicy):
    name = "v2_ac_dmta_inspired"
    method_id = "v2_ac_dmta_inspired"
    two_phase_bidding = True

    def __init__(self, config: ACDMTAInspiredConfig | None = None, *, rng_seed: int = 0):
        super().__init__(config=config or ACDMTAInspiredConfig(), rng_seed=rng_seed)
        self.config: ACDMTAInspiredConfig = self.config  # type: ignore[assignment]
        self.n_sends_triggered = 0
        self.n_sends_suppressed_stable = 0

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
        peers = self._peer_bids(obs, rid)
        own = compute_self_bid(obs, actions, task, ttl_s=cfg.bid_ttl_s, seq=self._seq)
        # Decision-triggered: send only if no fresh peer that already dominates/ties claim,
        # or best peer info is stale.
        if cfg.suppress_when_stable and peers:
            ages = [max(0.0, float(obs.now_s) - float(p.as_of_s)) for p in peers]
            youngest = min(ages) if ages else 1e18
            would_claim = self_should_claim(own, peers)
            # If we would not claim (peer better) and peer is fresh → no send needed.
            if (not would_claim) and youngest <= cfg.stale_age_s:
                self.n_sends_suppressed_stable += 1
                return False
            # If we would claim and peers already agree we are best and fresh → suppress.
            if would_claim and youngest <= cfg.stale_age_s and len(peers) >= 1:
                self.n_sends_suppressed_stable += 1
                return False
        return True

    def on_decision(self, obs: RestrictedObservation, actions: ActionInterface, reason: str) -> None:
        if not isinstance(obs, RestrictedObservation):
            return
        try:
            actions.get_simulator()
            raise RuntimeError("ACDMTAInspiredPolicy obtained live simulator")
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
                bid = compute_self_bid(obs, actions, task, ttl_s=cfg.bid_ttl_s, seq=self._seq)
                if not bid.feasible:
                    continue
                payload = bid.to_payload()
                payload["race_mechanism"] = "ac_dmta_inspired"
                payload["stale_gate"] = True
                actions.broadcast_task_bid(obs.vehicle_id, payload)
                key = (obs.vehicle_id, task.request_id)
                self._send_counts[key] = self._send_counts.get(key, 0) + 1
                self._cooldown[key] = float(obs.now_s) + cfg.send_cooldown_s
                self.n_sends += 1
                self.n_sends_triggered += 1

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

        if reason in ("request_release", "bid_assign", "charge_end", "vehicle_idle", "service_end"):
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
