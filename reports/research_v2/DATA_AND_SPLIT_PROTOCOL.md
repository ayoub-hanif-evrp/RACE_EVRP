# Data and split protocol (research_v2)

## Historical

`casablanca_release_v1`, prior `locked_final`, and `top_tier/*` are **historical development** artifacts. Do not tune new methods against them for confirmatory claims. Historical freeze had `git_working_tree_dirty=true` (recorded).

## v2 splits (Stage 01 = seeds only)

See `configs/research_v2/split_protocol.json`.

- Namespaces: staging, demand, channel, policy_init, train_rollout, validation, confirmatory.
- **Do not generate or inspect confirmatory scenarios until Prompt 03.**
- Seeds via SHA-256 / SeedSequence — never Python `hash()`.

## Staging

Causal: `depot_neighbors` or `all_depot`. Legacy request-snap staging = `legacy_request_snaps` (invalid for primary claims).

## Licenses

OSM ODbL; traffic DOI `10.17632/8hj76bpzpv.1` — verify redistribution before packaging.
