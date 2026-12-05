"""Draws 03_Integrated_System/Architecture_Diagram.png"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
OUT = Path(__file__).resolve().parents[1] / "Architecture_Diagram.png"
fig, ax = plt.subplots(figsize=(16, 9.6)); ax.set_xlim(0, 160); ax.set_ylim(0, 96); ax.axis("off")
T, T2 = "#191919", "#4a5568"
def box(x, y, w, h, title, lines, fc, ec, fs=11.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.5", fc=fc, ec=ec, lw=1.6))
    ax.text(x + w / 2, y + h - 2.6, title, ha="center", va="top", fontsize=fs, fontweight="bold", color=T)
    ax.text(x + w / 2, y + h - 6.6, "\n".join(lines), ha="center", va="top", fontsize=8.6, color=T2, linespacing=1.4)
def arrow(x1, y1, x2, y2, label=None, dx=0, dy=1.8):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", color="#4a5568", lw=1.5, mutation_scale=15))
    if label: ax.text((x1 + x2) / 2 + dx, (y1 + y2) / 2 + dy, label, ha="center", fontsize=7.8, color=T2, style="italic")
def band(y, h, label, fc, right=False):
    ax.add_patch(FancyBboxPatch((0.5, y), 159, h, boxstyle="round,pad=0.2,rounding_size=1", fc=fc, ec="none"))
    if right:   # label at the bottom-left of the band (keeps it clear of the arrows)
        ax.text(2, y + 0.4, label, fontsize=9.5, fontweight="bold", color="#2d3748", va="bottom", ha="left")
    else:
        ax.text(2, y + h - 1.6, label, fontsize=9.5, fontweight="bold", color="#2d3748", va="top")
G, BL, OR, YE, AQ, PU = ("#f1f2f4", "#8a94a3"), ("#e8f1fc", "#257de0"), ("#fff1e9", "#f47230"), ("#fff6e0", "#d28e05"), ("#e3f7f2", "#00a888"), ("#efeafc", "#6a4ce2")
ax.text(1, 95, "FraudLens AI: integrated architecture", fontsize=16, fontweight="bold", va="top")
ax.text(158, 95, "Turning Financial Data into Fraud Intelligence", fontsize=10.5, color="#f47230", style="italic", va="top", ha="right")
ax.text(1, 91.2, "One PaySim dataset → Big Data pipeline (PySpark) → Machine Learning (scikit-learn + SHAP) → Streamlit investigation app & Power BI analytics",
        fontsize=10, color=T2, va="top")
band(64, 24, "01 · BIG DATA PROJECT (Apache Spark / PySpark, Google Colab)", "#f6f9fd")
band(30.6, 31.4, "02 · MACHINE LEARNING PROJECT (scikit-learn, Colab or local)", "#fffaf6", right=True)
band(1.5, 28.0, "03 · INTEGRATED SYSTEM", "#f7fcfa")
box(3, 66, 22, 17, "PaySim dataset", ["Kaggle ealaxi/paysim1", "6,362,620 rows · 11 cols", "493.5 MB CSV (synthetic)"], *G)
box(30, 66, 27, 17, "Spark ingestion & cleaning", ["explicit schema · quality report", "logged cleaning (0 rows lost)", "14 derived columns → Parquet"], *BL)
box(62, 66, 27, 17, "Spark SQL & EDA", ["12 queries · 2 joins", "groupBy · window functions", "EDA figures · MLlib baselines"], *BL)
box(94, 66, 30, 17, "Spark exports", ["Power BI star schema (11,720-row fact)", "dest_step_history.parquet", "(Window, earlier steps only)*"], *BL)
box(129, 66, 28, 17, "Shared data contracts", ["input · processed · feature", "model I/O · risk score", "review log · Power BI tables"], *PU)
arrow(25.8, 74.5, 29.2, 74.5); arrow(57.8, 74.5, 61.2, 74.5); arrow(89.8, 74.5, 93.2, 74.5)
box(3, 35, 30, 22, "Shared feature module", ["fraud_assistant/features.py", "base + amount anomaly +", "destination-sequence features", "(Spark output cross-checked)"], *OR)
box(38, 35, 36, 22, "Train & select", ["LR · Random Forest · HistGB", "default → 3-fold CV → tuning", "selection: validation PR-AUC", "class weights · account-based split"], *OR)
box(79, 35, 36, 22, "Evaluate & explain", ["test once: recall, precision, FPR", "risk tiers from validation", "error analysis · reliability", "exact TreeSHAP (global + local)"], *OR)
box(120, 35, 37, 22, "Saved artifacts", ["fraud_pipeline.joblib (complete)", "feature_schema · risk_tiers", "model_card · investigation_queue", "ML tables for Power BI"], *YE)
arrow(100, 65.2, 30, 57.8, "destination history (Spark → ML)", dx=8, dy=2.8)
arrow(33.8, 46, 37.2, 46); arrow(74.8, 46, 78.2, 46); arrow(115.8, 46, 119.2, 46)
box(8, 2.5, 62, 21, "FraudLens AI Streamlit app", ["individual transactions · human review", "ranked queue (High alert / Low; Medium only if validated) · risk score",
    "SHAP reasons in plain language · amount & sequence anomalies", "validated input (form / CSV, explicit history source) → same pipeline",
    "mark reviewed · escalate · notes → review_log.csv"], *AQ)
box(88, 2.5, 66, 21, "Microsoft Power BI (Windows)", ["aggregated business intelligence", "P1 Executive · P2 Fraud (incl. false alarms by tier)",
    "P3 Transactions · P4 ML performance (model comparison, tiers, SHAP)", "DAX measures on Spark + ML tables (one Dashboard_Data folder)",
    "HTML twin dashboard as verified backup"], *YE)
arrow(138, 34.2, 50, 24.3, "model + queue", dx=-6, dy=2.2); arrow(140, 34.2, 125, 24.3, "ML tables", dx=6, dy=1)
arrow(117, 65.2, 117.5, 24.3, "Spark tables", dx=-5, dy=-14)
ax.text(1, 0.2, "* Spark stages run in Google Colab; in the build environment their outputs were produced by the pandas reference pipeline with the same definitions.", fontsize=7.6, color=T2, style="italic")
fig.savefig(OUT, dpi=160, bbox_inches="tight", facecolor="white"); print("saved", OUT)
