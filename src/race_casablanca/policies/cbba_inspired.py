"""CBBA/CBAA-inspired local consensus assignment (inspired, not a verified reproduction).

Choi et al. (2009) CBBA uses iterative consensus on winning bids and agent
bundles. This adaptation keeps our registry + irreversible commitment model and
implements only the local consensus idea: claim iff own bid is best among
delivered peer bids (bundle size 1). Not claimed as exact CBBA.
"""

from __future__ import annotations

from race_casablanca.coordination.task_bids import compute_self_bid, self_should_claim
from race_casablanca.policies.dec_rule_causal import DECRuleCausalConfig, DECRuleCausalPolicy
from race_casablanca.sim.policy_api import ActionInterface, RestrictedObservation


class CBBAInspiredPolicy(DECRuleCausalPolicy):
    name = "v2_cbba_inspired"
    method_id = "v2_cbba_inspired"
    two_phase_bidding = True

    def __init__(self, *, rng_seed: int = 0, max_bundle: int = 1):
        super().__init__(config=DECRuleCausalConfig(), rng_seed=rng_seed)
        self.max_bundle = int(max_bundle)  # single-task CBAA-style; bundles >1 not implemented
        self.n_consensus_claims = 0

    def on_decision(self, obs: RestrictedObservation, actions: ActionInterface, reason: str) -> None:
        if not isinstance(obs, RestrictedObservation):
            return
        try:
            actions.get_simulator()
            raise RuntimeError("CBBAInspiredPolicy obtained live simulator")
        except PermissionError:
            pass

        cfg = self.config
        exchange_only = reason == "bid_exchange"
        assign_only = reason == "bid_assign"
        skip_comm = assign_only or reason == "message"

        # Always broadcast feasible self-bids (consensus phase).
        if not skip_comm:
            for task in sorted(obs.announced, key=lambda t: t.tw_end_s):
                if not self._should_send(obs, actions, task):
                    continue
                self._seq += 1
                bid = compute_self_bid(obs, actions, task, ttl_s=cfg.bid_ttl_s, seq=self._seq)
                if not bid.feasible:
                    continue
                payload = bid.to_payload()
                payload["race_mechanism"] = "cbba_inspired"
                actions.broadcast_task_bid(obs.vehicle_id, payload)
                key = (obs.vehicle_id, task.request_id)
                self._send_counts[key] = self._send_counts.get(key, 0) + 1
                self._cooldown[key] = float(obs.now_s) + cfg.send_cooldown_s
                self.n_sends += 1

        if exchange_only:
            return

        # Consensus claim: own bid must be unique winner among fresh peers.
        owned = sum(1 for t in obs.announced if False)  # bundle unused (max_bundle=1)
        _ = owned
        for task in sorted(obs.announced, key=lambda t: t.tw_end_s):
            own = compute_self_bid(obs, actions, task, ttl_s=cfg.bid_ttl_s, seq=self._seq)
            if not own.feasible:
                continue
            peers = self._peer_bids(obs, task.request_id)
            if self_should_claim(own, peers):
                if actions.claim_task(obs.vehicle_id, task.request_id):
                    self.n_claims += 1
                    self.n_consensus_claims += 1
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
