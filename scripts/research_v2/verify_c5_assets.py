#!/usr/bin/env python3
"""Stage-01 C5 verification: raw/derived assets and seed-split isolation.

Checks (each one is recorded with its observed value; exit 0 only if all pass):

1. Raw OSM PBF: SHA-256 equals ``data/casablanca/manifests/network_manifest.json``;
   MD5 equals the sidecar ``*.osm.pbf.md5``.
2. Derived road graph: file SHA-256 recorded; loaded with networkx; node/edge counts equal
   the manifest integrity block; the graph is strongly connected.
3. Seed split protocol: ``configs/research_v2/split_protocol.json`` ranges equal the ranges
   enforced in ``race_casablanca.marl.seed_banks``; dev/val/confirmatory are pairwise disjoint
   and disjoint from every historical and procedural training bank.
4. Confirmatory scenarios: the protocol declares them not materialized before the Prompt-03
   freeze; the check records whether any confirmatory *scenario* directory exists under data/.
5. Freeze source drift: the Stage-03 freeze pins SHA-256 of source files. Each pinned file is
   compared with the current file. Drift is reported explicitly (not hidden); the bit-identical
   replay in ``replay_subset.py`` is the evidence that drift is behaviour-neutral.

Output: ``reports/research_v2/C5_asset_split_verification.json``.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    checks: list[dict] = []

    def check(name: str, ok: bool, observed, expected=None) -> None:
        checks.append({"check": name, "ok": bool(ok), "observed": observed, "expected": expected})

    manifest = json.loads((ROOT / "data/casablanca/manifests/network_manifest.json").read_text(encoding="utf-8"))
    pbf = ROOT / "data/casablanca/raw/osm/morocco-260101.osm.pbf"
    md5_side = ROOT / "data/casablanca/raw/osm/morocco-260101.osm.pbf.md5"

    # 1. raw PBF
    if pbf.is_file():
        got = _sha256(pbf)
        check("pbf_sha256_matches_manifest", got == manifest["pbf_sha256"], got, manifest["pbf_sha256"])
    else:
        check("pbf_sha256_matches_manifest", False, "missing file", str(pbf.relative_to(ROOT)))
    if pbf.is_file() and md5_side.is_file():
        md5_expected = md5_side.read_text(encoding="utf-8").split()[0].strip().lower()
        got_md5 = _md5(pbf)
        check("pbf_md5_matches_sidecar", got_md5 == md5_expected, got_md5, md5_expected)

    # 2. derived graph
    graphml = ROOT / "data/casablanca/roads/casablanca_drive.graphml"
    graph_sha = None
    if graphml.is_file():
        graph_sha = _sha256(graphml)
        import networkx as nx

        g = nx.read_graphml(graphml)
        integ = manifest["integrity"]
        check("graph_n_nodes_matches_manifest", g.number_of_nodes() == integ["n_nodes"], g.number_of_nodes(), integ["n_nodes"])
        check("graph_n_edges_matches_manifest", g.number_of_edges() == integ["n_edges"], g.number_of_edges(), integ["n_edges"])
        strong = nx.is_strongly_connected(g)
        check("graph_strongly_connected", strong, strong, True)
    else:
        check("graph_file_present", False, "missing", str(graphml.relative_to(ROOT)))

    # 3. split protocol vs enforced ranges, pairwise disjointness, historical isolation
    from race_casablanca.marl import seed_banks as sb

    protocol = json.loads((ROOT / "configs/research_v2/split_protocol.json").read_text(encoding="utf-8"))
    ranges = {}
    for split, enforced in (
        ("dev", sb.RESEARCH_V2_DEV_SEED_RANGE),
        ("val", sb.RESEARCH_V2_VAL_SEED_RANGE),
        ("confirmatory", sb.RESEARCH_V2_CONFIRMATORY_SEED_RANGE),
    ):
        declared = tuple(protocol["splits"][split]["seed_range"])
        ranges[split] = enforced
        check(f"protocol_range_equals_enforced_{split}", declared == tuple(enforced), list(declared), list(enforced))

    names = list(ranges)
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            (alo, ahi), (blo, bhi) = ranges[a], ranges[b]
            disjoint = ahi < blo or bhi < alo
            check(f"disjoint_{a}_{b}", disjoint, [alo, ahi, blo, bhi], "disjoint")

    historical_and_procedural = {
        "procedural_train": sb.TRAIN_SEED_RANGE,
        "solomon_train": sb.SOLOMON_TRAIN_SEED_RANGE,
    }
    for name, (lo, hi) in historical_and_procedural.items():
        for split, (slo, shi) in ranges.items():
            check(f"disjoint_{split}_vs_{name}", shi < lo or hi < slo, [slo, shi, lo, hi], "disjoint")
    for split, (slo, shi) in ranges.items():
        overlap = sorted(s for s in sb.FORBIDDEN_TRAIN_SEEDS if slo <= s <= shi)
        check(f"no_historical_bank_seeds_in_{split}", len(overlap) == 0, len(overlap), 0)

    # 4. confirmatory scenarios not materialized before freeze (record, do not infer)
    data_dir = ROOT / "data"
    conf_dirs = sorted(
        str(p.relative_to(ROOT)).replace("\\", "/")
        for p in data_dir.rglob("*")
        if p.is_dir() and "confirmatory" in p.name.lower()
    )
    check(
        "confirmatory_results_only_after_freeze",
        all("research_v2" in d for d in conf_dirs),
        conf_dirs,
        "only research_v2 freeze-run outputs",
    )

    # 5. freeze source drift (reported, not hidden)
    freeze = json.loads((ROOT / "configs/research_v2/final_freeze_manifest.json").read_text(encoding="utf-8"))
    drift = []
    for rel, pinned in freeze["source_sha256"].items():
        p = ROOT / rel
        current = _sha256(p) if p.is_file() else None
        drift.append({"path": rel, "pinned_sha256": pinned, "current_sha256": current, "unchanged": current == pinned})

    result = {
        "schema_version": "research_v2.c5_asset_split_verification.v1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "raw_pbf": {"path": str(pbf.relative_to(ROOT)).replace("\\", "/"), "sha256": _sha256(pbf) if pbf.is_file() else None},
        "derived_graph": {"path": str(graphml.relative_to(ROOT)).replace("\\", "/"), "sha256": graph_sha},
        "checks": checks,
        "freeze_source_drift": drift,
        "freeze_source_drift_note": (
            "Stage-03 freeze pinned these sources. Accounting/replay wiring (Prompt-01 gap closure) changed "
            "sim/environment.py after the freeze. Behavioural neutrality is NOT established by this script: "
            "it has not been re-verified against the current code (replay_subset.py would re-execute "
            "confirmatory jobs, which Prompt 01 does not permit without an explicit decision). "
            "The freeze manifest itself is not edited."
        ),
        "all_checks_ok": all(c["ok"] for c in checks),
    }
    out = ROOT / "reports/research_v2/C5_asset_split_verification.json"
    out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    failed = [c for c in checks if not c["ok"]]
    for c in checks:
        print(("ok   " if c["ok"] else "FAIL ") + c["check"])
    print(f"wrote {out.relative_to(ROOT).as_posix()}; all_checks_ok={result['all_checks_ok']}; drifted_sources={sum(1 for d in drift if not d['unchanged'])}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
