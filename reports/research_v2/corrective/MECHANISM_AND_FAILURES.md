# Mechanism and failures (corrective continuation)

> **Claim corrections:** V3 did not test proactive energy opportunity (infeasible skipped; Q_CHARGE negative when feasible). DEC-Value send margin is state-independent (CC-01). V0≡V1 does not refute adaptive timing vs legacy wait. Charging study Casablanca empty / synthetics OT=1. See `reports/research_v2/pivot/SCIENTIFIC_CLAIM_CORRECTIONS.md`.

## Exact suite

12/12 independent tiny cases PASS (`tiny_mechanism_suite.py`). Peer information **can** change ownership (case 01; V2 vs V0 owners differ). Registry alone can suffice (case 02). Fixed wait / delay can harm (cases 03–04, 12). Partial vs full charge distinguished by enum (07–08).

## Same-core V0–V4 (`corrective_mechanism_v1`)

Tiny + Casablanca diagnostic (2 baseline episodes × delays 0/30; n=6 paired cells including tiny):

| Variant | mean OT | mean attempted bytes | mean assignment-changes-from-info |
|---|---:|---:|---:|
| V0 immediate no-comm | 0.944 | 0 | 0 |
| V1 causal no-comm | 0.944 | 0 | 0 |
| V2 causal + peer | 0.944 | 9164 | 3.17 |
| V2 placebo (send, ignore peers) | 0.944 | 10070 | 0 |
| V2 nosend | 0.944 | 0 | 0 |
| V3 value no-comm | 0.944 | 0 | 0 |
| V4 value + peer | 0.944 | 19830 | 8.33 |
| V4 placebo / nosend | 0.944 | ~20k / 0 | 0 |

All contrasts ΔOT = 0 on this diagnostic. Peer messages change claims; **service does not improve** vs no-comm or placebo.

## Clustered reanalysis of `corrective_dev_pilot_v1`

48 keys = 24 base scenarios × 2 delays (not 48 independent scenarios). Cluster bootstrap (pp):

| Contrast | mean ΔOT | 95% CI | practical ≥2pp |
|---|---:|---|---|
| causal − legacy | +1.02 | [−0.17, +2.47] | no |
| value − causal | +0.05 | [−0.85, +1.01] | no |
| value − A | +1.18 | [−0.26, +2.86] | no |
| causal − A | +1.13 | [+0.17, +2.17] | no |
| B − A | **−1.55** | [−3.00, ≈0] | no (harm direction) |
| D − A | −1.37 | [−2.93, +0.26] | no |
| E − A | −1.23 | [−2.78, +0.33] | no |

Causal−A is **cross-core** (DEC vs RaceCooperative), not a same-core communication effect. Same-core V2−V1 = 0 OT.

## Implications

1. Communication does **not** improve OT beyond registry-assisted local coordination on tested evidence; full/selective/event can **hurt**.
2. Causal timing vs legacy wait: positive point estimate; clustered CI includes 0; vs immediate V0: no OT gain on mechanism matrix.
3. Operational value estimator: no OT gain over causal rule (pilot) or V1 (mechanism).
4. DEC-Value: more bytes, no distinctive OT gain vs causal; not superior at comparable cost.
5. Distinctive contribution vs prior art: **not established** for selective peer communication; causal wait is an engineering correctness fix, not a demonstrated practical ≥2 pp service gain under clustered inference.

## Failures / remaining gaps

- Matched D/E byte-cap path implemented; full matched grid on corrective bank: see `corrective_baselines_v1` when complete.
- Wang/Los full-text novelty: still LIMITED.
- Learning route: closed (no incremental value).
