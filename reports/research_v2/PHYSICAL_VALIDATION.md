# Physical validation (research_v2 Stage 01)

## Units

time s · distance m · energy kWh · mass kg · SOC fraction.

## Charging

`charge_duration_s = 3600 * (T(soc_to) - T(soc_from))` with piecewise-linear cumulative hours `T`.
CC–CV: power declines in CV → **T(SOC) convex in the taper**. Legacy “concave” wording corrected in `energy.py`.

Depot-only. No unsupported charger-queue model claimed.

## Independent replay

`race_casablanca.sim.trace_replay.validate_trace` checks duplicate owners, premature service, capacity, reserve, charge-not-at-depot — without policy feasibility code.

Tests: `tests/research_v2/test_research_v2_trace_replay.py`.

## Caps

`max_decisions` truncation must be labeled; same rule for all methods.
