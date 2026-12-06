# AUDIT REGISTER — research_v2 Stage 01

**Baseline snapshot:** `75d8394d9d71e9799ec4b4e47c9c248383113025` (matched HEAD at audit start).  
**Branch:** `research_v2/correctness-foundations`

| ID | Severity | Status | Evidence | Fix | Regression |
|---|---|---|---|---|---|
| P0A-1 | Critical | FIXED | `env.py` step built fleet feas/best-opener from all `_pending_obs` | Oracle behind `cert_filter_mode=oracle_global`; primary=`local` | `test_research_v2_information_contract` |
| P0A-2 | High | FIXED | `_fleet_sends_for` global totals in F gate | Local observed senders + own counters | same |
| P0A-3 | Critical | FIXED | Comm wave sorted by private travel | Public `sorted(vehicle_id)` | same |
| P0A-4 | Critical | FIXED | `_task_needs_energy_cert` used global maps | `_task_needs_energy_cert_local` | same |
| P0A-5 | Critical | FIXED | Staging from request snap_nodes | `staging.stage_vehicles_causal`; legacy isolated | `test_research_v2_event_causality` |
| P0B-1 | Critical | FIXED | MAPPO logprob of *executed* comm | Buffer stores proposed actions/logprobs | `test_research_v2_ppo_likelihood` |
| P0B-2 | High | FIXED | BC NaN JSON | `None` + reason; `allow_nan=False` | `test_research_v2_bc_finiteness` |
| HIST-G6 | Info | VERIFIED | 30×4 rows; F==B OT all 30; stated means | Historical only | n/a |
| HIST-CKPT | Info | VERIFIED | g4mask NaN BC meta; dirty freeze tree | Documented; not repaired evidence | n/a |
| LIT-ENERGY | Low | FIXED | energy.py “concave” wording | Clarified CV power decline / convex T | PHYSICAL_VALIDATION |

## Notes

- Historical top_tier F used **oracle** cert filter + **legacy** request-snap staging.
- research_v2 primary claims require **local** filter + **causal** staging.
- Do not evaluate new policies on old `locked_final` in Stage 01.
