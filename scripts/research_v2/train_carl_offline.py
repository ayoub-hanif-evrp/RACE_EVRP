#!/usr/bin/env python3
"""Offline CARL Phase-A train from headroom decision records."""
from __future__ import annotations
import argparse, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--records", type=Path, default=ROOT/"data/casablanca/online_results/research_v2/carl_headroom_v1/decision_records.json")
    ap.add_argument("--out", type=Path, default=ROOT/"data/casablanca/online_results/research_v2/carl_offline_v1")
    args = ap.parse_args()
    from race_casablanca.marl.carl_model import train_offline_from_records
    recs = json.loads(args.records.read_text(encoding="utf-8"))
    model, res = train_offline_from_records(recs, epochs=60, seed=0)
    args.out.mkdir(parents=True, exist_ok=True)
    import torch
    torch.save({"state_dict": model.state_dict(), "result": res.__dict__}, args.out/"advantage_mlp.pt")
    summary = {"phase": "offline_A", **res.__dict__, "n_records": len(recs)}
    (args.out/"summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
