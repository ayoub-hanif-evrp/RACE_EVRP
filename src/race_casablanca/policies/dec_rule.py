"""RACE-DEC-rule: local deadline/energy-aware send–wait–commit controller.

Uses only local permitted information (own insertion, delivered peer bids,
public announcements). No cross-fleet feasibility oracle. SEND never mutates
ownership; claims go through ActionInterface / registry.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from race_casablanca.coordination.task_bids import TaskBid, compute_self_bid, self_should_claim
from race_casablanca.marl.staging import stable_u32
from race_casablanca.sim.policy_api import ActionInterface, AssignWaitContext, RestrictedObservation


@dataclass
class DECRuleConfig:
    safety_margin_s: float = 60.0
    w_max_s: float = 120.0
    energy_flex_send_kwh: float = 12.0
    deadline_slack_send_s: float = 450.0
    send_cooldown_s: float = 30.0
    max_local_sends_per_task: int = 1
    charge_target_soc: float = 0.70
    bid_ttl_s: float = 120.0


class DECRulePolicy:
    """Deterministic local DEC-rule compatible with OnlineSimulator hooks."""

    name = "v2_I_dec_rule"
    method_id = "v2_I_dec_rule"
    two_phase_bidding = True

    def __init__(self, config: DECRuleConfig | None = None, *, rng_seed: int = 0):
        self.config = config or DECRuleConfig()
        self.rng_seed = int(rng_seed)
        self._send_counts: dict[tuple[str, str], int] = {}
        self._cooldown: dict[tuple[str, str], float] = {}
        self._seq = 0
        self.n_sends = 0
        self.n_claims = 0
        self.n_charges = 0
        self.n_waits = 0

    def reset_episode(self) -> None:
        self._send_counts.clear()
        self._cooldown.clear()
        self._seq = 0

    def assignment_wait_for_request(self, ctx: AssignWaitContext | str, now_s: float | None = None) -> float:
        """Historical fixed wait (legacy I). Prefer ``DECRuleCausalPolicy`` for corrected waits.

        Accepts ``AssignWaitContext`` (DC-C02) or the old ``(request_id, now_s)`` signature.
        """

        # Unconditional fixed wait — documented historical defect for Prompt 04.
        return float(min(self.config.w_max_s, max(0.0, self.config.safety_margin_s)))

    def expects_delayed_peer_bids(self) -> bool:
        return True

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
        urgent = float(chk.min_deadline_slack_s or 0.0) < cfg.deadline_slack_send_s
        flex = float(chk.energy_flex_kwh or 0.0) < cfg.energy_flex_send_kwh
        if urgent or flex or peers:
            return True
        return (stable_u32("dec_open", obs.vehicle_id, rid, self.rng_seed) % 3) == 0

    def _peer_bids(self, obs: RestrictedObservation, rid: str) -> list[TaskBid]:
        out: list[TaskBid] = []
        for sid, payload in ((obs.peer_bids or {}).get(rid, {}) or {}).items():
            if sid == obs.vehicle_id or not payload:
                continue
            try:
                out.append(TaskBid.from_payload(payload))
            except (KeyError, TypeError, ValueError):
                continue
        return out

    def on_decision(
        self,
        obs: RestrictedObservation,
        actions: ActionInterface,
        reason: str,
    ) -> None:
        if not isinstance(obs, RestrictedObservation):
            return
        # Guard: must not obtain live simulator through restricted interface.
        try:
            actions.get_simulator()
            raise RuntimeError("DECRulePolicy obtained live simulator access")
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
                payload["race_mechanism"] = "dec_rule"
                actions.broadcast_task_bid(obs.vehicle_id, payload)
                key = (obs.vehicle_id, task.request_id)
                self._send_counts[key] = self._send_counts.get(key, 0) + 1
                self._cooldown[key] = float(obs.now_s) + cfg.send_cooldown_s
                self.n_sends += 1

        if exchange_only:
            return

        # Claims on physical / assign reasons.
        for task in sorted(obs.announced, key=lambda t: t.tw_end_s):
            own = compute_self_bid(obs, actions, task, ttl_s=cfg.bid_ttl_s, seq=self._seq)
            if not own.feasible:
                continue
            peers = self._peer_bids(obs, task.request_id)
            if self_should_claim(own, peers):
                if actions.claim_task(obs.vehicle_id, task.request_id):
                    self.n_claims += 1
                    return

        # Readiness charge when idle and no feasible announced pickup.
        if reason in (
            "request_release",
            "bid_assign",
            "charge_end",
            "vehicle_idle",
            "service_end",
        ):
            bat = float(obs.self_state.battery_kwh)
            bmax = float(obs.battery_kwh_max) if obs.battery_kwh_max else 40.0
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
