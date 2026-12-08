# Literature and adaptation (Prompt 04 corrective)

Access date: 2026-12-07. Full-text status is recorded honestly. No novelty PASS on abstract-only comparison.

## Wang group (Anhui / collaborators)

| Source | DOI / URL | Access | Borrowed principle | Implementation / rejection |
|---|---|---|---|---|
| Wang, Zhang, Wang, *Heuristic-Augmented Attentions for EVRPTW*, IEEE TVT 75(7):12707–12719, 2026 | 10.1109/TVT.2026.3665950 | **Abstract + metadata only** (IEEE paywall; UK scholars abstract). Authors: Chao Wang, Renyuan Zhang, Haibo Wang. | Adaptive compatibility from time-window / node-type features; dynamic heuristic attention over typed nodes. | **Adapt (partial):** typed local features (slack, energy flex, peer count, demand intensity) in `DECValuePolicy._local_service_value`. **Reject:** Transformer / attention architecture (Prompt 04 forbids Transformer-first). |
| Jiang, Ye, Wang et al., data-driven EA for dynamic VRPTW under limited time, IEEE TASE 2025 | 10.1109/TASE.2025.3617650 | Abstract-level via search; full text not obtained this session. | Offline generalization + fast online construction; runtime caps. | **Adapt (planned):** train-only causal opportunity tables; wall-clock caps on RH/ALNS reference. Offline Casablanca demand histories **rejected** (none exist). |
| Wang, Cao, Jiang, Xiang, Zhang, DRL-ALNS for capacitated EVRP, IEEE TETCI 2024 | 10.1109/TETCI.2024.3444698 | Abstract/metadata. | State-dependent operator and charging strategy selection. | **Adapt:** safe charge menu + ALNS/VNS rolling-horizon reference (implementation status: charge menu in DEC policies; central RH/ALNS still open/BLOCKED if not completed). **Reject:** transplanting static ALNS that rewrites locked legs. |
| Wang, Ma, Zha, Ma, surrogate-accelerated EA for EVRP, IEEE TTE | 10.1109/TTE.2024.3443515 | Abstract/metadata. | Fast surrogate screening of expensive alternatives. | **Deferred** until profiler shows need. Distance surrogate ≠ our service-value model. |
| Wang, Zhang, Hong, Wang, attention-enhanced DRL for EV routing, IEEE TTE 2025 | 10.1109/TTE.2025.3574546 | Abstract/metadata. | Typed local/global route structure. | **Reject for this cycle** unless simple features fail under controlled comparison. |
| Wang, Qi, Wu, Xu, Wang, task-adaptive heterogeneous attention, IEEE TASE 2026 | 10.1109/TASE.2026.3754093 | Abstract/metadata. | Separate reusable routing representation from variant-specific feasibility. | **Software principle only** (modular policies). No MoE / large Transformer. |

## Mandatory competing literature

| Source | DOI / URL | Access | Relevance / threat | Adaptation |
|---|---|---|---|---|
| Los et al., *Value of information sharing for platform-based collaborative vehicle routing*, TRE 2020 | 10.1016/j.tre.2020.102011 ; TU Delft page; 4TU dataset 10.4121/12763868.v2 | Abstract + author page + dataset metadata. Full TRE text not obtained this session. | **Central novelty threat:** registry/common info vs marginal-cost/route info. Nine information-sharing policies in auction MAS for dynamic PDPTW. Position/route sharing cuts costs; marginal costs raise service. | Compare our registry-assisted local bids to no-peer and full-peer. Do **not** import their 1000-order instances as Casablanca ground truth. Mark full-text depth **LIMITED**. |
| Zhao et al., AC-DMTA, *Drones* 10(7):523, 2026 | 10.3390/drones10070523 | **Substantial article text accessed** via DOI landing (methods, certificates, interval bids, recency deconfliction; MDPI HTML 403 on direct fetch, content available through search/DOI cache). Authors: Chenxu Zhao, Meixuan Li, Xianqiang Zhu, Cheng Zhu. | Decision-triggered communication when stale info can change assignment; interval bids; winner/bundle/feasibility certificates; targeted updates. **Generic decision-triggered communication is already established.** | **Inspired baseline (not reproduction):** local staleness / uncertainty gate that suppresses send when peer bids already fresh and claim stable. File: to be `policies/ac_dmta_inspired.py` if completed this cycle; else BLOCKED and novelty narrowed. Overlap with DEC-value send suppression must be disclosed. |
| Ulmer et al., time-budgeting / offline-online ADP | 10.1287/trsc.2016.0719 , 10.1287/trsc.2017.0767 | DOI known; full text not re-read this session (prior RACE reports cite). | Opportunity value, post-decision state, causal rollouts. | Mandatory conceptual comparison to historical RACE postdecision / RH negatives. DEC-value differs by pricing peer-information actions under irreversible registry claims. |
| Froger et al. 2019; Montoya et al. 2017 | nonlinear charging formulations | Established citations in repo. | Charging optimization for known routes is not novel. | Reuse as independent charging reference only. |
| CBBA (Choi et al. 2009); ETCNet; MAPPO; GMIX; hybrid MARL/VNS EVRP | see Prompt 02 bibliography | Mixed; CBBA classic known; ETCNet abstract-level. | Standard baselines. | CBBA/CBAA-inspired and ETCNet-inspired: implement or mark BLOCKED and limit novelty. |

## Novelty risk register (honest)

1. **AC-DMTA already covers** decision-triggered / certificate-gated communication under stale info. Our DEC-value must show something beyond “send when uncertainty might matter,” ideally with energy/deadline witnesses and irreversible registry commitments in online EV pickup.
2. **Los et al.** already study value of information sharing levels in collaborative routing. Registry-assisted bids vs no-peer is close; we must not overclaim.
3. **Wang attention papers** are offline/static-ish EVRPTW with Transformers — different information regime. Borrowing features is fine; claiming architectural novelty is not.
4. **Unresolved:** full texts of Wang IEEE papers and Los TRE not obtained; AC-DMTA inspired baseline may remain incomplete this cycle → novelty gate cannot be PASS.

## Search log

- 2026-12-07: WebSearch “Zhao AC-DMTA…”, “Los value of information sharing…”, “Wang Heuristic-Augmented Attentions…”
- 2026-12-07: DOI fetch AC-DMTA (substantial text); MDPI direct 403; Wang TVT abstract via UK scholars / Crossref.
