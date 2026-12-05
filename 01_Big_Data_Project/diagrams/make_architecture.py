"""Draws diagrams/system_architecture.png (matplotlib)."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = Path(__file__).resolve().parent / "system_architecture.png"
fig, ax = plt.subplots(figsize=(15, 8.4))
ax.set_xlim(0, 150); ax.set_ylim(0, 84); ax.axis("off")
T, T2 = "#191919", "#555555"


def box(x, y, w, h, title, lines, fc, ec):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.6", fc=fc, ec=ec, lw=1.6))
    ax.text(x + w / 2, y + h - 3.2, title, ha="center", va="top", fontsize=11.5, fontweight="bold", color=T)
    ax.text(x + w / 2, y + h - 7.6, "\n".join(lines), ha="center", va="top", fontsize=8.8, color=T2, linespacing=1.45)


def arrow(x1, y1, x2, y2, label=None):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", color="#4a5568", lw=1.6,
                                                                  mutation_scale=16))
    if label:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 2.2, label, ha="center", fontsize=8, color=T2, style="italic")


BLUE, BLUEE = "#e8f1fc", "#257de0"
ORG, ORGE = "#fff1e9", "#f47230"
AQ, AQE = "#e3f7f2", "#00a888"
YEL, YELE = "#fff6e0", "#d28e05"
GR, GRE = "#f1f2f4", "#8a94a3"

ax.text(1, 82, "System architecture: Big Data financial fraud detection", fontsize=16, fontweight="bold", color=T, va="top")
ax.text(1, 78.2, "Original CSV → PySpark processing → Spark SQL & MLlib → exported analytical tables → Power BI",
        fontsize=10.5, color=T2, va="top")

# row 1
box(1, 50, 24, 22, "1. Raw dataset", ["PaySim CSV (Kaggle)", "6,362,620 rows · 11 cols", "493.5 MB", "data/raw/"], GR, GRE)
box(31, 50, 28, 22, "2. Spark ingestion", ["SparkSession (local[*])", "explicit StructType schema", "quality report: nulls,", "duplicates, class balance"], BLUE, BLUEE)
box(65, 50, 28, 22, "3. Cleaning & features", ["logged cleaning rules", "(0 rows dropped)", "derived columns: day, hour,", "balance diffs & errors, flags"], BLUE, BLUEE)
box(99, 50, 24, 22, "4. Parquet store", ["transactions_clean.parquet", "partitionBy(type)", "columnar, compressed", "data/processed/"], BLUE, BLUEE)
arrow(25.8, 61, 30.2, 61)
ax.text(28, 64.5, "read", ha="center", fontsize=8, color=T2, style="italic")
arrow(59.8, 61, 64.2, 61)
arrow(93.8, 61, 98.2, 61)
ax.text(96, 64.5, "write", ha="center", fontsize=8, color=T2, style="italic")
# row 2
box(14, 19, 30, 24, "5. Spark SQL & EDA", ["12 SQL queries: KPIs, by type,", "by time, patterns, 2 joins", "groupBy aggregates,", "MLlib Correlation, sampleBy", "→ matplotlib figures"], AQ, AQE)
box(52, 19, 34, 24, "6. Machine learning (MLlib)", ["TRANSFER + CASH_OUT (2.77M)", "split 70/10/20 (deterministic)", "class weights · threshold on val.", "LR · Decision Tree · RF · GBT", "full vs no-balance features"], ORG, ORGE)
box(94, 19, 26, 24, "7. Analytical exports", ["data/powerbi/*.csv", "fact table (11,720 rows)", "4 dimensions, fraud detail,", "model metrics, confusion,", "importance, PR curves"], YEL, YELE)
arrow(111, 49.2, 106, 44)
arrow(105, 49.2, 36, 44)
arrow(108, 49.2, 72, 44)
ax.plot([29, 29, 104], [18.2, 15.5, 15.5], color="#4a5568", lw=1.6)
arrow(104, 15.5, 104, 18.2)
ax.text(66, 16.4, "aggregates", ha="center", fontsize=8, color=T2, style="italic")
arrow(86.8, 31, 93.2, 31)
ax.text(90, 33, "metrics", ha="center", fontsize=8, color=T2, style="italic")
# row 3
box(126, 19, 23, 53, "8. Microsoft Power BI", ["Power Query (power_query.m)", "star schema + DAX measures", "", "Page 1 Executive Overview", "Page 2 Fraud Analysis", "Page 3 Transaction Analysis", "Page 4 ML Performance", "", "slicers · cross-filter", "drill-down · tooltips", "", "HTML twin dashboard:", "fraud_dashboard.html"], YEL, YELE)
arrow(120.8, 31, 125.2, 31)
box(14, 1, 106, 10, "", [], GR, GRE)
ax.text(67, 8.4, "Verification layer", ha="center", fontsize=10.5, fontweight="bold", color=T)
ax.text(67, 3.8, "pytest: row counts & reconciliation · Spark vs reference cross-check · model reload check · "
        "expected DAX values · dashboard interaction test", ha="center", fontsize=8.8, color=T2)
fig.savefig(OUT, dpi=170, bbox_inches="tight", facecolor="white")
print("saved", OUT)
