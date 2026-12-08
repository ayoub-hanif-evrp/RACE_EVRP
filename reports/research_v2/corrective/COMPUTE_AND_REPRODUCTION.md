# Compute and reproduction (corrective)

## Environment

- Pinned venv: `C:\Users\AYOUB\venvs\race_freeze_v2`
- Stage01 strict validator after hash refresh: **PASS** (exit 0)
- `pytest tests/research_v2`: **PASS** (all green after DC-C01/C02)
- Remote CI: **NOT_RUN** (Prompt 04 forbids push)

## Corrective pilot cost

- 336 jobs, 4 single-thread processes (one per regime), ~30–40 min wall
- Memory: ~4 workers worth of network load avoided by process-per-regime (each holds one graph)

## Source snapshot

`reports/research_v2/corrective/snapshots/corrective_source_hashes.json` — SHA-256 of key edited sources at handoff.

## Reproduce corrective pilot

```text
python scripts/research_v2/eval_dev_pilot.py --split research_v2/corrective_dev --run-id corrective_dev_pilot_v1_<regime> --regimes <regime> --n-per-regime 6 --methods v2_A_no_comm,v2_B_full_comm,v2_D_urgency_gate,v2_E_event,v2_I_legacy_fixed_wait,v2_I_dec_rule_causal,v2_I_dec_value
python scripts/research_v2/merge_corrective_pilot.py
```

No confirmatory bank access. No push.
