"""RACE-AEOC: Adaptive Energy Opportunity Control (revised).

Greedy insertion backbone. Charging only:
A — context-adaptive charge target (causal features)
B — charge-now vs defer vs incumbent-target comparison on announced demand
C — B + adaptive target priors + identical CRN futures for all actions
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np
from scipy.optimize import linear_sum_assignment

from race_casablanca.policies.charging_controller import ChargingController
from race_casablanca.policies.greedy import GreedyInsertionPolicy
from race_casablanca.sim.policy_api import ActionInterface, FullInfoObservation, RestrictedObservation
from race_casablanca.sim.types import RequestStatus, VehicleMode

Mode = Literal["A", "B", "C"]
TARGETS = (0.30, 0.40, 0.50, 0.60, 0.70)


def _soc(sim, v) -> float:
    bmax = float(sim.energy.battery_kwh_max)
    return float(v.battery_kwh) / bmax if bmax > 0 else 1.0


def _route(sim, a: int, b: int, t: float):
    return sim.router.route(int(a), int(b), float(t))


def _idle_eligible(sim, v) -> bool:
    if v.busy or v.mode == VehicleMode.EMERGENCY_STRANDED:
        return False
    if any(s.kind == "pickup" for s in v.plan):
        return False
    if any(str(s.kind).startswith("depot") for s in v.plan):
        return False
    return True


def _announced(sim):
    return [r for r in sim.requests.values() if r.status == RequestStatus.AVAILABLE]


def _context_features(sim) -> dict[str, float]:
    socs = [_soc(sim, v) for v in sim.vehicles.values()]
    announced = _announced(sim)
    now = float(sim.now_s)
    slacks = [max(0.0, float(r.tw_end_s) - now) for r in announced] or [3600.0]
    urgent = sum(1 for r in announced if r.tw_end_s <= now + 1800.0)
    peak_kw = float(getattr(sim.energy, "peak_charge_power_kw", 22.0) or 22.0)
    cons = float(sim.energy.consumption_kwh_per_km)
    return {
        "mean_soc": float(np.mean(socs)) if socs else 1.0,
        "min_soc": float(np.min(socs)) if socs else 1.0,
        "n_announced": float(len(announced)),
        "n_urgent": float(urgent),
        "mean_slack_s": float(np.mean(slacks)),
        "peak_kw": peak_kw,
        "cons_kwh_km": cons,
        "n_vehicles": float(len(sim.vehicles)),
    }


def adaptive_target_from_context(feat: dict[str, float]) -> float:
    stress = 0.0
    stress += max(0.0, 0.55 - feat["min_soc"]) * 2.0
    stress += max(0.0, feat["cons_kwh_km"] - 0.18) * 5.0
    stress += max(0.0, 15.0 - feat["peak_kw"]) / 15.0
    demand = feat["n_urgent"] / max(1.0, feat["n_vehicles"])
    slow = feat["peak_kw"] <= 11.0
    if demand >= 1.0 and feat["mean_slack_s"] < 1200.0:
        return 0.30
    if slow and demand >= 0.5:
        return 0.30
    if stress >= 1.2 and demand < 0.5:
        return 0.70
    if stress >= 0.7 or feat["min_soc"] < 0.45:
        return 0.50
    if feat["mean_soc"] > 0.75 and demand < 0.25:
        return 0.30
    return 0.50


def _one_req_ok(sim, bat: float, ready_s: float, node: int, req) -> float:
    if float(req.tw_end_s) <= float(sim.now_s):
        return 0.0
    release = float(getattr(req, "release_s", 0.0) or 0.0)
    try:
        rt = _route(sim, node, req.snap_node, max(ready_s, release))
    except Exception:  # noqa: BLE001
        return 0.0
    start_t = max(ready_s, release)
    arrive = start_t + float(rt.duration_s)
    arrive = max(arrive, float(getattr(req, "tw_start_s", 0.0)))
    done = arrive + float(getattr(req, "service_s", 60.0) or 60.0)
    if done > float(req.tw_end_s) + 1e-9 or done > float(sim.shift_end_s) + 1e-9:
        return 0.0
    e = float(sim.energy.conservative_kwh(rt.length_m))
    bat2 = bat - e
    if bat2 < float(sim.energy.reserve_kwh) - 1e-9:
        return 0.0
    try:
        back = _route(sim, req.snap_node, sim.depot_node, done)
        if bat2 - float(sim.energy.conservative_kwh(back.length_m)) < float(sim.energy.reserve_kwh) - 1e-9:
            return 0.0
    except Exception:  # noqa: BLE001
        return 0.0
    w = 1.0 if getattr(req, "status", None) == RequestStatus.AVAILABLE else 0.35
    return w + 0.02 * min(1.0, max(0.0, float(req.tw_end_s) - done) / 1800.0)


def _fleet_serviceability(sim, overrides: dict[str, dict[str, float]], reqs: list) -> float:
    # Cap request set for online speed.
    reqs = sorted(reqs, key=lambda r: float(r.tw_end_s))[:12]
    edges: list[tuple[float, str, str]] = []
    for vid, v in sim.vehicles.items():
        o = overrides.get(vid, {})
        bat = float(o.get("battery_kwh", v.battery_kwh))
        ready = float(o.get("ready_s", max(float(v.ready_s), float(sim.now_s))))
        node = int(o.get("node", v.node))
        for req in reqs:
            s = _one_req_ok(sim, bat, ready, node, req)
            if s > 0:
                edges.append((s, vid, req.request_id))
    if not edges:
        return 0.0
    vehicles = sorted({e[1] for e in edges})
    requests = sorted({e[2] for e in edges})
    if len(vehicles) * len(requests) > 80:
        # Fast greedy MW approximation for large sets
        edges.sort(key=lambda x: -x[0])
        used_v, used_r, total = set(), set(), 0.0
        for score, vid, rid in edges:
            if vid in used_v or rid in used_r:
                continue
            used_v.add(vid); used_r.add(rid); total += score
        return float(total)
    w = np.zeros((len(vehicles), len(requests)), dtype=float)
    vi = {v: i for i, v in enumerate(vehicles)}
    ri = {r: i for i, r in enumerate(requests)}
    for score, vid, rid in edges:
        i, j = vi[vid], ri[rid]
        if score > w[i, j]:
            w[i, j] = score
    row, col = linear_sum_assignment(-w)
    return float(sum(w[i, j] for i, j in zip(row, col) if w[i, j] > 0))


def _charge_projection(sim, vid: str, target_soc: float) -> dict[str, float] | None:
    v = sim.vehicles[vid]
    bmax = float(sim.energy.battery_kwh_max)
    node = int(v.node)
    t = float(max(v.ready_s, sim.now_s))
    bat = float(v.battery_kwh)
    if node != int(sim.depot_node):
        try:
            rt = _route(sim, node, sim.depot_node, t)
        except Exception:  # noqa: BLE001
            return None
        bat -= float(sim.energy.conservative_kwh(rt.length_m))
        t += float(rt.duration_s)
        node = int(sim.depot_node)
        if bat < float(sim.energy.reserve_kwh) - 1e-9:
            return None
    soc0 = bat / bmax if bmax > 0 else 0.0
    tgt = float(target_soc)
    if tgt <= soc0 + 1e-6:
        return None
    dur = float(sim.energy.charge_duration_s(soc_from=soc0, soc_to=tgt))
    if dur <= 1.0:
        return None
    return {"battery_kwh": tgt * bmax, "ready_s": t + dur, "node": float(node), "duration_s": dur}


@dataclass
class RaceAEOCConfig:
    mode: Mode = "C"
    incumbent_target_soc: float = 0.30
    improvement_margin: float = 0.05
    n_scenarios: int = 1
    n_synthetic: int = 2
    seed: int = 0
    max_charge_alts: int = 5


@dataclass
class RaceAEOCPolicy:
    config: RaceAEOCConfig = field(default_factory=RaceAEOCConfig)
    name: str = "race_aeoc"
    decision_log: list[dict[str, Any]] = field(default_factory=list)
    n_override_charges: int = 0
    _future_model: Any = None

    def __post_init__(self) -> None:
        self.name = f"race_aeoc_{self.config.mode}"

    def _futures(self, sim) -> list[list]:
        if self.config.mode != "C":
            return [[]]
        if self._future_model is None:
            from race_casablanca.demand.synthetic_futures import SyntheticFutureModel

            self._future_model = SyntheticFutureModel.from_training()
        rng = np.random.default_rng(self.config.seed + int(sim.now_s) // 60)
        return [
            self._future_model.sample_continuation(
                rng,
                now_s=float(sim.now_s),
                shift_end_s=float(sim.shift_end_s),
                n_requests=self.config.n_synthetic,
                prefix=f"aeoc{k}",
            )
            for k in range(self.config.n_scenarios)
        ]

    def _score(self, sim, overrides: dict[str, dict[str, float]], futures: list[list]) -> float:
        announced = _announced(sim)
        vals = []
        for fut in futures:
            vals.append(_fleet_serviceability(sim, overrides, list(announced) + list(fut)))
        return float(np.mean(vals) if vals else 0.0)

    def _urgent_claimable(self, sim, vid: str) -> bool:
        for req in _announced(sim):
            if req.tw_end_s > sim.now_s + 1800.0:
                continue
            try:
                if sim.check_insertion(vid, req.request_id).feasible:
                    return True
            except Exception:  # noqa: BLE001
                continue
        return False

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
        GreedyInsertionPolicy(charging=ChargingController(mode="none")).on_decision(obs, actions, "aeoc_fill")

        feat = _context_features(sim)
        adaptive = adaptive_target_from_context(feat)
        mode = self.config.mode

        # --- Variant A: direct context-adaptive target on greedy backbone ---
        if mode == "A":
            ChargingController(mode="charge_to_target", target_soc=float(adaptive)).apply(sim, actions)
            self.decision_log.append({"t": float(sim.now_s), "mode": "A", "target": float(adaptive)})
            return

        # --- Variants B/C: incumbent-preserving comparison ---
        eligible = [vid for vid, v in sim.vehicles.items() if _idle_eligible(sim, v) and _soc(sim, v) < 0.99]
        if not eligible:
            return
        futures = self._futures(sim)  # identical across alternatives
        incumbent_tgt = float(self.config.incumbent_target_soc)
        if mode == "C":
            # Prefer adaptive as incumbent prior when it differs
            prior = float(adaptive)
        else:
            prior = incumbent_tgt

        # Score policies: defer (no new charges), incumbent/prior target, and small alt menu
        # Represent fleet-wide charge policy as applying same target to all eligible vehicles
        def overrides_for_target(tgt: float | None) -> dict[str, dict[str, float]]:
            if tgt is None:
                return {}
            out = {}
            for vid, v in sim.vehicles.items():
                if not _idle_eligible(sim, v):
                    continue
                if self._urgent_claimable(sim, vid) and _soc(sim, v) >= 0.25:
                    continue
                if _soc(sim, v) >= tgt - 1e-6:
                    continue
                proj = _charge_projection(sim, vid, tgt)
                if proj is not None:
                    out[vid] = proj
            return out

        candidates: list[tuple[str, float | None]] = [("defer", None), ("incumbent", prior)]
        if mode in ("B", "C"):
            for tgt in TARGETS:
                if abs(tgt - prior) < 1e-9:
                    continue
                candidates.append((f"tgt_{tgt:.2f}", float(tgt)))
        # unique
        seen = set()
        uniq = []
        for lab, tgt in candidates:
            key = None if tgt is None else round(tgt, 2)
            if key in seen:
                continue
            seen.add(key)
            uniq.append((lab, tgt))
        uniq = uniq[: 2 + self.config.max_charge_alts]

        best_lab, best_tgt = "incumbent", prior
        best_q = self._score(sim, overrides_for_target(prior), futures)
        defer_q = self._score(sim, {}, futures)
        # Allow defer if clearly better than charging
        if defer_q > best_q + float(self.config.improvement_margin):
            best_lab, best_tgt, best_q = "defer", None, defer_q

        for lab, tgt in uniq:
            if lab in ("defer", "incumbent"):
                continue
            q = self._score(sim, overrides_for_target(float(tgt)), futures)
            if q > best_q + float(self.config.improvement_margin):
                best_lab, best_tgt, best_q = lab, tgt, q

        self.decision_log.append(
            {
                "t": float(sim.now_s),
                "mode": mode,
                "chosen": best_lab,
                "target": best_tgt,
                "q": float(best_q),
                "adaptive": float(adaptive),
            }
        )
        if best_tgt is None:
            return  # defer charging
        ChargingController(mode="charge_to_target", target_soc=float(best_tgt)).apply(sim, actions)
        if best_lab != "incumbent" or abs(float(best_tgt) - incumbent_tgt) > 1e-9:
            self.n_override_charges += 1


def AEOC_A(incumbent_target_soc: float = 0.30, **kw: Any) -> RaceAEOCPolicy:
    cfg = {k: v for k, v in kw.items() if k in RaceAEOCConfig.__dataclass_fields__}
    return RaceAEOCPolicy(config=RaceAEOCConfig(mode="A", incumbent_target_soc=incumbent_target_soc, **cfg))


def AEOC_B(incumbent_target_soc: float = 0.30, **kw: Any) -> RaceAEOCPolicy:
    cfg = {k: v for k, v in kw.items() if k in RaceAEOCConfig.__dataclass_fields__}
    return RaceAEOCPolicy(config=RaceAEOCConfig(mode="B", incumbent_target_soc=incumbent_target_soc, **cfg))


def AEOC_C(incumbent_target_soc: float = 0.30, **kw: Any) -> RaceAEOCPolicy:
    cfg = {k: v for k, v in kw.items() if k in RaceAEOCConfig.__dataclass_fields__}
    return RaceAEOCPolicy(config=RaceAEOCConfig(mode="C", incumbent_target_soc=incumbent_target_soc, **cfg))
