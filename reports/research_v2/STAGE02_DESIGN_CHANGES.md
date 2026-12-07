# Stage 02 design-change register

Every change to a Stage 02 comparator, budget, or analysis rule is recorded here
BEFORE the run that depends on it. Failed or superseded runs are kept, never deleted.

## DC-01 — Repair matched-budget control C (registered before the v2 development run)

**Problem found.** `v2_C_random_matched` in `stage02_dev_pilot_v1` sent 0 bytes on all
96 cells. Cause: `scripts/research_v2/eval_dev_pilot.py::_make_policy` constructed
`RaceCooperativePolicy(comm_mode="random_matched")` without a matched budget, so
`self._matched is None` and `send = False` on every opportunity. The v1 result is a
construction bug, not evidence about random communication. It is kept in
`data/casablanca/online_results/research_v2/stage02_dev_pilot_v1/` and excluded from
comparisons.

**Change.**
1. C becomes `comm_mode="random_matched_bytes"` with `matched_byte_budget` equal to the
   mean attempted peer-bid bytes of the candidate `v2_I_dec_rule` on the **validation**
   bank (`research_v2/val`, seeds 31,000,000–31,999,999), per regime and per delay.
2. `matched_n_recipients` = n_vehicles − 1 (= 2 at n=3), matching the simulator's
   fan-out accounting.
3. `_make_policy` raises if no budget is supplied for C, so a zero-budget control can
   no longer be produced silently.
4. `eval_dev_pilot.py` gains `--split {research_v2/dev,research_v2/val}` and
   `--c-budget-registry`. Defaults are unchanged, so v1 reruns reproduce as before.

**Why validation, not dev.** The budget is a calibration input. Calibrating on the dev
episodes that are also used for the comparison would tune the control on its own test
outcomes.

**Why I's bytes.** The question is equal-budget comparison against the rule candidate.
C spends the same attempted bytes as I, randomly. This is one matched level, not a
budget sweep, and it does not yet cover D or E (see open items in STAGE02_HANDOFF).

**Expected causal effect.** C's bytes approximately equal I's bytes. Any difference in
OT between I and C then isolates selectivity, not volume.

**Unchanged.** Dev seeds, the staging rule, delays {0, 30} s, regimes, the simulator, the
metrics, and the A/B/D/E/I code paths. The C budget is a calibration constant, not
tuned on dev outcomes.

**Executed.**
- Calibration: `stage02_val_calibration_v1` (I on `research_v2/val`, 20 episodes × 4 regimes × 2 delays, 160/160, 0 failed). Budget registry `configs/research_v2/matched_budget_registry.json`, source rows SHA-256 `0f5520dc…172c4ab`.
- Dev v2: `stage02_dev_pilot_v2` (576/576, 0 failed), merged from per-regime processes. Rows SHA-256 `e41099de…5867d378`. The 480 non-C rows match v1 exactly.
- C/I byte ratio = 1.02 (ratio of sums).

**Outcome (recorded after the run; only the design was registered in advance).** I beats byte-matched C by +1.09 pp [+0.32, +1.88]. The value of communication over no communication is not established (I−A = +0.60 pp [−0.06, +1.30]).

**Known limitation.** The per-regime budget uses I's mean bytes. This is a single matched level, not a budget sweep. D and E were not budget-matched.

## DC-02 — Train the learned DEC gate J (registered before any J training run)

**Candidate.** J = DEC-learned: a logistic send gate p = sigmoid(w·phi) replacing only the rule's _should_send decision (src/race_casablanca/policies/dec_learned.py). Feasibility, per-task send cap (1), cooldown (30 s), claims, and readiness charging are inherited unchanged. The rule's deterministic 1-in-3 hash fallback is replaced by the learned gate. This is a deliberate difference from I and is disclosed.

**Features (8, local only).** bias; 1{slack < 450 s}; 1{flex < 12 kWh}; peer bids (0..2)/2; slack/3600 s clipped; flex/40 kWh clipped; announced tasks/10 clipped; SOC (battery/40).

**Behaviour cloning init.** Labels are the DEC rule's own decisions on the training pool. Logistic regression, L2 1e-3, 3000 full-batch gradient steps (lr 0.5). Each seed fits on a bootstrap resample of the training items, so the five initialisations are independent.

**REINFORCE with a paired baseline.** Reward R = OT_all − 0.02·bytes/1e5. Baseline = the rule's reward on the same scenario and delay (rule rollouts are deterministic, so they are cached). Advantage A = clip((R − R_rule)/0.01, −3, 3). Gradient per update = mean over K=8 episodes of A × mean over decisions of (a − p)·phi, minus an anchor μ(w − w_bc) with μ=0.01. Step size 0.5. 120 updates, i.e. 960 learned training episodes per seed.

**Data.** Training: procedural train bank, seeds episode_train_seed(0, idx), 96 scenarios (24 per regime) × delays {0, 30} = 192 items. Validation: esearch_v2/val (seeds as in the validation calibration, 20 per regime × 2 delays). Checkpoint selection uses validation only. Development (esearch_v2/dev, 12 per regime × 2 delays) is used once, after selection. The confirmatory bank is not touched.

**Checkpoints and selection.** Validation evaluated at iterations 0 (behaviour clone), 60, 120. Selection is predeclared: maximum validation mean reward; ties to fewer bytes, then earlier iteration.

**Simulator seeds.** Each learned rollout uses the simulator seed of I (seed + stable_u32("v2_I_dec_rule", delay) % 997), so J and I are paired on identical channel and tie seeds. The staging hash label stays the constant string "research_v2/dev" for all splits, as in the calibration. It is a namespace label, not a seed bank.

**Equivalence check.** Before training, label mode must reproduce the DEC rule exactly (OT and bytes) on four validation items. The prepare phase aborts otherwise.

**Compute limit (disclosed).** The Prompt 02 target is at least 2000 complete procedural episodes per primary model. This run uses 960 learned training episodes per seed plus the 192-item rule pass. It is compute-limited, not sufficient by the spec target, and is reported as such.

**Not claimed.** The DEC-learned result is not a claim of learned superiority. The byte penalty is a fixed Lagrangian, not a hard budget. A matched-budget comparison for J is still required (open item).

## DC-02a — Amendment to DC-02 before any training run (compute reduction)

Measured throughput: one rollout takes about 30 s with 8 workers. Memory pressure is the cause: each worker holds about 2.2 GB of committed memory, and the machine has 15.7 GB. Four workers are the realistic maximum.

Changes, all made before the first training update:
1. Updates per seed: 120 → **40** (learned episodes per seed: 960 → **320**, i.e. 8 per update × 40).
2. Validation checkpoints: {0, 60, 120} → **{0, 20, 40}**.
3. Validation set for checkpoint selection: the first **10 episodes per regime** of esearch_v2/val (80 scenario × delay items, half of the validation bank). The other items are not used for selection. Selection still uses only validation.
4. Training runs in lock-step for all five seeds through one shared worker pool (4 workers), not five separate pools.

Everything else in DC-02 is unchanged, including the reward, baseline, advantage scale, anchor, bootstrap initialisation, and selection rule.

Disclosure: 320 learned episodes per seed is well below the 2000-episode target in Prompt 02. This is a compute-limited training run, and the result must be reported as such.
