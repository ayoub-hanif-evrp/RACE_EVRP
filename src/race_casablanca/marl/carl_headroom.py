"""RACE-CARL counterfactual headroom probes.

Estimate expected on-time service improvement of feasible deviations from a
strong greedy+fixed-charge incumbent using paired simulator forks and CRN
synthetic futures. Selection and evaluation samples are separated.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np

from race_casablanca.demand.synthetic_futures import SyntheticFutureModel
from race_casablanca.policies.charging_controller import ChargingController
from race_casablanca.policies.greedy import GreedyInsertionPolicy
from race_casablanca.sim.feasibility_check import evaluate_insertion
from race_casablanca.sim.lookahead import clone_sim_state
from race_casablanca.sim.policy_api import ActionInterface, FullInfoObservation, RestrictedObservation
from race_casablanca.sim.types import RequestStatus, VehicleMode

CHARGE_TARGETS = (0.30, 0.40, 0.50, 0.60, 0.70, 0.80)
DevKind = Literal["claim", "charge", "defer_charge", "pair_claim_charge", "pair_charge_charge"]


@dataclass(frozen=True)
class Deviation:
    kind: DevKind
    vehicle_id: str
    request_id: str | None = None
    position: int | None = None
    target_soc: float | None = None
    vehicle_id_b: str | None = None
    request_id_b: str | None = None
    position_b: int | None = None
    target_soc_b: float | None = None
    label: str = ""


@dataclass
class HeadroomConfig:
    incumbent_target_soc: float = 0.30
    horizon_s: float = 2400.0
    n_select_futures: int = 2
    n_eval_futures: int = 3
    n_synthetic: int = 3
    max_claim_alts: int = 6
    max_charge_alts: int = 4
    probe_every_s: float = 300.0
    enable_pairs: bool = True
    max_pair_alts: int = 4
    seed: int = 0


def _incumbent_policy(target_soc: float) -> GreedyInsertionPolicy:
    return GreedyInsertionPolicy(
        charging=ChargingController(mode="charge_to_target", target_soc=float(target_soc))
    )


def _strip_unreleased(fork) -> None:
    from race_casablanca.sim.lookahead import _strip_eval_futures

    _strip_eval_futures(fork)


def _inject(fork, synth) -> None:
    from race_casablanca.sim.lookahead import _inject_synthetic

    _inject_synthetic(fork, synth)


def _truncate_horizon(fork, horizon_s: float) -> None:
    import heapq
    from race_casablanca.sim.types import Event, EventPriority, EventType

    now = float(fork.now_s)
    orig_end = float(fork.shift_end_s)
    h_end = min(orig_end, now + float(horizon_s))
    if h_end < now - 1e-9:
        h_end = now
    fork.shift_end_s = float(h_end)
    kept = []
    for ev in fork._eq:
        if ev.type in {EventType.SHIFT_END, EventType.EPISODE_END}:
            continue
        if ev.time_s + 1e-12 < now:
            continue
        if ev.time_s <= h_end + 1e-9:
            kept.append(ev)
    heapq.heapify(kept)
    fork._eq = kept
    fork._seq += 1
    heapq.heappush(
        fork._eq,
        Event(float(h_end), int(EventPriority.SHIFT_END), fork._seq, EventType.SHIFT_END, {}),
    )


def _apply_deviation(fork, dev: Deviation | None) -> bool:
    if dev is None:
        return True
    if dev.kind == "claim":
        return bool(
            fork.try_assign(dev.vehicle_id, dev.request_id, force_position=dev.position, start_leg=True)
        )
    if dev.kind == "charge":
        v = fork.vehicles[dev.vehicle_id]
        if v.busy:
            return False
        fork.request_return_depot(dev.vehicle_id, charge=True, target_soc=float(dev.target_soc))
        return True
    if dev.kind == "defer_charge":
        # no charge now; greedy fill will run without forcing charge
        return True
    if dev.kind == "pair_claim_charge":
        ok = fork.try_assign(dev.vehicle_id, dev.request_id, force_position=dev.position, start_leg=True)
        if not ok:
            return False
        v = fork.vehicles[dev.vehicle_id_b]
        if v.busy:
            return False
        fork.request_return_depot(dev.vehicle_id_b, charge=True, target_soc=float(dev.target_soc_b))
        return True
    if dev.kind == "pair_charge_charge":
        for vid, tgt in ((dev.vehicle_id, dev.target_soc), (dev.vehicle_id_b, dev.target_soc_b)):
            v = fork.vehicles[vid]
            if v.busy:
                return False
            fork.request_return_depot(vid, charge=True, target_soc=float(tgt))
        return True
    return False


def rollout_score(
    sim,
    *,
    deviation: Deviation | None,
    futures: list,
    incumbent_target_soc: float,
    horizon_s: float,
    continuation_charge_mode: str = "charge_to_target",
) -> dict[str, float]:
    fork = clone_sim_state(sim)
    _strip_unreleased(fork)
    if not _apply_deviation(fork, deviation):
        return {"on_time": -1e9, "served": -1e9, "ok": 0.0}
    for fut in futures:
        _inject(fork, fut)
    _truncate_horizon(fork, horizon_s)
    # Continuation: greedy + fixed charge (same as incumbent family)
    fork.policy = GreedyInsertionPolicy(
        charging=ChargingController(mode=continuation_charge_mode, target_soc=float(incumbent_target_soc))
    )
    fork.config.info_mode = "full"
    m = fork.run()
    return {
        "on_time": float(m.n_on_time),
        "served": float(m.n_served),
        "ot_rate": float(m.on_time_rate_all),
        "ok": 1.0,
    }


def mean_score(sim, deviation: Deviation | None, continuations: list[list], cfg: HeadroomConfig) -> dict[str, float]:
    vals = [
        rollout_score(
            sim,
            deviation=deviation,
            futures=[cont],
            incumbent_target_soc=cfg.incumbent_target_soc,
            horizon_s=cfg.horizon_s,
        )
        for cont in continuations
    ]
    ok = [v for v in vals if v["ok"] > 0]
    if not ok:
        return {"on_time": -1e9, "served": -1e9, "ot_rate": -1e9, "ok": 0.0}
    return {
        "on_time": float(np.mean([v["on_time"] for v in ok])),
        "served": float(np.mean([v["served"] for v in ok])),
        "ot_rate": float(np.mean([v["ot_rate"] for v in ok])),
        "ok": 1.0,
    }


def enumerate_deviations(sim, cfg: HeadroomConfig) -> list[Deviation]:
    from race_casablanca.sim.policy_api import build_full_observation

    obs = build_full_observation(sim)
    out: list[Deviation] = []
    # Claim alternatives: earliest deadlines, non-greedy vehicles/positions
    tasks = sorted(obs.available, key=lambda t: t.tw_end_s)[:5]
    n_claim = 0
    for task in tasks:
        scored = []
        req = sim.requests[task.request_id]
        for vid, v in sim.vehicles.items():
            if v.mode == VehicleMode.EMERGENCY_STRANDED:
                continue
            inserts = evaluate_insertion(
                v, req, sim.requests, sim.router, sim.energy, sim.depot_node, sim.payload_max, sim.shift_end_s, sim.now_s
            )
            for chk in inserts:
                if chk.feasible:
                    scored.append((float(chk.marginal_travel_s), vid, chk.insert_position))
        scored.sort(key=lambda x: x[0])
        # skip the single best (closest to incumbent greedy for this task); keep next ones + second-best vehicles
        for marg, vid, pos in scored[:3]:
            if n_claim >= cfg.max_claim_alts:
                break
            out.append(
                Deviation(
                    kind="claim",
                    vehicle_id=vid,
                    request_id=task.request_id,
                    position=pos,
                    label=f"claim:{vid}:{task.request_id}:{pos}",
                )
            )
            n_claim += 1

    # Charge alternatives for idle vehicles
    n_chg = 0
    idle = []
    for vid, v in sim.vehicles.items():
        if v.busy or v.mode == VehicleMode.EMERGENCY_STRANDED:
            continue
        if any(s.kind == "pickup" for s in v.plan):
            continue
        if any(str(s.kind).startswith("depot") for s in v.plan):
            continue
        idle.append(vid)
        bmax = float(sim.energy.battery_kwh_max)
        soc = float(v.battery_kwh) / bmax if bmax > 0 else 1.0
        for tgt in CHARGE_TARGETS:
            if tgt <= soc + 1e-6:
                continue
            if abs(tgt - cfg.incumbent_target_soc) < 1e-9:
                continue
            if n_chg >= cfg.max_charge_alts:
                break
            out.append(
                Deviation(
                    kind="charge",
                    vehicle_id=vid,
                    target_soc=float(tgt),
                    label=f"charge:{vid}:{tgt:.2f}",
                )
            )
            n_chg += 1
        # defer charging (serve-first)
        out.append(Deviation(kind="defer_charge", vehicle_id=vid, label=f"defer_charge:{vid}"))

    # Two-vehicle coordinated deviations
    if cfg.enable_pairs and len(idle) >= 2:
        n_pair = 0
        a, b = idle[0], idle[1]
        bmax = float(sim.energy.battery_kwh_max)
        soc_a = float(sim.vehicles[a].battery_kwh) / bmax
        soc_b = float(sim.vehicles[b].battery_kwh) / bmax
        for ta in (0.3, 0.5, 0.7):
            for tb in (0.3, 0.5, 0.7):
                if ta <= soc_a + 1e-6 or tb <= soc_b + 1e-6:
                    continue
                if n_pair >= cfg.max_pair_alts:
                    break
                out.append(
                    Deviation(
                        kind="pair_charge_charge",
                        vehicle_id=a,
                        target_soc=float(ta),
                        vehicle_id_b=b,
                        target_soc_b=float(tb),
                        label=f"pair_chg:{a}:{ta:.2f}|{b}:{tb:.2f}",
                    )
                )
                n_pair += 1
        # claim + charge complementarity
        if tasks and n_pair < cfg.max_pair_alts:
            req = sim.requests[tasks[0].request_id]
            for vid in sim.vehicles:
                inserts = evaluate_insertion(
                    sim.vehicles[vid], req, sim.requests, sim.router, sim.energy, sim.depot_node, sim.payload_max, sim.shift_end_s, sim.now_s
                )
                feas = [c for c in inserts if c.feasible]
                if not feas:
                    continue
                other = next((x for x in idle if x != vid), None)
                if other is None:
                    continue
                soc_o = float(sim.vehicles[other].battery_kwh) / bmax
                tgt = 0.5 if soc_o < 0.5 else 0.7
                if tgt <= soc_o + 1e-6:
                    continue
                out.append(
                    Deviation(
                        kind="pair_claim_charge",
                        vehicle_id=vid,
                        request_id=req.request_id,
                        position=feas[0].insert_position,
                        vehicle_id_b=other,
                        target_soc_b=float(tgt),
                        label=f"pair_claim_chg:{vid}:{req.request_id}|{other}:{tgt:.2f}",
                    )
                )
                break
    # unique labels
    seen = set()
    uniq = []
    for d in out:
        if d.label in seen:
            continue
        seen.add(d.label)
        uniq.append(d)
    return uniq


@dataclass
class HeadroomProbePolicy:
    """Live policy = incumbent greedy; periodically probes deviations without applying them."""

    config: HeadroomConfig = field(default_factory=HeadroomConfig)
    name: str = "carl_headroom_probe"
    records: list[dict[str, Any]] = field(default_factory=list)
    _last_probe_s: float = -1e18
    _future_model: SyntheticFutureModel | None = None
    n_probes: int = 0

    def _model(self) -> SyntheticFutureModel:
        if self._future_model is None:
            self._future_model = SyntheticFutureModel.from_training()
        return self._future_model

    def _sample_futures(self, sim, n: int, prefix: str) -> list[list]:
        rng = np.random.default_rng(self.config.seed + int(sim.now_s) // 60 + hash(prefix) % 997)
        model = self._model()
        return [
            model.sample_continuation(
                rng,
                now_s=float(sim.now_s),
                shift_end_s=float(sim.shift_end_s),
                n_requests=self.config.n_synthetic,
                prefix=f"{prefix}{k}",
            )
            for k in range(n)
        ]

    def on_decision(
        self,
        obs: FullInfoObservation | RestrictedObservation,
        actions: ActionInterface,
        reason: str,
    ) -> None:
        if not isinstance(obs, FullInfoObservation):
            return
        if reason == "message":
            return
        sim = actions._sim
        cfg = self.config
        # Probe at intervals
        do_probe = (sim.now_s - self._last_probe_s) >= cfg.probe_every_s or reason == "request_release"
        if do_probe and reason in ("request_release", "charge_end", "vehicle_idle", "service_end", "bid_assign"):
            self._last_probe_s = float(sim.now_s)
            self.n_probes += 1
            select_f = self._sample_futures(sim, cfg.n_select_futures, "sel")
            eval_f = self._sample_futures(sim, cfg.n_eval_futures, "ev")
            base_sel = mean_score(sim, None, select_f, cfg)
            base_ev = mean_score(sim, None, eval_f, cfg)
            devs = enumerate_deviations(sim, cfg)
            # rank on selection futures
            ranked = []
            for d in devs:
                sc = mean_score(sim, d, select_f, cfg)
                if sc["ok"] <= 0:
                    continue
                ranked.append((sc["on_time"] - base_sel["on_time"], d, sc))
            ranked.sort(key=lambda x: -x[0])
            # evaluate top-k on held-out futures
            for delta_sel, d, _ in ranked[:5]:
                sc_ev = mean_score(sim, d, eval_f, cfg)
                if sc_ev["ok"] <= 0:
                    continue
                delta_ev = float(sc_ev["on_time"] - base_ev["on_time"])
                self.records.append(
                    {
                        "t": float(sim.now_s),
                        "reason": reason,
                        "label": d.label,
                        "kind": d.kind,
                        "delta_on_time_select": float(delta_sel),
                        "delta_on_time_eval": float(delta_ev),
                        "base_on_time_eval": float(base_ev["on_time"]),
                        "alt_on_time_eval": float(sc_ev["on_time"]),
                        "beneficial_eval": bool(delta_ev > 0.05),
                        "family": (
                            "pair"
                            if d.kind.startswith("pair")
                            else ("charge" if "charge" in d.kind else "assignment")
                        ),
                    }
                )

        # Always execute incumbent
        _incumbent_policy(cfg.incumbent_target_soc).on_decision(obs, actions, reason)
