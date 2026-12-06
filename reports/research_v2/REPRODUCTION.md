# Reproduction — Stage 01

## Environment (recorded)

- OS: Windows 11 (10.0.26300)
- Python: 3.12.10
- Torch: 2.15.0+cpu (local)
- Audit HEAD: `75d8394d9d71e9799ec4b4e47c9c248383113025`
- Branch: `research_v2/correctness-foundations`

## Commands

```bash
python -m pytest tests/research_v2 -q
python scripts/research_v2/validate_stage01_gates.py
python scripts/research_v2/run.py --split dev --run-id stage01_smoke_init --resume
```

## Observed Stage 01 test result

`python -m pytest tests/research_v2 -q` → exit 0 (24 passed, 1 skipped: optional Casablanca twin-world without osmnx).

## Outputs

- Gate: `reports/research_v2/stage01_gate.json`
- Runner manifest: `data/casablanca/online_results/research_v2/stage01_smoke_init/run_manifest.json`
