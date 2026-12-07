"""C3: independent trace replay rejects corrupted traces and accepts clean ones."""

from __future__ import annotations

from race_casablanca.sim.trace_replay import validate_trace


def _clean():
    requests = [
        {
            "request_id": "r1",
            "released": True,
            "release_s": 0.0,
            "tw_end_s": 100.0,
            "payload_kg": 5.0,
            "service_start_s": 10.0,
            "service_end_s": 20.0,
            "status": "DONE",
        }
    ]
    fleet = [{"vehicle_id": "v0", "battery_kwh": 20.0, "capacity_kg": 50.0, "soc": 0.5}]
    events = [
        {"type": "claim", "vehicle_id": "v0", "request_id": "r1", "t": 5.0},
        {"type": "service", "vehicle_id": "v0", "request_id": "r1", "t": 20.0},
        {"type": "travel", "vehicle_id": "v0", "t": 25.0, "energy_kwh": 18.0},
    ]
    return requests, fleet, events


def test_clean_trace_passes():
    requests, fleet, events = _clean()
    rep = validate_trace(requests=requests, events=events, fleet_init=fleet)
    assert rep.ok
    assert rep.n_served == 1
    assert rep.n_on_time == 1


def test_duplicate_owner_rejected():
    requests, fleet, events = _clean()
    events.insert(1, {"type": "claim", "vehicle_id": "v1", "request_id": "r1", "t": 6.0})
    fleet.append({"vehicle_id": "v1", "battery_kwh": 20.0, "capacity_kg": 50.0})
    rep = validate_trace(requests=requests, events=events, fleet_init=fleet)
    assert not rep.ok
    assert any(v.code == "duplicate_owner" for v in rep.violations)


def test_charge_not_at_depot_rejected():
    requests, fleet, events = _clean()
    events.append({"type": "charge_start", "vehicle_id": "v0", "t": 30.0, "at_depot": False})
    rep = validate_trace(requests=requests, events=events, fleet_init=fleet)
    assert not rep.ok
    assert any(v.code == "charge_not_depot" for v in rep.violations)


def test_premature_service_rejected():
    requests, fleet, events = _clean()
    requests[0]["release_s"] = 50.0
    requests[0]["service_start_s"] = 10.0
    rep = validate_trace(requests=requests, events=events, fleet_init=fleet)
    assert not rep.ok
    assert any(v.code == "premature_service" for v in rep.violations)


def test_reassignment_with_release_is_clean():
    """claim v0 -> release -> claim v1 is a legal ownership history (no false duplicate_owner)."""
    requests, fleet, _ = _clean()
    fleet.append({"vehicle_id": "v1", "battery_kwh": 20.0, "capacity_kg": 50.0, "soc": 0.5})
    events = [
        {"type": "claim", "vehicle_id": "v0", "request_id": "r1", "t": 5.0},
        {"type": "release", "vehicle_id": "v0", "request_id": "r1", "t": 6.0},
        {"type": "claim", "vehicle_id": "v1", "request_id": "r1", "t": 7.0},
        {"type": "service", "vehicle_id": "v1", "request_id": "r1", "t": 20.0},
    ]
    rep = validate_trace(requests=requests, events=events, fleet_init=fleet)
    assert rep.ok, [v.code for v in rep.violations]
    assert rep.n_served == 1


def test_reassignment_without_release_is_rejected():
    requests, fleet, _ = _clean()
    fleet.append({"vehicle_id": "v1", "battery_kwh": 20.0, "capacity_kg": 50.0, "soc": 0.5})
    events = [
        {"type": "claim", "vehicle_id": "v0", "request_id": "r1", "t": 5.0},
        {"type": "claim", "vehicle_id": "v1", "request_id": "r1", "t": 7.0},
        {"type": "service", "vehicle_id": "v1", "request_id": "r1", "t": 20.0},
    ]
    rep = validate_trace(requests=requests, events=events, fleet_init=fleet)
    assert not rep.ok
    assert any(v.code == "duplicate_owner" for v in rep.violations)
