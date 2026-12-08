# Exact cases (Prompt 04 §4) — continuation update

## Analytic / unit (prior)

| # | Case | Status | Evidence |
|---|---|---|---|
| VOI+ | Observation changes best action | PASS | `test_analytic_positive_voi_send_beats_commit` |
| VOI− | Priced latency/bytes dominate | PASS | `test_analytic_negative_voi_when_bytes_dominate` |
| Wait lemma | Slack < margin ⇒ no wait | PASS | `test_lemma_wait_preserves_witness_only_under_assumptions` |
| Charge menu | Full vs partial targets distinct | PASS | `test_always_full_vs_partial_charge_targets_differ` |

## Independently enumerated toy-graph suite (12/12)

Implementation: `src/race_casablanca/exact/tiny_mechanism_suite.py`  
Tests: `tests/research_v2/test_corrective_tiny_mechanism_suite.py`

| # | Case | Status | Independent reference |
|---|---|---|---|
| 01 | Peer info changes owner | PASS | Travel rank V2≺V1; no-comm owner V1, full owner V2, placebo-ignore V1 |
| 02 | Registry makes messages redundant | PASS | Unique owner + serve under no-comm and full |
| 03 | Delay / fixed wait harms service | PASS | Travel+service bound; legacy wait misses, causal serves |
| 04 | Stale/delayed deferral harms | PASS | Immediate no-comm serves; legacy misses |
| 05 | Tight deadline / short latency | PASS | Causal wait 0 when reply cannot fit; serves |
| 06 | Energy reverses nearest | PASS | Near infeasible under reserve; far owns |
| 07 | Partial charge optimal | PASS | `charge_commit_enum` instance_c |
| 08 | Full/early charge needed | PASS | `charge_commit_enum` instance_a |
| 09 | Two agents / loss=1 | PASS | Unique owners; loss=1 still local claims |
| 10 | No feasible action | PASS | Travel bound > window → 0 served |
| 11 | Same info, different hidden future | PASS | R1 owner identical under restricted info |
| 12 | Method loses to simpler | PASS | Immediate no-comm beats legacy fixed-wait |

Command: `python -m pytest tests/research_v2/test_corrective_tiny_mechanism_suite.py -q`
