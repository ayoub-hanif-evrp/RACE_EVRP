# Development results (corrective continuation)

## Registered jobs

| Run ID | Status | n |
|---|---|---|
| corrective_dev_pilot_v1 | exploratory preserved | 336/336 |
| corrective_mechanism_v1 | complete | 54 rows |
| corrective_charging_v1 | complete (synthetic; Casablanca optional not required) | enum + 16 synth rows |
| corrective_baselines_v1 | complete | **352/352**, 0 fail, init_mismatch 0 |

## Baselines v1 mean OT (32 cells/method)

A = V0 = V1 = 0.726; V2 = causal = CBBA-insp. = 0.735; matched C = 0.733; central RH = **0.743**.

Clustered: V2−V1 +0.94 pp CI through 0; V1−V0 = 0; central−A +1.72 [0.47, 3.13].

## Decision input

Supports **DEV_NEGATIVE_N** for communication-centered DEC-Value. See CORRECTIVE_HANDOFF.md.
