# Energy opportunity failure / success cases (diagnostic)

## A. Tiny independent references (all PASS)

| Case | Finding |
|---|---|
| eo01 | Analytic: nearest vehicle can serve once but blocks a second request; far vehicle preserves opportunity |
| eo02 | Enum A: early charge needed |
| eo03 | Enum B: immediate service beats always-full |
| eo04 | Enum C: partial beats full |
| eo05 | Enum A: full/early in optimal set |
| eo06 | Loose full-SOC: no anticipation gain vs greedy |

Clairvoyant enum ≠ deployable baseline; online heuristics compared only where `_simple_online` applies.

## B. Casablanca diagnostic failure modes observed

1. **Overcharging failure:** `imm_fixed_1.0` and `adaptive_headroom` (target 1.0) lose large OT vs `imm_fixed_0.5`/`0.7`, worse under stress (−31 pp adaptive vs 0.7). Mechanism: nonlinear charge duration burns TW slack.  
2. **RH non-dominance:** `sf_rh_charge_0.7` ≈ `imm_fixed_0.7` (CI through 0); does not beat `imm_fixed_0.5`.  
3. **Postdecision weakness (n=2 hist):** OT 0.65 vs race_rh 0.91 — consistent with Stage 4A historical FAIL, not a new confirmation.  
4. **Absent hard rejects:** `planned_energy_rejections` near zero — “cannot insert due to energy” is not the primary observed loss channel.  
5. **No incremental anticipation needed (tiny eo06):** when energy is non-binding, myopic equals best.

## C. Implications for any future EO design (not an implementation order)

Focus on **charge timing / target selection under TW slack**, not only SOC-feasibility. Must beat **fixed 0.5 / 0.7 insertion** on binding strata; matching or losing to them is a negative for complex EO.
