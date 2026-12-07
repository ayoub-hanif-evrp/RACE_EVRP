# FINAL_DATA_VALIDITY

## Lineage (from repository documents; see `reports/CASABLANCA_DATA_SOURCES.md`, `reports/DATA_LINEAGE_AUDIT.md`, `reports/CASABLANCA_TRAFFIC_AUDIT.md`)

| Layer | Source | Empirical or modeled |
| --- | --- | --- |
| Road graph, admin boundary, pickup candidate POIs | OpenStreetMap via OSMnx/Overpass; Geofabrik `morocco-260101.osm.pbf` for provenance | empirical geometry |
| Congestion by zone x day x hour | Mendeley Data DOI 10.17632/8hj76bpzpv.1 (Waze-derived TTI, 22 communes) | empirical zonal/hourly indices applied as modeled edge multipliers |
| Zone demand weights | HCP RGPH-2024 population (15 zones used, 7 commercial-only) + commercial building share (60/40) | modeled weights |
| Request arrivals, time windows, weights, service times | `ProceduralEpisodeGenerator` regimes | **synthetic** |
| Fleet, energy per km, depot charging curve | `configs/fleet_default.yaml`, `sim/energy.py` | **hypothetical** (not calibrated to a measured vehicle) |

No measured courier orders, no calibrated vehicle energy, no data from other cities. Empirical calibration of demand and energy is absent; this is a **synthetic benchmark on a real road network**.

## Verified this session

- OSM licensing page fetched 2026-12-05: ODbL; credit OpenStreetMap and contributors; derivative databases must be ODbL. Recorded in `NOTICE`.
- Mendeley DOI page: fetch timed out; license (CC BY 4.0) is from the earlier project record and **not** re-verified today.
- HCP redistribution terms: not verified.
- MDPI (AC-DMTA) page: HTTP 403 to automated fetch; metadata unverified.

## Split and contamination checks

- Confirmatory seeds `[32000000, 32999999]`, 80 distinct seeds, minimum 32,004,055; overlap with the 48 dev-pilot seeds = 0; scenario-id overlap = 0. Seed bank refuses generation unless `final_freeze_manifest.json` exists (tested).
- Content-level (request-frame hash) disjointness from historical `locked_final`/`top_tier` was not computed; disjointness is by seed namespace only.
- DEC-rule constants descend from earlier development on historical (legacy-staged) conflict_dense and from the top-tier phases; this prior exposure is disclosed. No tuning on the confirmatory bank.
- Internal freeze: no external custodian, no blind salt.

## Dataset packaging

- Road graphs and candidate geopackages are git-ignored (`*.graphml`, `*.gpkg`); a clean clone therefore cannot run the simulator until the release is rebuilt (`scripts/build_casablanca_release.py`, requires downloads) or the assets are restored from user-approved storage with SHA-256 checks against `data/casablanca/manifests`. Not stored publicly; no DOI/archive created.
- Solomon/Schneider external benchmarks: **not run**. The depot-only online adaptation here differs from Schneider's multi-station EVRPTW and must not be compared with published static optima.
- No local machine paths in the manuscript; some historical JSON artifacts may contain local paths and must be scrubbed before public release (not audited exhaustively).

## Gate

External validity: **LIMITED** (single city, synthetic demand, hypothetical energy, 3 vehicles, ~24 requests per episode).
