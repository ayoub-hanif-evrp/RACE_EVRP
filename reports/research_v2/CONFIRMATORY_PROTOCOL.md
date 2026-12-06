# Confirmatory protocol (Prompt 03) — route R

**Freeze type:** internal prospective freeze (no external custodian).  
**Route:** `READY_FOR_STAGE03_R`  
**Candidate:** `v2_I_dec_rule`  
**Comparators:** `v2_A_no_comm`, `v2_B_full_comm`, `v2_D_urgency_gate`, `v2_E_event`

## Estimands

- Population: equal weight over regimes `{baseline, peak_stress, tight_windows, conflict_dense}` × delays `{0,30}` s, SOC=0.35, nv=3, causal staging.
- Primary metric: `OT_all` (service completion ≤ TW).
- Communication: attempted peer bid bytes (`n_bid_bytes`).
- Unit: scenario episode (paired across methods).

## Hypotheses (gatekeeping H1→H2→H3)

- **H1** noninferiority vs B: lower 95% CI of mean(I−B) > −0.02 OT.
- **H2** byte savings vs B: upper 95% CI of mean(I_bytes/B_bytes) < 0.75 (i.e. ≥25% reduction), conditional on H1.
- **H3** superiority vs D and vs E: lower 95% CI of mean(I−D) > 0 and mean(I−E) > 0 (Holm within H3).

Exploratory: conflict strata; I−A; adverse conflict@0.

## Sample size (compute-limited disclosure)

Stage-02 pilot variance and ~6 s/job wall imply full 50/regime × 4 × 2 × 5 ≈ 2000 jobs (~3.3 h+).  
**Frozen confirmatory n = 20 episodes/regime** (160 scenario×delay cells × 5 methods = **800 jobs**). Precision limits disclosed; not a post-hoc shrink after outcomes.

## Seed bank

`research_v2/confirmatory` range `[32000000, 32999999]`.  
Derivation: `episode_research_v2_confirmatory_seed(master=1, regime, ep)` after freeze commit.  
No overlap with train/dev/val/locked_final by construction.  
No independent blind salt available — disclosed.

## Forbidden

Retuning, checkpoint shopping, dropping hard scenarios, training on confirmatory, using locked_final as confirmatory.
