# Audit register: research_v2 Stage 01

**Baseline snapshot:** `75d8394d9d71e9799ec4b4e47c9c248383113025` (audit start).
**Branch:** `research_v2/correctness-foundations`.
**Working tree:** dirty. Stage 01 patches are uncommitted. No commit or push has been made (not authorized).
A source patch and file-hash manifest are archived in `reports/research_v2/logs/`.

Status vocabulary: FIXED (fix and regression test in place), VERIFIED (reproduced or re-checked from committed data),
MITIGATED (mechanism guarded, root cause not fully removed), OPEN (known, not closed in Stage 01), NOT_RUN.

## Prompt 01 P0 items

| ID | Severity | Status | Original evidence | Fix | Regression |
|---|---|---|---|---|---|
| P0A-1 | Critical | FIXED | `marl/env.py` step built feasibility and best-opener from all `_pending_obs` | Oracle moved behind `cert_filter_mode=oracle_global` (diagnostic only); primary is `local` | `test_research_v2_information_contract` |
| P0A-2 | High | FIXED | `_fleet_sends_for` used global totals in the F gate | Local observed senders and own counters | `test_research_v2_information_contract` |
| P0A-3 | Critical | FIXED | Comm wave sorted by private travel time | Public `sorted(vehicle_id)` order | `test_research_v2_information_contract` |
| P0A-4 | Critical | FIXED | `_task_needs_energy_cert` used global maps | `_task_needs_energy_cert_local` | `test_research_v2_information_contract` |
| P0A-5 | Critical | FIXED | Staging depended on request snap nodes (leaks future requests) | `staging.stage_vehicles_causal`; legacy kept as diagnostic | `test_research_v2_event_causality` |
| P0B-1 | Critical | FIXED | PPO likelihood used the *executed* comm action | Buffer stores proposed actions and log-probabilities | `test_research_v2_ppo_likelihood` |
| P0B-2 | High | FIXED | BC metrics serialized NaN into JSON | Non-finite values become `None` with a reason; `allow_nan=False` | `test_research_v2_bc_finiteness` |
| P0-LEDGER | Critical | FIXED | Message ledger existed but was not wired into the live simulator | `_deliver_msg`, `_registry_claim`, `_registry_release`, expiry in drain loop; fork isolation | `test_research_v2_ledger_live`, `test_research_v2_accounting`, C3 smoke identities |
| P0-MAPPO | High | FIXED | `MAPPOTrainer.collect` reset at every chunk; GAE did not bootstrap truncations | Persisted rollout across calls; truncation bootstraps from `next_values` (cut-state critic value); GAE cut at boundaries | `test_research_v2_rollout_lifecycle`, `test_research_v2_resume` |
| P0-FREEZE | High | FIXED | Freezing was not verified at trainer level | `freeze_op` / `freeze_comm` freeze the named heads; optimizer covers trainable parameters only | `test_research_v2_freeze` (trainer-level, bit-identical across updates) |
| P0-CI | High | NOT_RUN (remote) | `.github/workflows/tests.yml` used a fallback install | Fallback removed; `pip install -e ".[dev,marl]"` is a hard failure; runs `tests/research_v2` | Remote run not executed (no push authorized). Local equivalents: `reports/research_v2/logs/` |

## Historical items

| ID | Severity | Status | Evidence | Fix or disposition | Regression |
|---|---|---|---|---|---|
| HIST-G6 | Info | VERIFIED | 30 scenarios, 120 rows; F and B identical scenario-level on-time rate in all 30; means A=0.793889, B=F=0.806111, C=0.802778 | Historical only | n/a |
| HIST-CKPT | Info | VERIFIED | `data/casablanca/online_results/top_tier/marl_checkpoints/phase3_F_conflict_g4mask_seed0.json`: 16 logged updates, NaN BC final loss and NaN charge accuracy | Documented; not repaired evidence | n/a |
| HIST-BC-NAN | High (historical) | MITIGATED | Mechanism reproduced: a teacher label on a masked-out action gets a masked logit near `finfo.min/2`; cross-entropy ~1e35 overflows to inf under class weights. The historical batch was not retained, so the exact historical event is not reproduced. | (1) `behavior_clone` refuses label/mask conflicts (`ValueError`); (2) `collect_bc_batch` and `dagger_aggregate` project illegal teacher labels onto the always-legal DEFER / SUPPRESS action and count the projections; (3) `evaluate_bc_accuracy` reports conflicts | `test_research_v2_bc_label_mask`, `test_research_v2_bc_finiteness` |
| LIT-ENERGY | Low | FIXED | Charging text said `T(SOC)` was concave in the taper | Corrected: power declines in CV, so `T(SOC)` is convex over the taper | `PHYSICAL_VALIDATION.md` |

## Issues found and handled during Prompt 01 gap closure

