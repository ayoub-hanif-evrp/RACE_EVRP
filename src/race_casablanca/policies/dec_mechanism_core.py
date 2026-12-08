"""Same-core mechanism variants V0–V4 + placebo / send-disabled (Prompt 04 Task 3).

All variants share the DEC operational core (local insertion witness, registry claims,
depot charging menu). Interventions differ only by:
  - commitment timing (immediate vs causal wait)
  - peer communication (send / receive / ignore)
  - operational value estimator (DEC-Value Q vs travel-primary rule)

Do NOT artificially delay no-communication policies.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from race_casablanca.coordination.task_bids import TaskBid, compute_self_bid, self_should_claim
from race_casablanca.policies.dec_rule import DECRuleConfig, DECRulePolicy
from race_casablanca.policies.dec_rule_causal import DECRuleCausalConfig, DECRuleCausalPolicy
from race_casablanca.policies.dec_value import DECValueConfig, DECValuePolicy
from race_casablanca.sim.policy_api import ActionInterface, AssignWaitContext, RestrictedObservation

VariantId = Literal["V0", "V1", "V2", "V3", "V4", "V2_placebo", "V2_nosend", "V4_placebo", "V4_nosend"]


@dataclass
class MechanismCounters:
    n_assignment_changes_from_info: int = 0
    n_beneficial_owner_guess: int = 0  # filled by offline auditor, not online
    n_stale_bid_deferrals: int = 0
    n_claims: int = 0
    n_rejected_claims: int = 0
    n_sends: int = 0
    n_waits: int = 0
    n_charges: int = 0
    n_send_suppressed: int = 0
    last_q: dict[str, float] | None = None


class _ImmediateNoComm(DECRulePolicy):
    """V0: immediate local commitment; no peer send; no value estimator."""

    name = "mech_V0_immediate_nocomm"
    method_id = "mech_V0"
    two_phase_bidding = True

    def __init__(self, *, rng_seed: int = 0):
        super().__init__(config=DECRuleConfig(), rng_seed=rng_seed)
        self.counters = MechanismCounters()

    def expects_delayed_peer_bids(self) -> bool:
        return False

    def assignment_wait_for_request(self, ctx: AssignWaitContext | str, now_s: float | None = None) -> float:
        return 0.0

    def _should_send(self, obs, actions, task) -> bool:
        return False

    def on_decision(self, obs: RestrictedObservation, actions: ActionInterface, reason: str) -> None:
        if not isinstance(obs, RestrictedObservation):
            return
        if reason == "bid_exchange":
            return  # no send
        for task in sorted(obs.announced, key=lambda t: t.tw_end_s):
            own = compute_self_bid(obs, actions, task, ttl_s=self.config.bid_ttl_s, seq=self._seq)
            if not own.feasible:
                continue
            # No peer consideration
            if actions.claim_task(obs.vehicle_id, task.request_id):
                self.n_claims += 1
                self.counters.n_claims += 1
                return
            self.counters.n_rejected_claims += 1
        if reason in ("request_release", "bid_assign", "charge_end", "vehicle_idle", "service_end"):
            bmax = 40.0 if obs.battery_kwh_max is None else float(obs.battery_kwh_max)
            bat = float(obs.self_state.battery_kwh)
            target = self.config.charge_target_soc * bmax
            if bat >= target - 1e-6:
                return
            for task in obs.announced:
                if actions.check_insertion(obs.vehicle_id, task.request_id).feasible:
                    return
            actions.request_return_depot(
                obs.vehicle_id, charge=True, target_soc=self.config.charge_target_soc
            )
            self.n_charges += 1
            self.counters.n_charges += 1


class _CausalNoComm(DECRuleCausalPolicy):
    """V1: causal wait hook present but expects no delayed peers → wait always 0; no send."""

    name = "mech_V1_causal_nocomm"
    method_id = "mech_V1"
    two_phase_bidding = True

    def __init__(self, *, rng_seed: int = 0):
        super().__init__(config=DECRuleCausalConfig(), rng_seed=rng_seed)
        self.counters = MechanismCounters()

    def expects_delayed_peer_bids(self) -> bool:
        return False

    def _should_send(self, obs, actions, task) -> bool:
        return False

    def on_decision(self, obs: RestrictedObservation, actions: ActionInterface, reason: str) -> None:
        if not isinstance(obs, RestrictedObservation):
            return
        if reason == "bid_exchange":
            return
        for task in sorted(obs.announced, key=lambda t: t.tw_end_s):
            own = compute_self_bid(obs, actions, task, ttl_s=self.config.bid_ttl_s, seq=self._seq)
            if not own.feasible:
                continue
            if actions.claim_task(obs.vehicle_id, task.request_id):
                self.n_claims += 1
                self.counters.n_claims += 1
                return
            self.counters.n_rejected_claims += 1
        if reason in ("request_release", "bid_assign", "charge_end", "vehicle_idle", "service_end"):
            bmax = self._battery_max(obs)
            bat = float(obs.self_state.battery_kwh)
            target = self.config.charge_target_soc * bmax
            if bat >= target - 1e-6:
                return
            for task in obs.announced:
                if actions.check_insertion(obs.vehicle_id, task.request_id).feasible:
                    return
            actions.request_return_depot(
                obs.vehicle_id, charge=True, target_soc=self.config.charge_target_soc
            )
            self.n_charges += 1
            self.counters.n_charges += 1


class _CausalPeer(DECRuleCausalPolicy):
    """V2: causal timing + real peer communication (DEC-rule-causal)."""

    name = "mech_V2_causal_peer"
    method_id = "mech_V2"
    two_phase_bidding = True

    def __init__(self, *, rng_seed: int = 0, ignore_peer_bids: bool = False, allow_send: bool = True):
        super().__init__(config=DECRuleCausalConfig(), rng_seed=rng_seed)
        self.ignore_peer_bids = bool(ignore_peer_bids)
        self.allow_send = bool(allow_send)
        self.counters = MechanismCounters()

    def expects_delayed_peer_bids(self) -> bool:
        return bool(self.allow_send) and not self.ignore_peer_bids

    def _should_send(self, obs, actions, task) -> bool:
        if not self.allow_send:
            self.counters.n_send_suppressed += 1
            return False
        return super()._should_send(obs, actions, task)

    def on_decision(self, obs: RestrictedObservation, actions: ActionInterface, reason: str) -> None:
        if not isinstance(obs, RestrictedObservation):
            return
        try:
            actions.get_simulator()
            raise RuntimeError("mechanism policy obtained live simulator")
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
                payload["race_mechanism"] = self.method_id
                if self.ignore_peer_bids:
                    payload["placebo"] = True
                    # Scramble ranking fields so recipients cannot use content
                    payload["marginal_travel_s"] = 1e9
                    payload["feasible"] = True  # still looks like a bid shell
                actions.broadcast_task_bid(obs.vehicle_id, payload)
                key = (obs.vehicle_id, task.request_id)
                self._send_counts[key] = self._send_counts.get(key, 0) + 1
                self._cooldown[key] = float(obs.now_s) + cfg.send_cooldown_s
                self.n_sends += 1
                self.counters.n_sends += 1

        if exchange_only:
            return

        for task in sorted(obs.announced, key=lambda t: t.tw_end_s):
            own = compute_self_bid(obs, actions, task, ttl_s=cfg.bid_ttl_s, seq=self._seq)
            if not own.feasible:
                continue
            peers = self._peer_bids(obs, task.request_id)
            would_without = True  # local-only would claim
            would_with = self_should_claim(
                own, peers, ignore_peer_bids=self.ignore_peer_bids
            )
            if would_without and not would_with:
                self.counters.n_assignment_changes_from_info += 1
                # Stale check: any peer expired?
                for p in peers:
                    if not p.is_fresh(obs.now_s):
                        self.counters.n_stale_bid_deferrals += 1
                        break
            if would_with:
                if actions.claim_task(obs.vehicle_id, task.request_id):
                    self.n_claims += 1
                    self.counters.n_claims += 1
                    return
                self.counters.n_rejected_claims += 1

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
            self.counters.n_charges += 1


class _ValueNoComm(DECValuePolicy):
    """V3: causal timing + operational value estimator; peer send disabled."""

    name = "mech_V3_value_nocomm"
    method_id = "mech_V3"
    two_phase_bidding = True

    def __init__(self, *, rng_seed: int = 0):
        super().__init__(config=DECValueConfig(), rng_seed=rng_seed)
        self.counters = MechanismCounters()

    def expects_delayed_peer_bids(self) -> bool:
        return False

    def _should_send(self, obs, actions, task) -> bool:
        # Still compute Q for diagnostics; never send.
        q = self._q_values(obs, actions, task)
        self.last_q = q
        self.counters.last_q = dict(q)
        self.counters.n_send_suppressed += 1
        return False

    def on_decision(self, obs: RestrictedObservation, actions: ActionInterface, reason: str) -> None:
        if not isinstance(obs, RestrictedObservation):
            return
        if reason == "bid_exchange":
            # Evaluate Q but do not send
            for task in sorted(obs.announced, key=lambda t: t.tw_end_s):
                self._should_send(obs, actions, task)
            return
        for task in sorted(obs.announced, key=lambda t: t.tw_end_s):
            own = compute_self_bid(obs, actions, task, ttl_s=self.config.bid_ttl_s, seq=self._seq)
            if not own.feasible:
                continue
            q = self._q_values(obs, actions, task)
            self.counters.last_q = dict(q)
            # Use value estimator: claim only if COMMIT beats CHARGE/DEFER
            if q.get("COMMIT", 0.0) < q.get("CHARGE", -1.0) and q.get("CHARGE", -1.0) > 0:
                continue
            if actions.claim_task(obs.vehicle_id, task.request_id):
                self.n_claims += 1
                self.counters.n_claims += 1
                return
            self.counters.n_rejected_claims += 1
        if reason in ("request_release", "bid_assign", "charge_end", "vehicle_idle", "service_end"):
            bmax = self._battery_max(obs)
            bat = float(obs.self_state.battery_kwh)
            target = self.config.charge_target_soc * bmax
            # Value-aware charge: charge when CHARGE Q high or bat below target with no feasible task
            any_feas = any(
                actions.check_insertion(obs.vehicle_id, t.request_id).feasible for t in obs.announced
            )
            if bat >= target - 1e-6 or any_feas:
                return
            actions.request_return_depot(
                obs.vehicle_id, charge=True, target_soc=self.config.charge_target_soc
            )
            self.n_charges += 1
            self.counters.n_charges += 1


class _ValuePeer(DECValuePolicy):
    """V4: full DEC-Value with peer communication."""

    name = "mech_V4_value_peer"
    method_id = "mech_V4"
    two_phase_bidding = True

    def __init__(self, *, rng_seed: int = 0, ignore_peer_bids: bool = False, allow_send: bool = True):
        super().__init__(config=DECValueConfig(), rng_seed=rng_seed)
        self.ignore_peer_bids = bool(ignore_peer_bids)
        self.allow_send = bool(allow_send)
        self.counters = MechanismCounters()

    def expects_delayed_peer_bids(self) -> bool:
        return bool(self.allow_send) and not self.ignore_peer_bids

    def _should_send(self, obs, actions, task) -> bool:
        if not self.allow_send:
            self.counters.n_send_suppressed += 1
            return False
        return super()._should_send(obs, actions, task)

    def on_decision(self, obs: RestrictedObservation, actions: ActionInterface, reason: str) -> None:
        # Reuse DECValuePolicy body but track counters + placebo scramble
        if not isinstance(obs, RestrictedObservation):
            return
        try:
            actions.get_simulator()
            raise RuntimeError("mechanism policy obtained live simulator")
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
                payload["race_mechanism"] = self.method_id
                if self.ignore_peer_bids:
                    payload["placebo"] = True
                    payload["marginal_travel_s"] = 1e9
                actions.broadcast_task_bid(obs.vehicle_id, payload)
                key = (obs.vehicle_id, task.request_id)
                self._send_counts[key] = self._send_counts.get(key, 0) + 1
                self._cooldown[key] = float(obs.now_s) + cfg.send_cooldown_s
                self.n_sends += 1
                self.counters.n_sends += 1
                self.n_send_by_voi += 1

        if exchange_only:
            return

        for task in sorted(obs.announced, key=lambda t: t.tw_end_s):
            own = compute_self_bid(obs, actions, task, ttl_s=cfg.bid_ttl_s, seq=self._seq)
            if not own.feasible:
                continue
            peers = self._peer_bids(obs, task.request_id)
            would_with = self_should_claim(
                own, peers, ignore_peer_bids=self.ignore_peer_bids
            )
            if (not self.ignore_peer_bids) and peers and not would_with:
                self.counters.n_assignment_changes_from_info += 1
            if would_with:
                if actions.claim_task(obs.vehicle_id, task.request_id):
                    self.n_claims += 1
                    self.counters.n_claims += 1
                    return
                self.counters.n_rejected_claims += 1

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
            self.counters.n_charges += 1


def make_mechanism_variant(variant: VariantId, *, rng_seed: int = 0) -> Any:
    """Factory for V0–V4 and ablations."""

    if variant == "V0":
        return _ImmediateNoComm(rng_seed=rng_seed)
    if variant == "V1":
        return _CausalNoComm(rng_seed=rng_seed)
    if variant == "V2":
        return _CausalPeer(rng_seed=rng_seed)
    if variant == "V2_placebo":
        return _CausalPeer(rng_seed=rng_seed, ignore_peer_bids=True, allow_send=True)
    if variant == "V2_nosend":
        return _CausalPeer(rng_seed=rng_seed, ignore_peer_bids=False, allow_send=False)
    if variant == "V3":
        return _ValueNoComm(rng_seed=rng_seed)
    if variant == "V4":
        return _ValuePeer(rng_seed=rng_seed)
    if variant == "V4_placebo":
        return _ValuePeer(rng_seed=rng_seed, ignore_peer_bids=True, allow_send=True)
    if variant == "V4_nosend":
        return _ValuePeer(rng_seed=rng_seed, ignore_peer_bids=False, allow_send=False)
    raise ValueError(f"unknown mechanism variant {variant}")


VARIANT_IDS: tuple[VariantId, ...] = (
    "V0",
    "V1",
    "V2",
    "V2_placebo",
    "V2_nosend",
    "V3",
    "V4",
    "V4_placebo",
    "V4_nosend",
)
