#!/usr/bin/env python3
"""Build the validation-calibrated byte budget for matched control C (DC-01).

Input: rows.json from a research_v2/val calibration run of v2_I_dec_rule.
Output: configs/research_v2/matched_budget_registry.json, keyed "regime|delay_s",
budget_bytes = mean attempted peer-bid bytes of I on validation episodes.

Refuses to use any rows whose split is not research_v2/val, so the budget cannot
come from dev or confirmatory outcomes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rows", required=True, help="Validation calibration rows.json")
    p.add_argument("--out", default=str(ROOT / "configs/research_v2/matched_budget_registry.json"))
    p.add_argument("--source-method", default="v2_I_dec_rule")
    args = p.parse_args()

    raw = Path(args.rows).read_bytes()
    rows = json.loads(raw.decode("utf-8"))
    bad = [r for r in rows if r.get("split") != "research_v2/val"]
    if bad:
        raise SystemExit(f"refusing: {len(bad)} rows are not research_v2/val")

    cells: dict[str, list[float]] = {}
    failed = 0
    for r in rows:
        if r.get("method_id") != args.source_method:
            continue
        if not r.get("ok"):
            failed += 1
            continue
        key = f"{r['regime']}|{int(float(r['delay_s']))}"
        cells.setdefault(key, []).append(float(r["n_bid_bytes"]))
    if failed:
        raise SystemExit(f"refusing: {failed} failed calibration jobs")

    entries = {}
    for key in sorted(cells):
        vals = cells[key]
        entries[key] = {
            "budget_bytes": sum(vals) / len(vals),
            "n_episodes": len(vals),
            "min_bytes": min(vals),
            "max_bytes": max(vals),
        }
    out = {
        "schema_version": "research_v2.matched_budget_registry.v1",
        "decision": "DC-01",
        "source_method": args.source_method,
        "source_split": "research_v2/val",
        "source_rows": str(Path(args.rows).as_posix()),
        "source_rows_sha256": hashlib.sha256(raw).hexdigest(),
        "estimand": "mean attempted peer-bid bytes of source_method per regime and delay",
        "entries": entries,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, indent=2, allow_nan=False), encoding="utf-8")
    print(f"wrote {args.out} with {len(entries)} cells")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