| ID | Severity | Status | Evidence | Fix | Regression |
|---|---|---|---|---|---|
| GAP-BC-PROJ | High | OPEN (scientific) | Full suite: 3 BC tests raised the new guard because the native teacher acts outside the learner's legal mask. Diagnostic `reports/research_v2/logs/bc_projection_audit.json`: 41 of 384 comm labels (10.7%) projected, 0 op labels, on `validation/peak_stress_seed101` (historical release folder, not a research_v2 dev seed) | Projection on the BC dataset only (executed teacher and rollouts unchanged). The projection changes the teacher distribution and must be disclosed in any BC result | `test_research_v2_bc_label_mask` (projection tests) |
| GAP-GAE-API | Medium | FIXED | `compute_gae_time` now requires `next_values` for truncated steps; two legacy tests called the old API | Tests pass `next_values` equal to the expected cut-state values; expected numbers unchanged | `test_marl_stage82_correctness`, `test_marl_time_axis_and_gae`, `test_research_v2_rollout_lifecycle` |
| GAP-LOSS-RNG | Medium | FIXED | Channel loss drew from one sequential `random.Random` stream, so action-dependent order changed unrelated outcomes | Keyed loss: SHA-256 of `(packet_loss_seed, seed, logical attempt key)` | `test_keyed_channel_loss_is_order_independent_and_rate_matches` |
| GAP-FLAKY | Medium | FIXED | `test_rollout_persists_across_collect_calls` failed only when run after other tests in the same process (C2 gate run). Cause: unseeded stochastic policy and an episode that could end within two decisions, so the outcome depended on earlier random draws. It passed 6 of 6 when run alone | Test now seeds (`seed_everything(0)`) and asserts the fixture episode is still running after the first `collect`. Verified in gate order, two runs | `test_research_v2_resume.py` (C2 gate) |
| GAP-RUNNER | High | FIXED | `scripts/research_v2/run.py` was a manifest-only skeleton with no job keys, idempotent records or failure capture (spec section 8) | Keyed, atomic, idempotent job runner with `--resume`, recorded failures with tracebacks, confirmatory refused. First run 12 of 12 ok; resume 12 skipped, 0 executed | `tests/research_v2/test_research_v2_runner.py` |
| GAP-LOSS-EXP | Low | OPEN | No frozen or smoke experiment uses packet loss (`packet_loss_p = 0.0`) | Documented in `COMMUNICATION_ACCOUNTING.md` | n/a |
| GAP-OPENPYXL | Low | FIXED (environment) | Traffic-parsing tests failed: `openpyxl` missing in the local environment. It is a declared base dependency (`pyproject.toml`) | Installed `openpyxl==3.1.5` (pinned in the freeze file) | `test_traffic_parsing` |
| GAP-DOCREF | Low | FIXED | Historical checkpoint path cited without its directory | Path corrected in `HISTORICAL_ARTIFACT_INDEX.md` | `scripts/research_v2/check_doc_refs.py` |
| GAP-README | Medium | FIXED | README "Key reports" listed stage reports removed in `75d8394` | Replaced with research_v2 pointers and the git-history route | `check_doc_refs.py` |
| GAP-FINAL-8/8 | Medium | FIXED | `FINAL_RESULTS.md` said legacy staging gave "≥ 0 in 8/8 episodes" | Recomputed: positive in 7 of 8 episodes, one zero | per-episode values from `stage03_diag_staging_v1/rows.json` |
| GAP-C5-NOTE | High (documentation) | FIXED | The C5 verifier note claimed the drift was "evidenced unchanged by the bit-identical replay". That replay had not been re-run on the current code | Note rewritten to say neutrality is not established | `verify_c5_assets.py` |
| GAP-REPRO-TORCH | Low | FIXED | `REPRODUCTION.md` stated torch 2.15.0+cpu for the local machine; the local install was 2.14.0+cpu | Doc rewritten with the measured values | `REPRODUCTION.md` |
| FREEZE-DRIFT | High | OPEN | `sim/environment.py` changed after the Stage 03 freeze; the freeze manifest pins its hash and is not edited. Bit-identical reproduction of the frozen rows is **not** yet verified | Disclosed in `DATA_AND_SPLIT_PROTOCOL.md`. Verifying it would re-execute confirmatory jobs, which requires an explicit decision | `verify_c5_assets.py` reports the drift |
| ENV-DRIFT | Medium | see `REPRODUCTION.md` | Local package versions differed from `reports/research_v2/environment_freeze.txt` (for example numpy, pandas, networkx, torch, pytest) | Pinned virtual environment built from the freeze file; results recorded in `REPRODUCTION.md` | `reports/research_v2/logs/` |
| CI-SCOPE | Medium | OPEN | CI runs `tests/research_v2` and a lightweight list, not the full suite | Full-suite command recorded in `REPRODUCTION.md`; scope decision pending | n/a |

## Notes

- Historical top_tier F used the **oracle** cert filter and **legacy** request-snap staging.
- Research_v2 primary claims require the **local** filter and **causal** staging.
- New policies are not evaluated on the old `locked_final` bank or on the confirmatory bank in Stage 01.
