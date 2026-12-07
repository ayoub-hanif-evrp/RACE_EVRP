#!/usr/bin/env python3
"""Generate every final table (CSV) and figure (SVG+PNG) from raw frozen rows. No manual edits.

Inputs : data/casablanca/online_results/research_v2/stage03_confirmatory_R_v1/rows.json (confirmatory)
         optional exploratory diagnostics (stage03_diag_*), replay subset.
Outputs: paper/research_v2/tables/*.csv, paper/research_v2/figures/*.{svg,png},
         configs/research_v2/final_job_plan.csv
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "data/casablanca/online_results/research_v2"
OUT_T = ROOT / "paper/research_v2/tables"
OUT_F = ROOT / "paper/research_v2/figures"
OUT_T.mkdir(parents=True, exist_ok=True)
OUT_F.mkdir(parents=True, exist_ok=True)

M = ["v2_A_no_comm", "v2_B_full_comm", "v2_D_urgency_gate", "v2_E_event", "v2_I_dec_rule"]
LABEL = {"v2_A_no_comm": "A no-comm", "v2_B_full_comm": "B full", "v2_D_urgency_gate": "D urgency",
         "v2_E_event": "E event", "v2_I_dec_rule": "I DEC-rule"}
COL = {"v2_A_no_comm": "#4d4d4d", "v2_B_full_comm": "#b2182b", "v2_D_urgency_gate": "#ef8a62",
       "v2_E_event": "#67a9cf", "v2_I_dec_rule": "#1b7837"}
SEED = 20260101  # fixed bootstrap seed for the figure/table pipeline
NB = 10000


def boot(xs, nb=NB, seed=SEED):
    rnd = random.Random(seed)
    n = len(xs)
    ms = sorted(sum(xs[rnd.randrange(n)] for _ in range(n)) / n for _ in range(nb))
    return sum(xs) / n, ms[int(0.025 * nb)], ms[int(0.975 * nb)]


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def save(fig, name):
    fig.savefig(OUT_F / f"{name}.svg", bbox_inches="tight")
    fig.savefig(OUT_F / f"{name}.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    rows_bytes = (BASE / "stage03_confirmatory_R_v1/rows.json").read_bytes()
    rows = json.loads(rows_bytes)
    rows_sha = hashlib.sha256(rows_bytes).hexdigest()
    ok = [r for r in rows if r["ok"]]
    P = defaultdict(dict)
    for r in ok:
        P[(r["regime"], r["episode_index"], r["delay_s"])][r["method_id"]] = r
    keys = sorted(P)

    # --- job plan ---
    write_csv(ROOT / "configs/research_v2/final_job_plan.csv",
              ["regime", "episode_index", "delay_s", "method_id", "seed", "scenario_id", "ok"],
              [[r["regime"], r["episode_index"], r["delay_s"], r["method_id"], r["seed"], r["scenario_id"], r["ok"]]
               for r in rows])

    def c(a, b, f=None, metric="on_time_rate_all"):
        return [P[k][a][metric] - P[k][b][metric] for k in keys
                if a in P[k] and b in P[k] and (f is None or f(k))]

    # --- by method ---
    bm = []
    for m in M:
        ot = [P[k][m]["on_time_rate_all"] for k in keys]
        by = [P[k][m]["n_bid_bytes"] for k in keys]
        a = boot(ot)
        b = boot(by)
        bm.append([m, len(ot), a[0], a[1], a[2], b[0], b[1], b[2]])
    write_csv(OUT_T / "by_method.csv",
              ["method", "n_scenario_delay_cells", "mean_ot", "ot_lo", "ot_hi", "mean_bid_bytes", "bytes_lo", "bytes_hi"], bm)

    # --- primary + exploratory contrasts ---
    I = "v2_I_dec_rule"
    rows_c = []
    status = {"v2_B_full_comm": "PRIMARY_H1", "v2_D_urgency_gate": "PRIMARY_H3", "v2_E_event": "PRIMARY_H3",
              "v2_A_no_comm": "EXPLORATORY_unregistered"}
    for o in ["v2_B_full_comm", "v2_D_urgency_gate", "v2_E_event", "v2_A_no_comm"]:
        d = c(I, o)
        mean, lo, hi = boot(d)
        w = sum(1 for x in d if x > 1e-12); l = sum(1 for x in d if x < -1e-12)
        rows_c.append([f"I - {o}", status[o], len(d), mean, lo, hi, w, len(d) - w - l, l])
    for a_, b_ in [("v2_B_full_comm", "v2_A_no_comm"), ("v2_D_urgency_gate", "v2_A_no_comm"), ("v2_E_event", "v2_A_no_comm")]:
        d = c(a_, b_)
        mean, lo, hi = boot(d)
        w = sum(1 for x in d if x > 1e-12); l = sum(1 for x in d if x < -1e-12)
        rows_c.append([f"{a_} - {b_}", "EXPLORATORY_unregistered", len(d), mean, lo, hi, w, len(d) - w - l, l])
    rat = [P[k][I]["n_bid_bytes"] / P[k]["v2_B_full_comm"]["n_bid_bytes"] for k in keys if P[k]["v2_B_full_comm"]["n_bid_bytes"] > 0]
    mean, lo, hi = boot(rat)
    rows_c.append(["bytes I / B (ratio of per-cell bytes)", "PRIMARY_H2", len(rat), mean, lo, hi, "", "", ""])
    write_csv(OUT_T / "contrasts.csv",
              ["contrast", "status", "n", "mean_diff_or_ratio", "ci95_lo", "ci95_hi", "wins", "ties", "losses"], rows_c)

    # --- strata ---
    st = []
    for reg in ["baseline", "conflict_dense", "peak_stress", "tight_windows"]:
        for dl in [0.0, 30.0]:
            f = lambda k, reg=reg, dl=dl: k[0] == reg and k[2] == dl
            for nm, a_, b_ in [("I-A", I, "v2_A_no_comm"), ("I-B", I, "v2_B_full_comm"), ("B-A", "v2_B_full_comm", "v2_A_no_comm")]:
                d = c(a_, b_, f)
                mean, lo, hi = boot(d)
                st.append([reg, dl, nm, len(d), mean, lo, hi])
    write_csv(OUT_T / "strata_regime_delay.csv", ["regime", "delay_s", "contrast", "n", "mean", "ci95_lo", "ci95_hi"], st)

    # --- macro vs micro (micro = pooled served/released) ---
    mm = []
    for m in M:
        tot_s = sum(P[k][m]["n_served"] for k in keys)
        tot_r = sum(P[k][m]["n_released"] for k in keys)
        macro = sum(P[k][m]["on_time_rate_all"] for k in keys) / len(keys)
        mm.append([m, macro, tot_s / tot_r if tot_r else None])
    write_csv(OUT_T / "macro_vs_micro.csv", ["method", "macro_mean_ot_per_cell", "micro_served_over_released"], mm)

    # --- optional exploratory ---
    for rid in ["stage03_diag_mechanism_v1", "stage03_diag_staging_v1"]:
        p = BASE / rid / "rows.json"
        if p.is_file():
            dr = [r for r in json.loads(p.read_text(encoding="utf-8")) if r["ok"]]
            agg = defaultdict(list)
            for r in dr:
                agg[(r["regime"], r["delay_s"], r["method_id"])].append(r["on_time_rate_all"])
            write_csv(OUT_T / f"exploratory_{rid}.csv", ["regime", "delay_s", "variant", "n", "mean_ot"],
                      [[k[0], k[1], k[2], len(v), sum(v) / len(v)] for k, v in sorted(agg.items())])
            pooled = defaultdict(list)
            for r in dr:
                pooled[r["method_id"]].append((r["regime"], r["episode_index"], r["delay_s"], r["on_time_rate_all"], r["n_bid_bytes"]))
            write_csv(OUT_T / f"exploratory_{rid}_pooled.csv", ["variant", "n", "mean_ot", "mean_bytes"],
                      [[v, len(x), sum(t[3] for t in x) / len(x), sum(t[4] for t in x) / len(x)] for v, x in sorted(pooled.items())])

    # ===== Figures =====
    # 1 Pareto (service vs bytes)
    fig, ax = plt.subplots(figsize=(6, 4))
    for m in M:
        ot = [P[k][m]["on_time_rate_all"] for k in keys]
        by = [P[k][m]["n_bid_bytes"] for k in keys]
        a, b = boot(ot), boot(by)
        ax.errorbar(b[0] / 1e3, a[0], xerr=[[ (b[0] - b[1]) / 1e3], [(b[2] - b[0]) / 1e3]],
                    yerr=[[a[0] - a[1]], [a[2] - a[0]]], fmt="o", color=COL[m], label=LABEL[m], capsize=3)
    ax.set_xlabel("Peer-bid bytes per episode (kB) [peer channel only]")
    ax.set_ylabel("On-time rate (all released requests)")
    ax.set_title("Service vs communication (CONFIRMATORY, n=160 cells, 95% paired-boot CI)", fontsize=8)
    ax.legend(fontsize=7)
    save(fig, "fig1_service_vs_bytes")

    # 2 Forest
    names, ms, los, his, cols = [], [], [], [], []
    for r in rows_c:
        if r[0].startswith("bytes"):
            continue
        names.append(f"{r[0].replace('v2_', '')}\n[{r[1].split('_')[0].lower()}]")
        ms.append(r[3] * 100); los.append(r[4] * 100); his.append(r[5] * 100)
        cols.append("#1b7837" if r[1].startswith("PRIMARY") else "#7f7f7f")
    fig, ax = plt.subplots(figsize=(6.5, 4))
    for i, (m_, lo_, hi_, c_) in enumerate(zip(ms, los, his, cols)):
        ax.errorbar(m_, i, xerr=[[m_ - lo_], [hi_ - m_]], fmt="o", color=c_, capsize=3)
    ax.axvline(0, color="k", lw=0.8)
    ax.axvline(-2, color="r", lw=0.8, ls="--")
    ax.set_yticks(range(len(names))); ax.set_yticklabels(names, fontsize=6)
    ax.set_xlabel("On-time difference (percentage points); dashed = H1 margin -2 pp")
    ax.set_title("Paired effects: green = registered primary; grey = EXPLORATORY", fontsize=8)
    save(fig, "fig2_forest_paired_effects")

    # 3 per-scenario distribution
    fig, ax = plt.subplots(figsize=(6.5, 4))
    data = [[P[k][m]["on_time_rate_all"] for k in keys] for m in M]
    ax.boxplot(data, tick_labels=[LABEL[m] for m in M], showmeans=True)
    ax.set_ylabel("On-time rate per (scenario, delay) cell")
    ax.set_title("Distribution over 160 confirmatory cells (no axis truncation)", fontsize=8)
    ax.set_ylim(0, 1.0)
    save(fig, "fig3_distribution_by_cell")

    # 4 heatmap strata I-A and B-A
    regs = ["baseline", "conflict_dense", "peak_stress", "tight_windows"]
    fig, axs = plt.subplots(1, 2, figsize=(8, 3.2))
    for ax, nm in zip(axs, ["I-A", "B-A"]):
        mat = [[next(x[4] for x in st if x[0] == rg and x[1] == dl and x[2] == nm) * 100 for dl in (0.0, 30.0)] for rg in regs]
        im = ax.imshow(mat, cmap="RdBu", vmin=-6, vmax=6, aspect="auto")
        ax.set_xticks([0, 1]); ax.set_xticklabels(["delay 0 s", "delay 30 s"])
        ax.set_yticks(range(4)); ax.set_yticklabels(regs, fontsize=7)
        for i in range(4):
            for j in range(2):
                ax.text(j, i, f"{mat[i][j]:+.1f}", ha="center", va="center", fontsize=8)
        ax.set_title(f"{nm} (pp), EXPLORATORY strata", fontsize=8)
    fig.colorbar(im, ax=axs, shrink=0.8)
    save(fig, "fig4_strata_heatmap")

    # 5 exploratory diagnostics
    p = BASE / "stage03_diag_staging_v1/rows.json"
    if p.is_file():
        dr = [r for r in json.loads(p.read_text(encoding="utf-8")) if r["ok"]]
        g = defaultdict(list)
        for r in dr:
            g[r["method_id"]].append(r["on_time_rate_all"])
        fig, ax = plt.subplots(figsize=(5, 3.5))
        order = ["A_causal", "B_causal", "A_legacy", "B_legacy"]
        vals = [sum(g[o]) / len(g[o]) if g[o] else 0 for o in order]
        ax.bar(order, vals, color=["#4d4d4d", "#b2182b", "#4d4d4d", "#b2182b"])
        ax.set_ylim(0, 1)
        ax.set_ylabel("On-time rate, conflict_dense, delay 0")
        ax.set_title("EXPLORATORY dev-bank: staging ablation", fontsize=8)
        save(fig, "fig5_staging_ablation_exploratory")

    meta = {"rows_sha256": rows_sha, "n_rows": len(rows), "n_ok": len(ok), "bootstrap_seed": SEED, "bootstrap_resamples": NB}
    (OUT_T / "provenance.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
