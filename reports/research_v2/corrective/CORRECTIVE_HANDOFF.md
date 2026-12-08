# CORRECTIVE HANDOFF — Prompt 04 (mandatory continuation)

> **Pivot supersession (2026-12-08):** Independent review of `bf83a5a` identified claim/instrumentation defects (DEC-Value affine VOI, V3 charge untested, non-discriminative charging study, wait viewer, ledger typo, V0≡V1 wait=0, `energy_binding=False`). See `reports/research_v2/pivot/SCIENTIFIC_CLAIM_CORRECTIONS.md` and `PIVOT_READINESS_GATE.json`. Historical rows are **preserved**. Selective peer communication remains suspended; **do not** treat this handoff as authorization for Stage 03 or for EO implementation before pivot review.

## Decision

**Negative result after fair testing** (`DEV_NEGATIVE_N`) for selective peer communication as primary contribution.

Not ready for Stage 03. Learning not pursued.

Prompt 04 supersedes premature Stage-02 `READY_FOR_STAGE03_R`. See `corrective_gate.json`.

## Identity

- Reviewed commit: `bf83a5aa5a735848e80354f74a35f0faed3de561` (now on `main`)
- Start HEAD of corrective work: `2e70334941ad1d7d206e15fb725fcaf0e8e9e991`
- Source aggregate SHA256: `f7ecd2501e89e2359aec709dc21cf49a00fa0578e8620e7c0d922f951639df2a`  
  (`reports/research_v2/corrective/snapshots/corrective_source_hashes_continuation.json`)
- No Stage 03, no confirmatory bank

## Answers to the five scientific questions

1. **Does communication improve beyond registry-assisted local?** **No** on available evidence. Same-core V2−V1 OT CI includes 0 (`corrective_baselines_v1`, 16 clusters: +0.94 pp [−0.60, +2.68]). Placebo/nosend match real-peer OT on `corrective_mechanism_v1`. Clustered pilot: B−A **−1.55** pp (harm). Full/selective/event do not beat A.
2. **Does causal commitment timing independently improve service?** **No** vs immediate local commit: mech_V1−V0 = **0.00** pp exactly (same core, 16 clusters). Causal−legacy remains a correctness fix vs unconditional 60 s wait (pilot +1.02 pp; clustered CI includes 0; not ≥2 pp).
3. **Does energy opportunity-cost estimation help without communication?** **No OT gain.** Mechanism V3−V1 = 0; pilot value−causal +0.05 pp CI through 0. Charging enum shows partial vs full matter on toys; synthetic fixed-target sweep recorded under `corrective_charging_v1` — not a communication win.
4. **Does DEC-Value outperform simpler methods at comparable cost?** **No.** Value ≈ causal with more bytes; V2/causal do not beat central RH; vs A CI includes 0 on the registered baseline extension.
5. **Distinctive contribution vs prior art?** **Not established** for peer DEC. Strongest OT on the bounded fair matrix is **central full-info RH** (+1.72 pp vs A [+0.47, +3.13], 0 peer bytes) — a competence reference, not a selective-communication contribution. CBBA/AC-DMTA-inspired are documented adaptations, not verified reproductions; neither separates from noise vs A under this sample.

## What was completed this continuation

| Task | Result |
|---|---|
| Exact 12-case suite | **12/12 PASS** (`tiny_mechanism_suite.py`; pytest) |
| V0–V4 + placebo/nosend | Ownership changes without OT gain (`corrective_mechanism_v1`) |
| Clustered pilot inference | 48 keys = 24 scenarios × 2 delays; bootstrap on clusters |
| Fair baselines | `corrective_baselines_v1` 352/352 ok; matched C, periodic, native, CBBA/AC-DMTA-inspired, mech V0–V2, central RH |
| Charging study | Enum reference + synthetic fixed/adaptive/V3 (`corrective_charging_v1`) |
| Tests | `pytest tests/research_v2` PASS after fix |
| Common-state audit | Unique init hash across methods/delays (synthetic + baseline cells) |

## Numerical anchors

**Mechanism diagnostic** (tiny + 2×baseline×{0,30}): all variants mean OT 0.944; V2 assign-changes 3.17 vs placebo 0.

**Baselines v1** (4 regimes × 4 eps × 2 delays = 32 cells/method; cluster n=16):

| Method | mean OT | mean bytes |
|---|---:|---:|
| A / mech_V0 / mech_V1 | 0.726 | 0 |
| mech_V2 / causal / CBBA-insp. | 0.735 | ~24k |
| matched C | 0.733 | 26k |
| AC-DMTA-insp. | 0.730 | 35k |
| central RH | **0.743** | 0 |

**Prior pilot clustered** (`corrective_dev_pilot_v1`): causal−A +1.13 [+0.17,+2.17] but cross-core; B−A −1.55.

## Literature limitations

Wang IEEE / Los TRE: still mostly abstract-level → novelty depth **LIMITED**. AC-DMTA article text used for an **inspired** baseline only. Do not claim reproduction.

## Recommended research direction

Treat selective peer communication as a **negative / null operational finding** under this Casablanca online registry setting for the tested regimes. Any further work should be explicitly **optimization / information-architecture** (e.g. stronger local or central references, charging under energy bind) with a fresh registered design — **not** Stage 03 confirmation of DEC-Value communication claims. MARL remains closed unless a new deterministic mechanism shows incremental value first.

## Key paths

- Gate: `reports/research_v2/corrective/corrective_gate.json`
- Mechanism: `data/.../corrective_mechanism_v1/`
- Baselines: `data/.../corrective_baselines_v1/`
- Charging: `data/.../corrective_charging_v1/`
- Clustered pilot: `data/.../corrective_dev_pilot_v1/clustered_analysis.json`
- Protocol: `reports/research_v2/corrective/DEVELOPMENT_PROTOCOL_v2.md`
