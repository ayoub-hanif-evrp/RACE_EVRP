"""RACE-EO: centralized demand-aware fleet serviceability optimization.

Q(s,a) = expected committed on-time service + unmatched-request potential
Estimated via lightweight maximum-weight matching between projected vehicle
readiness and announced (plus optional causal future) demand. Each request
contributes at most once. Charging targets/timing are endogenous candidates.

Variants
--------
- EODeterministicPolicy: announced demand only
- EOAnticipatoryPolicy: + small CRN future-demand scenarios

Ablation flags isolate adaptive targets, timing, fleet matching, anticipation,
and joint assignment/charging. This is a research candidate — not a novelty claim.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field, replace
from typing import Any, Literal

import numpy as np

from race_casablanca.sim.feasibility_check import (
    projected_state_after_lock,
    simulate_plan_conservative,
)
from race_casablanca.sim.policy_api import ActionInterface, FullInfoObservation, RestrictedObservation
from race_casablanca.sim.types import Request, RequestStatus, Stop, VehicleMode

CHARGE_MENU: tuple[float, ...] = (0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 1.00)
ActionKind = Literal["noop", "claim", "charge"]


@dataclass(frozen=True)
class EOAction:
    kind: ActionKind
    vehicle_id: str | None = None
    request_id: str | None = None
    position: int | None = None
    target_soc: float | None = None
    label: str = ""


@dataclass
class VehicleReadiness:
    vehicle_id: str
    node: int
    ready_s: float
    battery_kwh: float
    load_kg: float
    committed_ids: tuple[str, ...] = ()


@dataclass
class RaceEOConfig:
    anticipatory: bool = False
    n_scenarios: int = 3
    n_synthetic_requests: int = 4
    charge_menu: tuple[float, ...] = CHARGE_MENU
    use_fleet_matching: bool = False
    adaptive_charge_targets: bool = True
    adaptive_charge_timing: bool = True
    joint_assign_charge: bool = True
    sequence_depth: int = 2
    max_claim_candidates: int = 16
    max_charge_candidates: int = 12
    time_budget_s: float = 0.30
    fixed_charge_soc: float = 0.50
    charge_improvement_margin: float = 0.08
    demand_charge_cap_soc: float = 0.60
    critical_soc: float = 0.25
    future_weight: float = 0.25
    seed: int = 0


def _travel_s(sim, node_a: int, node_b: int, ready_s: float) -> float:
    rt = sim.router.route(int(node_a), int(node_b), float(ready_s))
    return float(rt.duration_s)


def _energy_to(sim, node_a: int, node_b: int, ready_s: float) -> float:
    rt = sim.router.route(int(node_a), int(node_b), float(ready_s))
    return float(sim.energy.conservative_kwh(rt.length_m))


def project_fleet_readiness(sim) -> dict[str, VehicleReadiness]:
    """Availability after locked activity + remaining committed pickups."""

    out: dict[str, VehicleReadiness] = {}
    for vid, v in sim.vehicles.items():
        if v.mode == VehicleMode.EMERGENCY_STRANDED:
            out[vid] = VehicleReadiness(
                vehicle_id=vid,
                node=int(v.node),
                ready_s=float(sim.now_s),
                battery_kwh=float(v.battery_kwh),
                load_kg=float(v.load_kg),
            )
            continue
        proj = projected_state_after_lock(
            v, sim.requests, sim.router, sim.energy, sim.depot_node, sim.now_s
        )
        committed = [
            s.request_id
            for s in v.plan
            if s.kind == "pickup" and s.request_id and s.request_id not in proj.locked_request_ids
        ]
        locked = [rid for rid in proj.locked_request_ids if rid]
        all_commit = tuple(dict.fromkeys([*locked, *committed]))
        if committed:
            plan = [Stop("pickup", rid, sim.requests[rid].snap_node) for rid in committed]
            chk = simulate_plan_conservative(
                proj,
                plan,
                sim.requests,
                sim.router,
                sim.energy,
                sim.depot_node,
                sim.payload_max,
                sim.shift_end_s,
            )
            if chk.feasible:
                node = proj.node
                t = proj.ready_s
                bat = proj.battery_kwh
                load = proj.load_kg
                for rid in committed:
                    req = sim.requests[rid]
                    e = _energy_to(sim, node, req.snap_node, t)
                    bat -= e
                    t = max(t + _travel_s(sim, node, req.snap_node, t), req.tw_start_s) + float(req.service_s)
                    node = int(req.snap_node)
                    load += float(req.weight_kg)
                out[vid] = VehicleReadiness(
                    vehicle_id=vid,
                    node=int(node),
                    ready_s=float(t),
                    battery_kwh=float(bat),
                    load_kg=float(load),
                    committed_ids=all_commit,
                )
                continue
        out[vid] = VehicleReadiness(
            vehicle_id=vid,
            node=int(proj.node),
            ready_s=float(proj.ready_s),
            battery_kwh=float(proj.battery_kwh),
            load_kg=float(proj.load_kg),
            committed_ids=all_commit,
        )
    return out


def _request_feasible_from(
    sim,
    ready: VehicleReadiness,
    req: Request,
) -> tuple[bool, float, float, VehicleReadiness | None]:
    if float(req.tw_end_s) <= float(sim.now_s):
        return False, 0.0, 0.0, None
    try:
        e_to = _energy_to(sim, ready.node, req.snap_node, ready.ready_s)
        travel = _travel_s(sim, ready.node, req.snap_node, ready.ready_s)
    except Exception:  # noqa: BLE001
        return False, 0.0, 0.0, None
    arrive = ready.ready_s + travel
    start = max(arrive, float(req.tw_start_s))
    done = start + float(req.service_s)
    if done > float(req.tw_end_s) + 1e-9:
        return False, 0.0, 0.0, None
    if done > float(sim.shift_end_s) + 1e-9:
        return False, 0.0, 0.0, None
    bat = ready.battery_kwh - e_to
    if bat < float(sim.energy.reserve_kwh) - 1e-9:
        return False, 0.0, 0.0, None
    try:
        e_dep = _energy_to(sim, req.snap_node, sim.depot_node, done)
    except Exception:  # noqa: BLE001
        return False, 0.0, 0.0, None
    if bat - e_dep < float(sim.energy.reserve_kwh) - 1e-9:
        return False, 0.0, 0.0, None
    slack = float(req.tw_end_s) - done
    nxt = VehicleReadiness(
        vehicle_id=ready.vehicle_id,
        node=int(req.snap_node),
        ready_s=float(done),
        battery_kwh=float(bat),
        load_kg=float(ready.load_kg) + float(req.weight_kg),
        committed_ids=ready.committed_ids + (req.request_id,),
    )
    return True, float(travel), float(slack), nxt


def _edge_weight(travel_s: float, slack_s: float, *, future: bool = False, future_weight: float = 0.25) -> float:
    base = float(future_weight) if future else 1.0
    return base + 0.05 * (1.0 / (1.0 + travel_s / 600.0)) + 0.02 * min(1.0, max(0.0, slack_s) / 1800.0)


def max_weight_sequence_matching(
    sim,
    readiness: dict[str, VehicleReadiness],
    requests: list[Request],
    *,
    depth: int = 2,
    future_ids: set[str] | None = None,
    future_weight: float = 0.25,
) -> float:
    """Exact max-weight bipartite matching (Hungarian), then optional residual depth."""
    if not requests or not readiness:
        return 0.0
    from scipy.optimize import linear_sum_assignment

    future_ids = future_ids or set()
    vehicles = [vid for vid, ready in readiness.items() if ready.battery_kwh >= float(sim.energy.reserve_kwh)]
    if not vehicles:
        return 0.0
    req_ids = [r.request_id for r in requests]
    req_by = {r.request_id: r for r in requests}
    nxt_map: dict[tuple[str, str], VehicleReadiness] = {}
    wmat = np.zeros((len(vehicles), len(req_ids)), dtype=float)
    for i, vid in enumerate(vehicles):
        ready = readiness[vid]
        for j, rid in enumerate(req_ids):
            ok, travel, slack, nxt = _request_feasible_from(sim, ready, req_by[rid])
            if not ok or nxt is None:
                continue
            w = _edge_weight(
                travel, slack, future=rid in future_ids, future_weight=future_weight
            )
            wmat[i, j] = w
            nxt_map[(vid, rid)] = nxt
    row, col = linear_sum_assignment(-wmat)
    used_r: set[str] = set()
    residual: dict[str, VehicleReadiness] = {}
    total = 0.0
    for i, j in zip(row, col):
        if wmat[i, j] <= 0:
            continue
        vid, rid = vehicles[i], req_ids[j]
        used_r.add(rid)
        residual[vid] = nxt_map[(vid, rid)]
        total += float(wmat[i, j])
    for _ in range(max(0, depth - 1)):
        progressed = False
        best = None
        for vid, ready in residual.items():
            for rid, req in req_by.items():
                if rid in used_r:
                    continue
                ok, travel, slack, nxt = _request_feasible_from(sim, ready, req)
                if not ok or nxt is None:
                    continue
                w = _edge_weight(
                    travel, slack, future=rid in future_ids, future_weight=future_weight
                )
                if best is None or w > best[0]:
                    best = (w, vid, rid, nxt)
        if best is None:
            break
        w, vid, rid, nxt = best
        used_r.add(rid)
        residual[vid] = nxt
        total += float(w)
        progressed = True
        if not progressed:
            break
    return float(total)


def local_capacity_score(sim, readiness: dict[str, VehicleReadiness], requests: list[Request]) -> float:
    score = 0.0
    for ready in readiness.values():
        best = 0.0
        for req in requests:
            ok, travel, slack, _ = _request_feasible_from(sim, ready, req)
            if ok:
                best = max(best, _edge_weight(travel, slack))
        score += best
    return float(score)


def charge_candidates_for_vehicle(
    sim,
    ready: VehicleReadiness,
    cfg: RaceEOConfig,
    *,
    announced_demand: bool = False,
) -> list[float]:
    bmax = float(sim.energy.battery_kwh_max)
    soc0 = float(ready.battery_kwh) / bmax if bmax > 0 else 1.0
    if not cfg.adaptive_charge_targets:
        tgt = float(cfg.fixed_charge_soc)
        return [tgt] if tgt > soc0 + 1e-6 else []

    menu = list(cfg.charge_menu)
    for bp in getattr(sim.energy, "charge_soc_breakpoints", ()) or ():
        b = float(bp)
        if b > soc0 + 0.02:
            menu.append(round(b, 2))
    try:
        e_leg = _energy_to(sim, ready.node, sim.depot_node, ready.ready_s)
    except Exception:  # noqa: BLE001
        e_leg = 1.0
    min_kwh = float(sim.energy.reserve_kwh) + 2.0 * e_leg + 1.0
    min_soc = min(1.0, max(soc0, min_kwh / bmax))
    menu.append(round(min_soc, 2))

    # Evidence-driven refinement: with live demand, avoid long full charges.
    cap = 1.0
    if announced_demand:
        cap = float(cfg.demand_charge_cap_soc)
        if soc0 < float(cfg.critical_soc):
            cap = max(cap, 0.80)
    uniq = sorted(
        {
            round(float(x), 2)
            for x in menu
            if round(float(x), 2) > soc0 + 1e-3 and x <= cap + 1e-9
        }
    )
    if not uniq:
        return []
    pruned: list[float] = []
    last_dur = -1.0
    for tgt in uniq:
        dur = float(sim.energy.charge_duration_s(soc_from=soc0, soc_to=tgt))
        if dur <= 1.0:
            continue
        if last_dur >= 0 and dur - last_dur < 30.0 and tgt < uniq[-1]:
            continue
        pruned.append(tgt)
        last_dur = dur
    # Prefer shorter targets first under demand pressure.
    if announced_demand:
        pruned = sorted(pruned)[:4]
    return pruned[: max(1, len(cfg.charge_menu))]


def apply_action_readiness(
    sim,
    readiness: dict[str, VehicleReadiness],
    action: EOAction,
) -> dict[str, VehicleReadiness]:
    out = {k: replace(v) for k, v in readiness.items()}
    if action.kind == "noop":
        return out
    if action.kind == "claim":
        assert action.vehicle_id and action.request_id
        req = sim.requests[action.request_id]
        try:
            chk = sim.check_insertion(action.vehicle_id, action.request_id)
        except Exception:  # noqa: BLE001
            chk = None
        if chk is not None and chk.feasible:
            ready = out[action.vehicle_id]
            bat = float(chk.final_battery_kwh) if chk.final_battery_kwh else ready.battery_kwh
            t = (
                float(ready.ready_s)
                + float(chk.marginal_travel_s or 0.0)
                + float(getattr(req, "service_s", 60.0) or 60.0)
            )
            out[action.vehicle_id] = VehicleReadiness(
                vehicle_id=ready.vehicle_id,
                node=int(req.snap_node),
                ready_s=float(t),
                battery_kwh=float(bat),
                load_kg=float(ready.load_kg) + float(req.weight_kg),
                committed_ids=ready.committed_ids + (req.request_id,),
            )
            return out
        ok, _, _, nxt = _request_feasible_from(sim, out[action.vehicle_id], req)
        if ok and nxt is not None:
            out[action.vehicle_id] = nxt
        return out
    if action.kind == "charge":
        assert action.vehicle_id and action.target_soc is not None
        ready = out[action.vehicle_id]
        bmax = float(sim.energy.battery_kwh_max)
        tgt = float(action.target_soc)
        node = ready.node
        t = ready.ready_s
        bat = ready.battery_kwh
        if int(node) != int(sim.depot_node):
            try:
                bat -= _energy_to(sim, node, sim.depot_node, t)
                t += _travel_s(sim, node, sim.depot_node, t)
                node = int(sim.depot_node)
            except Exception:  # noqa: BLE001
                return out
        if bat < float(sim.energy.reserve_kwh) - 1e-6:
            return out
        soc_from = max(0.0, bat / bmax) if bmax > 0 else 0.0
        dur = float(sim.energy.charge_duration_s(soc_from=soc_from, soc_to=tgt))
        out[action.vehicle_id] = VehicleReadiness(
            vehicle_id=ready.vehicle_id,
            node=int(sim.depot_node),
            ready_s=float(t + dur),
            battery_kwh=float(tgt * bmax),
            load_kg=0.0,
            committed_ids=(),
        )
        return out
    return out


def committed_service_value(readiness: dict[str, VehicleReadiness]) -> float:
    seen: set[str] = set()
    for r in readiness.values():
        for rid in r.committed_ids:
            seen.add(rid)
    return float(len(seen))


@dataclass
class RaceEOPolicy:
    config: RaceEOConfig = field(default_factory=RaceEOConfig)
    name: str = "race_eo"
    decision_log: list[dict[str, Any]] = field(default_factory=list)
    total_eval_runtime_s: float = 0.0
    _future_model: Any = None

    def __post_init__(self) -> None:
        self.name = "race_eo_anticipatory" if self.config.anticipatory else "race_eo_deterministic"

    def _futures(self, sim) -> list[list[Request]]:
        if not self.config.anticipatory:
            return [[]]
        if self._future_model is None:
            from race_casablanca.demand.synthetic_futures import SyntheticFutureModel

            self._future_model = SyntheticFutureModel.from_training()
        rng = np.random.default_rng(self.config.seed + int(sim.now_s) // 60)
        model = self._future_model
        return [
            model.sample_continuation(
                rng,
                now_s=float(sim.now_s),
                shift_end_s=float(sim.shift_end_s),
                n_requests=self.config.n_synthetic_requests,
                prefix=f"eo{k}",
            )
            for k in range(self.config.n_scenarios)
        ]

    def _announced_requests(self, sim) -> list[Request]:
        return [r for r in sim.requests.values() if r.status == RequestStatus.AVAILABLE]

    def _score(
        self,
        sim,
        readiness: dict[str, VehicleReadiness],
        announced: list[Request],
        futures: list[list[Request]],
        action: EOAction,
    ) -> float:
        post = apply_action_readiness(sim, readiness, action)
        pool = [r for r in announced if not (action.kind == "claim" and r.request_id == action.request_id)]
        q_commit = committed_service_value(post)
        # Same sampled futures and reward definition for ALL actions (charge/claim/noop).
        use_futures = futures if self.config.anticipatory else [[]]
        if not self.config.use_fleet_matching:
            vals = []
            for fut in use_futures:
                reqs = list(pool) + list(fut)
                vals.append(local_capacity_score(sim, post, reqs))
            return q_commit + float(np.mean(vals) if vals else 0.0)

        vals = []
        for fut in use_futures:
            fut_ids = {r.request_id for r in fut}
            reqs = list(pool) + list(fut)
            vals.append(
                max_weight_sequence_matching(
                    sim,
                    post,
                    reqs,
                    depth=self.config.sequence_depth,
                    future_ids=fut_ids,
                    future_weight=self.config.future_weight,
                )
            )
        return q_commit + float(np.mean(vals) if vals else 0.0)

    def _generate_candidates(self, sim, readiness: dict[str, VehicleReadiness]) -> list[EOAction]:
        cfg = self.config
        cands: list[EOAction] = [EOAction(kind="noop", label="noop")]
        announced = self._announced_requests(sim)
        tasks = sorted(announced, key=lambda r: r.tw_end_s)[:6]
        n_claim = 0
        for req in tasks:
            scored: list[tuple[float, str, int | None]] = []
            for vid in sim.vehicles:
                chk = sim.check_insertion(vid, req.request_id)
                if not chk.feasible:
                    continue
                scored.append((float(chk.marginal_travel_s), vid, chk.insert_position))
            scored.sort(key=lambda x: x[0])
            for marg, vid, pos in scored[:3]:
                if n_claim >= cfg.max_claim_candidates:
                    break
                cands.append(
                    EOAction(
                        kind="claim",
                        vehicle_id=vid,
                        request_id=req.request_id,
                        position=pos,
                        label=f"claim:{vid}:{req.request_id}",
                    )
                )
                n_claim += 1

        if not cfg.adaptive_charge_timing and not cfg.joint_assign_charge:
            return cands

        n_chg = 0
        for vid, v in sim.vehicles.items():
            if v.busy or v.mode == VehicleMode.EMERGENCY_STRANDED:
                continue
            if any(s.kind == "pickup" for s in v.plan):
                continue
            if any(str(s.kind).startswith("depot") for s in v.plan):
                continue
            ready = readiness[vid]
            bmax = float(sim.energy.battery_kwh_max)
            soc0 = float(ready.battery_kwh) / bmax if bmax > 0 else 1.0
            urgent_claimable = False
            any_claimable = False
            for req in announced:
                ok, _, _, _ = _request_feasible_from(sim, ready, req)
                if not ok:
                    continue
                any_claimable = True
                if req.tw_end_s <= sim.now_s + 1800.0:
                    urgent_claimable = True
                    break
            # Skip charging only for urgent live service opportunities, or when timing ablation disables it.
            if urgent_claimable and soc0 >= float(cfg.critical_soc) and cfg.adaptive_charge_timing:
                continue
            if any_claimable and not cfg.adaptive_charge_timing:
                continue
            targets = charge_candidates_for_vehicle(
                sim, ready, cfg, announced_demand=bool(announced)
            )
            for tgt in targets:
                if n_chg >= cfg.max_charge_candidates:
                    break
                cands.append(
                    EOAction(
                        kind="charge",
                        vehicle_id=vid,
                        target_soc=float(tgt),
                        label=f"charge:{vid}:{tgt:.2f}",
                    )
                )
                n_chg += 1
            if not cfg.joint_assign_charge:
                break
        return cands

    def _commit(self, actions: ActionInterface, action: EOAction) -> None:
        if action.kind == "noop":
            return
        if action.kind == "claim":
            assert action.vehicle_id and action.request_id
            actions.claim_task(action.vehicle_id, action.request_id, force_position=action.position)
            return
        if action.kind == "charge":
            assert action.vehicle_id and action.target_soc is not None
            actions.request_return_depot(
                action.vehicle_id, charge=True, target_soc=float(action.target_soc)
            )

    def _fill_claims(self, sim, actions: ActionInterface) -> None:
        announced = sorted(self._announced_requests(sim), key=lambda r: r.tw_end_s)
        for req in announced:
            best_v, best_pos, best_c = None, None, None
            for vid in sim.vehicles:
                chk = actions.check_insertion(vid, req.request_id)
                if not chk.feasible:
                    continue
                if best_c is None or chk.marginal_travel_s < best_c:
                    best_c = chk.marginal_travel_s
                    best_v = vid
                    best_pos = chk.insert_position
            if best_v is not None:
                actions.claim_task(best_v, req.request_id, force_position=best_pos)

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
        t0 = time.perf_counter()
        deadline = t0 + float(self.config.time_budget_s)

        readiness = project_fleet_readiness(sim)
        announced = self._announced_requests(sim)
        futures = self._futures(sim)
        cands = self._generate_candidates(sim, readiness)
        if not cands:
            return

        scored: list[tuple[EOAction, float]] = []
        for a in cands:
            if time.perf_counter() > deadline:
                break
            q = self._score(sim, readiness, announced, futures, a)
            scored.append((a, float(q)))
        if not scored:
            return
        best_non_charge_q = max((q for a, q in scored if a.kind != "charge"), default=-1e18)
        best_a = scored[0][0]
        best_key = None
        for a, q in scored:
            if a.kind == "charge" and q < best_non_charge_q + float(self.config.charge_improvement_margin):
                continue
            claim_bonus = 1 if a.kind == "claim" else 0
            chg_pen = float(a.target_soc or 0.0) if a.kind == "charge" else 0.0
            key = (float(q), claim_bonus, -chg_pen)
            if best_key is None or key > best_key:
                best_key = key
                best_a = a
        best_q = best_key[0] if best_key is not None else scored[0][1]

        self.total_eval_runtime_s += time.perf_counter() - t0
        self.decision_log.append(
            {
                "time_s": float(sim.now_s),
                "reason": reason,
                "chosen": best_a.label or best_a.kind,
                "q": float(best_q),
                "n_cands": len(cands),
            }
        )
        self._commit(actions, best_a)
        if best_a.kind != "charge":
            self._fill_claims(sim, actions)
        for req in list(self._announced_requests(sim)):
            if req.tw_end_s <= sim.now_s:
                actions.reject_request(req.request_id)


def EODeterministicPolicy(**kwargs: Any) -> RaceEOPolicy:
    cfg = kwargs.pop("config", None) or RaceEOConfig(anticipatory=False)
    cfg = replace(cfg, anticipatory=False)
    for k, v in kwargs.items():
        if hasattr(cfg, k):
            cfg = replace(cfg, **{k: v})
    return RaceEOPolicy(config=cfg)


def EOAnticipatoryPolicy(**kwargs: Any) -> RaceEOPolicy:
    cfg = kwargs.pop("config", None) or RaceEOConfig(anticipatory=True)
    cfg = replace(cfg, anticipatory=True)
    for k, v in kwargs.items():
        if hasattr(cfg, k):
            cfg = replace(cfg, **{k: v})
    return RaceEOPolicy(config=cfg)
