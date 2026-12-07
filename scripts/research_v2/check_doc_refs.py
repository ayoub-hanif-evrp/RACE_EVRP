#!/usr/bin/env python3
"""Check that file paths referenced in backticks in the research_v2 docs exist, and that gate JSON parses."""

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
EXT = r"(?:md|json|csv|py|txt|log|yaml|bib|svg|png|cff|ps1)"
PAT = re.compile(r"`([A-Za-z0-9_./\\-]+\." + EXT + r")`")
SEARCH = [
    "", "paper/research_v2", "paper/research_v2/tables", "paper/research_v2/figures", "reports/research_v2",
    "data/casablanca/online_results/research_v2", "data/casablanca/online_results/research_v2/stage03_confirmatory_R_v1",
    "src/race_casablanca", "src/race_casablanca/marl", "src/race_casablanca/sim", "scripts", "scripts/research_v2",
    "tests/research_v2", "configs/research_v2", "reports", "data/casablanca/online_results/top_tier",
    "data/casablanca/online_results/top_tier/phase3", "data/casablanca/online_results",
]


def main() -> int:
    for p in ["reports/research_v2/stage03_gate.json", "reports/research_v2/stage02_gate.json",
              "reports/research_v2/stage01_gate.json", "configs/research_v2/final_freeze_manifest.json"]:
        json.loads((ROOT / p).read_text(encoding="utf-8"))
        print("json ok", p)
    files = ["README.md", "REPRODUCE_FINAL.md", "NOTICE", "paper/research_v2/manuscript.md",
             "paper/research_v2/supplement.md", "paper/research_v2/DATA_CARD.md"]
    files += [str(p.relative_to(ROOT)) for p in (ROOT / "reports/research_v2").glob("*.md")]
    bad = 0
    for f in files:
        t = (ROOT / f).read_text(encoding="utf-8", errors="ignore")
        for m in sorted(set(PAT.findall(t))):
            if "*" in m or "<" in m or m.startswith("my_"):
                continue
            if not any((ROOT / s / m).exists() for s in SEARCH):
                print("MISSING", f, "->", m)
                bad += 1
    print("missing refs:", bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
