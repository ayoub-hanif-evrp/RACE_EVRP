"""Independent trace replay validator (research_v2).

Consumes a serialized event/path trace and checks ownership uniqueness,
capacity, energy/reserve bounds, depot charge legality, and metric identity
without calling the policy's feasibility code path.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ReplayViolation:
    code: str
    detail: str


@dataclass
class ReplayReport:
    ok: bool
    violations: list[ReplayViolation] = field(default_factory=list)
    n_served: int = 0
    n_on_time: int = 0
    n_released: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "violations": [{"code": v.code, "detail": v.detail} for v in self.violations],
            "n_served": self.n_served,
            "n_on_time": self.n_on_time,
            "n_released": self.n_released,
        }


def validate_trace(
    *,
    requests: list[dict[str, Any]],
    events: list[dict[str, Any]],
    fleet_init: list[dict[str, Any]],
    usable_battery_kwh: float = 40.0,
    min_reserve_soc: float = 0.15,
    shift_end_s: float | None = None,
    ot_by_service_completion: bool = True,
) -> ReplayReport:
    """Validate a compact JSON-serializable trace.

    Expected request fields: request_id, released, tw_end_s, payload_kg, status,
    owner, service_start_s, service_end_s.
    Expected events: type in {claim, service, charge_start, charge_end, travel},
    vehicle_id, t, request_id?, energy_kwh?, load_kg?, at_depot?, soc?.
    """
    rep = ReplayReport(ok=True)
    owners: dict[str, str] = {}
    served: set[str] = set()
    load: dict[str, float] = {str(v["vehicle_id"]): 0.0 for v in fleet_init}
    energy: dict[str, float] = {
        str(v["vehicle_id"]): float(v.get("battery_kwh", usable_battery_kwh * float(v.get("soc", 1.0))))
        for v in fleet_init
    }
    reserve = float(min_reserve_soc) * float(usable_battery_kwh)
    capacity = {str(v["vehicle_id"]): float(v.get("capacity_kg", 1e9)) for v in fleet_init}

    released = [r for r in requests if r.get("released", True)]
    rep.n_released = len(released)

    for ev in sorted(events, key=lambda e: float(e.get("t", 0.0))):
        et = str(ev.get("type", ""))
        vid = str(ev.get("vehicle_id", ""))
        rid = ev.get("request_id")
        if et == "claim" and rid is not None:
            rid = str(rid)
            if rid in owners and owners[rid] != vid:
                rep.violations.append(
                    ReplayViolation("duplicate_owner", f"{rid} claimed by {owners[rid]} and {vid}")
                )
            owners[rid] = vid
        elif et == "release" and rid is not None:
            # Ownership ends (completion, miss, expiry, reassignment): next claim is legal.
            owners.pop(str(rid), None)
        elif et == "service" and rid is not None:
            rid = str(rid)
            if rid in served:
                rep.violations.append(ReplayViolation("duplicate_service", rid))
            if rid in owners and owners[rid] != vid:
                rep.violations.append(
                    ReplayViolation("service_wrong_owner", f"{rid} owned by {owners[rid]} served by {vid}")
                )
            req = next((r for r in requests if str(r["request_id"]) == rid), None)
            if req is not None:
                payload = float(req.get("payload_kg", 0.0))
                if load.get(vid, 0.0) + payload > capacity.get(vid, 1e9) + 1e-6:
                    rep.violations.append(ReplayViolation("capacity", f"{vid} overload on {rid}"))
                load[vid] = load.get(vid, 0.0) + payload
                end_s = float(req.get("service_end_s", ev.get("t", 0.0)))
                tw = float(req.get("tw_end_s", end_s))
                if ot_by_service_completion and end_s <= tw + 1e-6:
                    rep.n_on_time += 1
            served.add(rid)
        elif et == "charge_start":
            if not bool(ev.get("at_depot", False)):
                rep.violations.append(ReplayViolation("charge_not_depot", vid))
        elif et in ("travel", "charge_end"):
            if "energy_kwh" in ev:
                energy[vid] = float(ev["energy_kwh"])
            if energy.get(vid, 0.0) < -1e-6:
                rep.violations.append(ReplayViolation("negative_energy", vid))
            if energy.get(vid, 0.0) + 1e-6 < reserve and et == "travel":
                rep.violations.append(ReplayViolation("reserve", f"{vid} below reserve"))

    rep.n_served = len(served)
    # Premature service: service before release
    for r in requests:
        rid = str(r["request_id"])
        if rid not in served:
            continue
        rel = float(r.get("release_s", 0.0))
        ss = float(r.get("service_start_s", rel))
        if ss + 1e-9 < rel:
            rep.violations.append(ReplayViolation("premature_service", rid))

    if shift_end_s is not None:
        for r in requests:
            if str(r.get("status", "")) == "IN_SERVICE":
                rep.violations.append(ReplayViolation("open_commitment", str(r["request_id"])))

    rep.ok = len(rep.violations) == 0
    return rep
