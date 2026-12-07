# Data and split protocol (research_v2, Stage 01)

## Historical data (immutable, development-contaminated)

`casablanca_release_v1`, the earlier `evaluation_v1/{default,locked_final,solomon_style}` banks and
`data/casablanca/online_results/top_tier/*` are **historical development artifacts**. They are preserved
unchanged. They must not be used as confirmatory evidence for new methods. The historical freeze recorded
`git_working_tree_dirty = true`; this is kept as provenance.

## Seed namespaces (enforced in code)

Declared in `configs/research_v2/split_protocol.json` and enforced by `race_casablanca.marl.seed_banks`.

| Namespace | Seed range | Role |
|---|---|---|
| procedural training | 10,000,000 – 19,999,999 | training rollouts |
| Solomon-style training | 20,000,000 – 29,999,999 | training rollouts |
| `research_v2/dev` | 30,000,000 – 30,999,999 | method development, debugging, smoke runs |
| `research_v2/val` | 31,000,000 – 31,999,999 | checkpoint selection and early stopping only |
| `research_v2/confirmatory` | 32,000,000 – 32,999,999 | final untouched evaluation, final-only runner |

Seeds are derived with SHA-256 based `stable_u32` mixing and `numpy.random.Generator(PCG64)` via `SeedSequence`.
Python's randomized `hash()` is never used for seeds.

**Correction (Prompt 01 gap closure).** The `val` and `confirmatory` ranges previously printed in the protocol
JSON were narrower than the ranges enforced in code. The JSON now matches the code. No seed was outside its
namespace: the 80 distinct Stage-03 frozen confirmatory seeds (`stage03_confirmatory_R_v1/rows.json`) lie between
32,004,055 and 32,997,535, inside the enforced range.

## Verification

`scripts/research_v2/verify_c5_assets.py` writes `reports/research_v2/C5_asset_split_verification.json`.
It checks the following. Each check records its observed value.

1. Raw OSM PBF SHA-256 equals `data/casablanca/manifests/network_manifest.json`; MD5 equals the sidecar file.
2. The derived road graph loads, its node and edge counts equal the manifest, and it is strongly connected.
3. The protocol ranges equal the ranges enforced in `seed_banks`; dev, val and confirmatory are pairwise disjoint and
   disjoint from every training and historical bank; no historical bank seed appears in a research_v2 namespace.
4. Confirmatory results exist only under `research_v2` and only after the freeze.
5. Freeze source drift: SHA-256 of the sources pinned in `configs/research_v2/final_freeze_manifest.json` is compared
   with the current files (see the drift section below).

Last run: all 21 checks passed (`all_checks_ok = true`).

## Causal staging

Vehicle staging is causal: `depot_neighbors` or `all_depot` (`marl/staging.py::stage_vehicles_causal`). Staging never reads
unreleased request snap nodes. Legacy request-snap staging (`legacy_request_snaps`) is kept only as a diagnostic.
Its effect is quantified in `FINAL_RESULTS.md` and is invalid for primary claims.

## Confirmatory access

No confirmatory scenario is materialized in Stage 01. Confirmatory outcomes exist only from the Stage 03 freeze
run, which is the subject of Prompt 03. In Stage 01 no new policy was evaluated on confirmatory or locked seeds.

## Freeze source drift (disclosed)

`sim/environment.py` changed after the Stage 03 freeze (accounting, replay export and keyed channel loss were added).
The freeze manifest pins its SHA-256 and is not edited. What is established: all frozen runs use `packet_loss_p = 0.0`,
for which the keyed loss path returns before any random draw, so the loss change cannot alter them; the ledger and
replay additions are covered by unit and live tests. What is **not** established: bit-identical reproduction of the
frozen rows on the current code. Re-executing frozen confirmatory jobs would re-touch the confirmatory bank, which
Prompt 01 does not allow without an explicit decision. This is an open item (see `AUDIT_REGISTER.md`, `FREEZE-DRIFT`).

## Asset licenses

- OpenStreetMap data: ODbL (attribution required).
- Casablanca traffic workbook: Mendeley Data, DOI `10.17632/8hj76bpzpv.1`, CC BY 4.0 as recorded in `NOTICE` and `README.md`.
  Redistribution is not performed by this repository; the raw files are not packaged.
- HCP population statistics: source conditions not independently re-verified in Stage 01; no claim of redistribution.
