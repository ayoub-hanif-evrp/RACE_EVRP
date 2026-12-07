# Data card — RACE-EVRP Casablanca online pickup benchmark (research_v2)

- Nature: synthetic demand on a real road network (OSM) with zonal/hourly congestion indices; hypothetical electric fleet.
- Not measured: courier orders, vehicle energy, charger behavior.
- Regimes: baseline, conflict_dense, peak_stress, tight_windows; 3 vehicles; ~24 requests/episode; SOC 0.35; depot start (`all_depot` or `depot_neighbors`).
- Seed namespaces: dev 30,000,000–30,999,999; val 31,000,000–31,999,999; confirmatory 32,000,000–32,999,999 (requires freeze manifest).
- Sources and licenses: see `NOTICE` (OSM ODbL verified 2026-12-05; Mendeley DOI 10.17632/8hj76bpzpv.1 and HCP terms not re-verified).
- Availability: road graph files are git-ignored; rebuild with `scripts/build_casablanca_release.py` (needs downloads) or restore from user-approved storage checked against `data/casablanca/manifests`. No public archive or DOI exists.
- Known limitations: single city; synthetic demand; no calibration; small fleets; delays 0/30 s only; no packet loss.
- No model card: no learned model supports any claim in this release.
