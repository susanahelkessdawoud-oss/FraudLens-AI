"""Phase 3 - EDA and ML figures, drawn from the aggregated CSV outputs.

Heavy computation happens in Spark (spark_sql_analysis.py / model_training.py);
this script only plots the small aggregated results, which is the standard
big-data pattern: aggregate distributed, visualise locally.

Run:  python src/eda_plots.py [--ml]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mt
import numpy as np
import pandas as pd

import config as C

# Validated categorical slots (light mode). Legit = slot 1, Fraud = slot 2,
# fixed everywhere in the project (also the Power BI theme).
BLUE, ORANGE, AQUA, YELLOW, MAGENTA = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
LEGIT, FRAUD = BLUE, ORANGE
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
MODEL_COLORS = {"Logistic Regression": BLUE, "Decision Tree": ORANGE, "Random Forest": AQUA,
                "Gradient Boosting": YELLOW}

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 160, "font.size": 10.5, "axes.titlesize": 13,
    "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.labelcolor": TEXT2,
    "axes.edgecolor": "#cccccc", "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "xtick.color": TEXT2, "ytick.color": TEXT2, "legend.frameon": False, "font.family": "DejaVu Sans",
})


def fmt_big(x, _=None):
    for d, s in [(1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")]:
        if abs(x) >= d:
            return f"{x / d:.1f}{s}".replace(".0", "")
    return f"{x:.0f}"


def save(fig, name, subtitle=None):
    if subtitle:
        fig.text(0.01, -0.04, subtitle, fontsize=8.5, color=TEXT2, ha="left", va="bottom")
    C.FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(C.FIG_DIR / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("saved", name)


def r(name):
    return pd.read_csv(C.POWERBI_DIR / name)


def eda():
    t = r("type_summary.csv").sort_values("txn_count")
    # 1 transaction types
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.barh(t.type, t.txn_count, color=BLUE, height=0.6)
    for y, v in zip(t.type, t.txn_count):
        ax.text(v, y, f"  {v:,.0f} ({100 * v / t.txn_count.sum():.1f}%)", va="center", color=TEXT, fontsize=9.5)
    ax.set_title("Transactions by type")
    ax.set_xlabel("Number of transactions")
    ax.xaxis.set_major_formatter(mt.FuncFormatter(fmt_big)); ax.grid(axis="y", visible=False)
    ax.set_xlim(0, t.txn_count.max() * 1.3)
    save(fig, "fig01_transaction_types.png", "Query q02 over all 6,362,620 PaySim transactions")

    # 2 fraud by type: count and rate (two panels, one scale each)
    t2 = t.sort_values("type")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    axes[0].bar(t2.type, t2.fraud_count, color=FRAUD, width=0.6)
    axes[0].set_title("Fraud transactions by type"); axes[0].set_ylabel("Fraud transactions")
    axes[1].bar(t2.type, t2.fraud_rate_pct, color=FRAUD, width=0.6)
    axes[1].set_title("Fraud rate within each type"); axes[1].set_ylabel("Fraud rate (%)")
    for ax, col, f in [(axes[0], "fraud_count", "{:,.0f}"), (axes[1], "fraud_rate_pct", "{:.3f}%")]:
        for x, v in zip(t2.type, t2[col]):
            ax.text(x, v, f.format(v), ha="center", va="bottom", fontsize=9, color=TEXT)
        ax.grid(axis="x", visible=False); ax.tick_params(axis="x", labelsize=9)
    save(fig, "fig02_fraud_by_type.png", "Fraud occurs only in TRANSFER and CASH_OUT")

    # 3 amount distribution (log10 bins), normalised within class
    h = pd.read_csv(C.EDA_DIR / "amount_hist.csv")
    fig, ax = plt.subplots(figsize=(9, 4.2))
    for cls, col, lab in [(0, LEGIT, "Legitimate"), (1, FRAUD, "Fraud")]:
        d = h[h.isFraud == cls].sort_values("log10_bin")
        ax.step(d.log10_bin, 100 * d["count"] / d["count"].sum(), where="post", color=col, lw=2, label=lab)
    ax.set_title("Transaction amount distribution (share of each class)")
    ax.set_xlabel("Amount (log scale)"); ax.set_ylabel("% of class's transactions")
    ax.set_xticks(range(0, 9)); ax.set_xticklabels([fmt_big(10 ** i) for i in range(0, 9)])
    ax.legend()
    save(fig, "fig03_amount_distribution.png", "Bins of 0.25 decades; fraud is shifted to much larger amounts")

    # 4 volume and fraud over time (two stacked panels, same x)
    s = r("time_summary.csv")
    fig, axes = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
    axes[0].plot(s.step, s.txn_count, color=LEGIT, lw=1.2)
    axes[0].set_title("Transactions per hour (step)"); axes[0].set_ylabel("Transactions")
    axes[0].yaxis.set_major_formatter(mt.FuncFormatter(fmt_big))
    axes[1].plot(s.step, s.fraud_count, color=FRAUD, lw=1.2)
    axes[1].set_title("Fraud transactions per hour (step)"); axes[1].set_ylabel("Fraud transactions")
    axes[1].set_xlabel("Step (1 step = 1 simulated hour, 743 steps ≈ 31 days)")
    save(fig, "fig04_time_trends.png", "Legitimate volume follows a daily cycle and fades after step ~400; fraud stays roughly constant")

    # 5 fraud rate by hour of day
    hr = pd.read_csv(C.REPORTS_DIR / "reference_results" / "q04_by_hour.csv") \
        if not (C.SQL_RESULTS_DIR / "q04_by_hour.csv").exists() else pd.read_csv(C.SQL_RESULTS_DIR / "q04_by_hour.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    axes[0].bar(hr.hour_of_day, hr.txn_count, color=LEGIT, width=0.75)
    axes[0].set_title("All transactions by hour of day"); axes[0].set_ylabel("Transactions")
    axes[0].yaxis.set_major_formatter(mt.FuncFormatter(fmt_big))
    axes[1].bar(hr.hour_of_day, hr.fraud_rate_pct, color=FRAUD, width=0.75)
    axes[1].set_title("Fraud rate by hour of day"); axes[1].set_ylabel("Fraud rate (%)")
    for ax in axes:
        ax.set_xlabel("Hour of day (step - 1) mod 24"); ax.grid(axis="x", visible=False)
    save(fig, "fig05_hour_of_day.png", "Few legitimate transactions at hours 0-6 while fraud continues, so the fraud rate spikes at night")

    # 6 balance behaviour
    b = r("balance_patterns.csv")
    b = b[b.type.isin(C.FRAUD_PRONE_TYPES)]
    metrics = [("pct_orig_emptied", "Origin\nemptied"), ("pct_dest_zero_both", "Dest. stays\nat 0"),
               ("pct_orig_error", "Origin\nbalance error"), ("pct_dest_error", "Dest.\nbalance error")]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), sharey=True)
    for ax, ty in zip(axes, C.FRAUD_PRONE_TYPES):
        x = np.arange(len(metrics))
        for k, (cls, col, lab) in enumerate([(0, LEGIT, "Legitimate"), (1, FRAUD, "Fraud")]):
            row = b[(b.type == ty) & (b.isFraud == cls)].iloc[0]
            vals = [row[m] for m, _ in metrics]
            ax.bar(x + (k - 0.5) * 0.36, vals, width=0.34, color=col, label=lab)
            for xi, v in zip(x, vals):
                ax.text(xi + (k - 0.5) * 0.36, v, f"{v:.0f}%", ha="center", va="bottom", fontsize=8.5)
        ax.set_xticks(x); ax.set_xticklabels([l for _, l in metrics], fontsize=9)
        ax.set_title(ty); ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("% of transactions"); axes[0].set_ylim(0, 112)
    h_, l_ = axes[0].get_legend_handles_labels()
    fig.legend(h_, l_, loc="upper right", ncol=2, bbox_to_anchor=(0.99, 1.0))
    fig.suptitle("Balance behaviour: fraud vs legitimate", x=0.01, ha="left", fontweight="bold", fontsize=13)
    fig.subplots_adjust(top=0.84)
    save(fig, "fig06_balance_patterns.png", "Fraud almost always empties the origin account; legitimate transactions usually show a balance error")

    # 7 scatter amount vs origin balance (sample)
    sp = pd.read_csv(C.EDA_DIR / "sample_points.csv")
    fig, ax = plt.subplots(figsize=(7.5, 6))
    for cls, col, lab, z in [(0, LEGIT, "Legitimate (20,000-row sample)", 1), (1, FRAUD, "Fraud (all 8,213)", 2)]:
        d = sp[sp.isFraud == cls]
        ax.scatter(d.oldbalanceOrg + 1, d.amount + 1, s=8, alpha=0.35, color=col, label=lab, zorder=z,
                   edgecolors="none")
    ax.set_xscale("log"); ax.set_yscale("log")
    lim = [1, 1e8]; ax.plot(lim, lim, color=TEXT2, lw=1, ls="--", zorder=3)
    ax.text(3e6, 1.2e7, "amount = origin balance", color=TEXT2, fontsize=8.5, rotation=40)
    ax.set_xlabel("Origin balance before transaction (+1, log)"); ax.set_ylabel("Amount (+1, log)")
    ax.set_title("Amount vs origin balance (TRANSFER + CASH_OUT)")
    ax.legend(loc="lower right", markerscale=2)
    save(fig, "fig07_amount_vs_balance.png", "Fraud concentrates on the diagonal: the full balance is moved")

    # 8 correlation heatmap (diverging, gray midpoint)
    cm = pd.read_csv(C.EDA_DIR / "corr_matrix.csv").pivot(index="feature_x", columns="feature_y", values="corr")
    order = [c for c in ["amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest",
                         "orig_balance_diff", "dest_balance_diff", "error_balance_orig", "error_balance_dest",
                         "hour_of_day", "isFraud"]]
    cm = cm.loc[order, order]
    from matplotlib.colors import LinearSegmentedColormap
    cmap = LinearSegmentedColormap.from_list("div", ["#1757ac", "#84b9f3", "#efefef", "#f39a9a", "#c2282a"])
    fig, ax = plt.subplots(figsize=(9, 7.5))
    im = ax.imshow(cm.values, cmap=cmap, vmin=-1, vmax=1)
    ax.set_xticks(range(len(order))); ax.set_xticklabels(order, rotation=45, ha="right", fontsize=9)
    ax.set_yticks(range(len(order))); ax.set_yticklabels(order, fontsize=9); ax.grid(False)
    for i in range(len(order)):
        for j in range(len(order)):
            v = cm.values[i, j]
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=7.5,
                    color="white" if abs(v) > 0.7 else TEXT)
    fig.colorbar(im, ax=ax, shrink=0.8, label="Pearson correlation")
    ax.set_title("Correlation of numerical features (TRANSFER + CASH_OUT)")
    save(fig, "fig08_correlation.png", "Pearson correlation over 2,770,409 TRANSFER + CASH_OUT rows")

    # 9 suspicious patterns: rate and coverage
    p = r("suspicious_patterns.csv").sort_values("pattern", ascending=False)
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.6), sharey=True)
    axes[0].barh(p.pattern, p.fraud_rate_pct, color=FRAUD, height=0.6)
    axes[0].set_title("Share of matching transactions that are fraud"); axes[0].set_xlabel("Fraud rate (%)")
    axes[1].barh(p.pattern, p.fraud_coverage_pct, color=BLUE, height=0.6)
    axes[1].set_title("Share of all fraud caught by the rule"); axes[1].set_xlabel("Coverage of fraud (%)")
    for ax, col in [(axes[0], "fraud_rate_pct"), (axes[1], "fraud_coverage_pct")]:
        for y, v in zip(p.pattern, p[col]):
            ax.text(v, y, f" {v:.2f}%", va="center", fontsize=8.5)
        ax.set_xlim(0, 118); ax.grid(axis="y", visible=False)
    axes[0].tick_params(axis="y", labelsize=8.5)
    save(fig, "fig09_suspicious_patterns.png", "Rules from query q07, evaluated over all 6,362,620 transactions")

    # 10 amount buckets
    a = pd.read_csv((C.SQL_RESULTS_DIR if (C.SQL_RESULTS_DIR / "q06_by_amount_bucket.csv").exists()
                     else C.REPORTS_DIR / "reference_results") / "q06_by_amount_bucket.csv")
    fig, ax = plt.subplots(figsize=(9, 4))
    lbl = a.amount_bucket.str[3:]
    ax.bar(lbl, a.fraud_rate_pct, color=FRAUD, width=0.6)
    for x, v, n in zip(lbl, a.fraud_rate_pct, a.fraud_count):
        ax.text(x, v, f"{v:.2f}%\n({n:,} fraud)", ha="center", va="bottom", fontsize=8.5)
    ax.set_ylim(0, a.fraud_rate_pct.max() * 1.25)
    ax.set_title("Fraud rate by transaction amount"); ax.set_ylabel("Fraud rate (%)"); ax.set_xlabel("Amount bucket")
    ax.grid(axis="x", visible=False)
    save(fig, "fig10_amount_buckets.png")


def ml():
    m = r("model_metrics.csv")
    tuned = m[m.threshold_type == "tuned_on_validation"]
    # 11 model comparison, both feature sets
    mets = ["precision", "recall", "f1", "pr_auc"]
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.5), sharey=True)
    for ax, fs, title in [(axes[0], "full", "All features (incl. balances)"),
                          (axes[1], "no_balance", "Without balance features")]:
        d = tuned[tuned.feature_set == fs].set_index("model").loc[C.MODEL_NAMES]
        x = np.arange(len(mets))
        for k, name in enumerate(C.MODEL_NAMES):
            ax.bar(x + (k - 1.5) * 0.2, d.loc[name, mets], width=0.18, color=MODEL_COLORS[name], label=name)
        ax.set_xticks(x); ax.set_xticklabels(["Precision", "Recall", "F1", "PR-AUC"])
        ax.set_title(title); ax.set_ylim(0, 1.05); ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Score on test set"); axes[1].legend(loc="upper right", fontsize=8.5)
    save(fig, "fig11_model_comparison.png", "Test split; threshold tuned on the validation split (max F1)")

    # 12 confusion matrices
    cm = r("confusion_matrix.csv")
    cm = cm[cm.feature_set == "full"]
    fig, axes = plt.subplots(1, 4, figsize=(15, 3.8))
    for ax, name in zip(axes, C.MODEL_NAMES):
        d = cm[cm.model == name]
        mat = np.array([[d[(d.actual_label == a) & (d.predicted_label == p)]["count"].sum()
                         for p in ["Legitimate", "Fraud"]] for a in ["Legitimate", "Fraud"]])
        ax.imshow([[0, 1], [1, 0]], cmap=matplotlib.colors.ListedColormap(["#cce3fd", "#fde0d2"]))
        for i in range(2):
            for j in range(2):
                ax.text(j, i, f"{mat[i, j]:,}", ha="center", va="center", fontsize=11, fontweight="bold")
        ax.set_xticks([0, 1]); ax.set_xticklabels(["Pred. legit", "Pred. fraud"])
        ax.set_yticks([0, 1]); ax.set_yticklabels(["Actual legit", "Actual fraud"])
        ax.set_title(name, fontsize=11); ax.grid(False)
    save(fig, "fig12_confusion_matrices.png", "Test split (553,414 TRANSFER/CASH_OUT rows, 1,629 fraud), all features, tuned threshold")

    # 13 precision-recall curves
    cv = r("model_curves.csv")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), sharey=True)
    for ax, fs, title in [(axes[0], "full", "All features"), (axes[1], "no_balance", "Without balance features")]:
        for name in C.MODEL_NAMES:
            d = cv[(cv.model == name) & (cv.feature_set == fs)].sort_values("threshold")
            ax.plot(d.recall, d.precision, color=MODEL_COLORS[name], lw=2, label=name)
        ax.set_xlabel("Recall (fraud caught)"); ax.set_title(f"Precision-recall: {title.lower()}")
        ax.set_xlim(0, 1.02); ax.set_ylim(0, 1.02)
    axes[0].set_ylabel("Precision"); axes[0].legend(loc="lower left", fontsize=8.5)
    save(fig, "fig13_precision_recall.png", "Each point is a threshold from 0.01 to 0.99, test split")

    # 14 feature importance (best full model)
    import json
    card = json.load(open(next(p for p in [C.MODELS_DIR / "spark" / "model_card.json",
                                           C.MODELS_DIR / "reference" / "model_card.json"] if p.exists())))
    fi = r("feature_importance.csv")
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    for ax, fs, name in [(axes[0], "full", card["best_model"]),
                         (axes[1], "no_balance", card["best_model_no_balance_features"])]:
        d = fi[(fi.model == name) & (fi.feature_set == fs)].sort_values("importance")
        ax.barh(d.feature, d.importance, color=BLUE, height=0.6)
        for y, v in zip(d.feature, d.importance):
            ax.text(v, y, f" {v:.3f}", va="center", fontsize=8.5)
        ax.set_title(f"{name} ({'all features' if fs == 'full' else 'no balances'})", fontsize=11.5)
        ax.set_xlabel("Normalised importance"); ax.grid(axis="y", visible=False)
        ax.set_xlim(0, d.importance.max() * 1.2)
    save(fig, "fig14_feature_importance.png")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ml", action="store_true")
    a = ap.parse_args()
    eda()
    if a.ml:
        ml()
