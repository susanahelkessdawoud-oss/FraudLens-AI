CELLS = []
M = lambda s: CELLS.append(("markdown", s))  # noqa: E731
P = lambda s: CELLS.append(("code", s))      # noqa: E731

M(r"""# 🔎 FraudLens AI: Machine Learning Notebook
*Turning Financial Data into Fraud Intelligence* · Explainable Mobile-Money Fraud Investigation Assistant (Field 03 · ID 11: Payment Fraud Investigation Assistant)
**Field 03 · FinTech & Risk Analytics · ID 11.** *"Rank suspicious mobile-money transactions for human investigation. Explain amount and sequence anomalies; transaction review panel."* Dataset: **PaySim synthetic transactions**. Watch: *synthetic data; quantify false alarms and fraud recall.*

This notebook covers all eight sections of the ML project specification:

| Section | Content |
|---|---|
| 01 | Problem Definition & Data Understanding |
| 02 | Data Cleaning |
| 03 | Exploratory Data Analysis (03.A–03.D) |
| 04 | Data Preprocessing (incl. new amount- and sequence-anomaly features) |
| 05 | Build & Train Models (3 algorithms, default vs tuned, cross-validation) |
| 06 | Model Evaluation, Error Analysis & Reliability (false alarms, recall, risk tiers) |
| 07 | Explainable AI (SHAP: global + local, plain language) |
| 08 | Application & Deployment (saved pipeline → Streamlit investigation app) |

**Integration with the Big Data project:** the data comes from the same PaySim file processed by the PySpark pipeline in `01_Big_Data_Project`. When the Spark notebook has exported the ML feature table (`04_Datasets_and_Artifacts/Processed_Datasets/ml_features.parquet`), this notebook loads it. Otherwise it builds the identical features from the raw CSV with the shared module `fraud_assistant.features`. The saved pipeline feeds the Streamlit app and the Power BI ML page.""")

M(r"""## 00 · Setup
Works in **Google Colab** (mounts Drive, finds `FraudLens_AI/`) and **locally** (finds the project root automatically). No paths to edit.""")
P(r"""import os, sys, time, json, glob, zipfile, shutil, warnings
from pathlib import Path
warnings.filterwarnings("ignore")
IN_COLAB = "google.colab" in sys.modules
if IN_COLAB:
    from google.colab import drive
    drive.mount("/content/drive")
    DRIVE = Path("/content/drive/MyDrive")
    ROOT = DRIVE / "FraudLens_AI"
    if not ROOT.exists():
        zips = sorted(DRIVE.glob("FraudLens_AI*.zip"))
        assert zips, "Upload FraudLens_AI_FINAL_VERIFIED.zip to the top level of My Drive"
        with zipfile.ZipFile(zips[0]) as z: z.extractall(DRIVE)
    # the saved pipeline was built with scikit-learn 1.9.1; use the same version for identical results
    os.system(f"{sys.executable} -m pip install -q 'scikit-learn==1.9.1' shap")
else:
    ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "04_Datasets_and_Artifacts").exists())
sys.path.insert(0, str(ROOT / "02_Machine_Learning_Project" / "Source_Code"))

ML = ROOT / "02_Machine_Learning_Project"; ART = ROOT / "04_Datasets_and_Artifacts"
FIG, TAB, XAI_DIR, MODELS = ML / "Outputs" / "figures", ML / "Outputs" / "tables", ML / "XAI_Results", ML / "Models"
MODEL_DIR, PROC, DASH = ART / "Saved_Model_Pipeline", ART / "Processed_Datasets", ART / "Dashboard_Data"
for d in [FIG, TAB, XAI_DIR, MODELS, MODEL_DIR, PROC, DASH]:
    d.mkdir(parents=True, exist_ok=True)

import numpy as np, pandas as pd, sklearn
import matplotlib; import matplotlib.pyplot as plt
from IPython.display import display
from fraud_assistant import features as FE, modeling as MD, xai as XAI
pd.set_option("display.width", 160); pd.set_option("display.max_columns", 30)
BLUE, ORANGE, AQUA, YELLOW, GREY = "#257de0", "#f47230", "#00b894", "#f2a600", "#8a94a3"
plt.rcParams.update({"figure.dpi": 100, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": "#e6e6e6", "axes.axisbelow": True, "axes.titleweight": "bold",
                     "axes.titlelocation": "left", "legend.frameon": False})
def savefig(fig, name):
    fig.savefig(FIG / name, dpi=140, bbox_inches="tight", facecolor="white"); plt.show()
def savetab(df_, name):
    df_.to_csv(TAB / name, index=False); return df_
SEED = MD.SEED
print(f"Project root: {ROOT}\nscikit-learn {sklearn.__version__} | pandas {pd.__version__} | numpy {np.__version__}")""")

# ------------------------------------------------------------------ 01
M(r"""---
# 01 · Problem Definition & Data Understanding
### The real-world problem
Mobile-money operators process millions of transactions per day. Fraudsters take over customer accounts, **transfer** the balance to another account and **cash it out**. Fraud is extremely rare (about 1 in 775 transactions), so investigators cannot review everything, and fixed rules either miss fraud or raise floods of false alarms.

### Intended users and how the system is used
* **Fraud investigators / analysts** at a mobile-money operator. They open the **FraudLens AI investigation app** (Streamlit). It shows a **ranked queue** of transactions with a **risk score**, a **risk tier** and **plain-language reasons** (SHAP). They inspect details, then mark a transaction *reviewed*, *escalate* it, and add notes.
* **Risk managers** use the **Power BI** dashboard for aggregated monitoring: fraud KPIs, false-alarm volumes per tier, model performance.

### Why machine learning
Fraud is a non-linear combination of signals: amount vs balance, balance inconsistencies, first-contact destinations, time of day. ML learns these combinations from labelled history and produces a **ranking**, which is exactly what a limited investigation team needs. The built-in rule in the data (`isFlaggedFraud`) catches only 16 of 8,213 frauds.

### Objectives, expected output and measurable success criteria
| Objective | Output | Success criterion (checked on the untouched test split) |
|---|---|---|
| Detect fraud | risk score per transaction + decision | **Fraud recall ≥ 0.95** at the decision threshold chosen on validation |
| Keep false alarms manageable | risk tiers High / Low (+ Medium only if validation justifies it) | **High-tier precision ≥ 0.90**, with false alarms per tier reported (*Watch* item) |
| Rank for investigation | ordered queue | **PR-AUC ≥ 0.90** (ranking quality under imbalance) |
| Explain every alert | SHAP reasons | local accuracy: base + Σ SHAP = model score for every explained row |
| Usable application | Streamlit app | validates input, never crashes on bad input, uses the same feature schema |

**Task type:** supervised **binary classification** (target `isFraud`), used for **risk ranking**.""")
P(r"""t0 = time.time()
RAW_CSV = next((p for p in [ROOT / "01_Big_Data_Project" / "data" / "raw" / "PS_20174392719_1491204439457_log.csv",
                            Path("/content/work/raw/PS_20174392719_1491204439457_log.csv")] if p.exists()), None)
if RAW_CSV is None and IN_COLAB:     # extract from the Kaggle ZIP in My Drive (same file the Spark notebook uses)
    for zp in DRIVE.glob("*.zip"):
        with zipfile.ZipFile(zp) as z:
            m = [n for n in z.namelist() if n.endswith("PS_20174392719_1491204439457_log.csv")]
            if m:
                Path("/content/work/raw").mkdir(parents=True, exist_ok=True); z.extract(m[0], "/content/work/raw")
                RAW_CSV = Path("/content/work/raw") / m[0]; break
assert RAW_CSV is not None, "PaySim CSV not found: see 05_Documentation_and_Demo/README.md, step 1"
df = pd.read_csv(RAW_CSV)
print(f"Loaded {RAW_CSV.name}: {os.path.getsize(RAW_CSV):,} bytes in {time.time()-t0:.0f}s")
print("Shape:", df.shape)
assert df.shape == (6_362_620, 11), "unexpected dataset shape"
print("\nData types:"); print(df.dtypes.to_string())""")
P(r"""print("Random records (random_state=7):")
display(df.sample(6, random_state=7))
print("Column statistics:")
display(df.describe().T.round(2))
print("Unique values per column:")
display(df.nunique().to_frame("unique_values").T)""")
P(r"""tgt = df["isFraud"].value_counts().rename_axis("isFraud").to_frame("transactions")
tgt["share_%"] = (100 * tgt.transactions / len(df)).round(4)
display(tgt)
by_type = df.groupby("type").agg(transactions=("isFraud", "size"), fraud=("isFraud", "sum"))
by_type["fraud_rate_%"] = (100 * by_type.fraud / by_type.transactions).round(4)
display(by_type.sort_values("transactions", ascending=False))
fig, ax = plt.subplots(1, 2, figsize=(13, 3.8))
ax[0].bar(["Legitimate", "Fraud"], tgt.transactions.values, color=[BLUE, ORANGE]); ax[0].set_yscale("log")
ax[0].set_title("Target distribution (log scale)")
for i, v in enumerate(tgt.transactions.values): ax[0].text(i, v, f"{v:,}", ha="center", va="bottom")
b = by_type.sort_values("transactions")
ax[1].barh(b.index, b.transactions, color=BLUE); ax[1].set_title("Transactions by type (fraud count in label)")
for i, (n_, f_) in enumerate(zip(b.transactions, b.fraud)): ax[1].text(n_, i, f"  {n_:,} | fraud {f_:,}", va="center", fontsize=9)
ax[1].set_xlim(0, b.transactions.max() * 1.45)
savefig(fig, "01_target_and_types.png")""")
P(r"""ids = pd.DataFrame({
    "column": ["nameOrig", "nameDest", "isFlaggedFraud", "step", "balances (4 columns)"],
    "unique / note": [f"{df.nameOrig.nunique():,} unique of {len(df):,} ({100*df.nameOrig.nunique()/len(df):.2f}%)",
                      f"{df.nameDest.nunique():,} unique (destinations repeat)",
                      f"{int(df.isFlaggedFraud.sum())} flagged; all are fraud",
                      "1–743 (simulated hours)", "affected by fraud cancellation per dataset authors"],
    "risk": ["ID: near-unique, would let a model memorise accounts", "ID", "output of the simulator's fraud rule → target leakage",
             "calendar of the simulation", "possible shortcut/leakage (fraud balances behave differently)"],
    "decision": ["NOT a feature; only used for the deterministic split key", "NOT a feature; used only to compute PAST destination history",
                 "excluded", "not used directly; only hour-of-day and step differences", "kept as features, but quantified by an ablation in §06"]})
display(ids)
print(pd.crosstab(df.isFlaggedFraud, df.isFraud, margins=True))""")
M(r"""**Data understanding summary**
* **Source and collection:** *Synthetic Financial Datasets For Fraud Detection* (Kaggle `ealaxi/paysim1`), generated by the **PaySim** agent-based simulator. PaySim was calibrated on aggregated logs from one month of a real mobile-money service in an African country (Lopez-Rojas, Elmir & Axelsson, EMSS 2016). Fraud agents take over accounts and empty them (TRANSFER → CASH_OUT).
* **License:** stated on the Kaggle dataset page; check it before redistributing. The CSV is not redistributed with this project; it is downloaded from Kaggle.
* **Limitations:** the data is **synthetic**, so patterns are cleaner than in reality. The authors note that fraud transactions are cancelled, which affects their balance columns. There is no real customer, device, location or timestamp information, only 743 hourly steps. Origin accounts almost never repeat, so **origin-level sequences cannot be built**; destination accounts do repeat, so **destination-level sequence features are possible**.
* **Shape:** 6,362,620 × 11; target `isFraud` = 8,213 positives (0.129 %). Fraud appears only in **TRANSFER** and **CASH_OUT**.""")

# ------------------------------------------------------------------ 02
M(r"""---
# 02 · Data Cleaning
Checks: missing values, duplicates, invalid values, inconsistent types, misleading labels and outliers, with **before/after evidence**. Cleaning decisions are documented. Nothing is removed without a reason.""")
P(r"""quality = {}
quality["rows"] = len(df)
quality["missing_values"] = int(df.isna().sum().sum())
quality["exact_duplicate_rows"] = int(df.duplicated().sum())
quality["duplicate_rows_ignoring_ids"] = int(df.drop(columns=["nameOrig", "nameDest"]).duplicated().sum())
num_cols = ["amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest"]
quality["negative_values"] = int((df[num_cols] < 0).sum().sum())
quality["zero_amount_rows"] = int((df.amount == 0).sum())
quality["zero_amount_rows_that_are_fraud"] = int(df.loc[df.amount == 0, "isFraud"].sum())
quality["unknown_types"] = int((~df.type.isin(FE.ALL_TYPES)).sum())
quality["step_out_of_range"] = int((~df.step.between(1, 743)).sum())
quality["label_not_0_1"] = int((~df.isFraud.isin([0, 1])).sum())
err = (df.newbalanceOrig + df.amount - df.oldbalanceOrg).abs() > 0.01
quality["rows_with_origin_balance_inconsistency"] = int(err.sum())
quality["merchant_destinations_with_zero_balances"] = int(((df.nameDest.str[0] == "M") & (df.oldbalanceDest == 0) & (df.newbalanceDest == 0)).sum())
display(pd.Series(quality).to_frame("value"))
print("Type check:", {c: str(t) for c, t in df.dtypes.items()})""")
M(r"""**Cleaning decisions**
| Check | Finding | Decision and justification |
|---|---|---|
| Missing values | 0 | Nothing to impute in the raw data. The model pipeline still contains a **median imputer fitted on training data** so the app can handle missing optional inputs safely |
| Exact duplicates | 0 | nothing removed |
| Duplicates ignoring IDs | a handful of identical value combinations | **kept**: different accounts made genuinely separate transactions |
| Negative values / unknown types / step range / labels | 0 | valid |
| Zero amounts | 16 rows, **all fraud** | **kept**: real (simulated) fraud records, flagged in the error analysis |
| Origin balance inconsistent with amount | ~80 % of rows | **not "corrected"**: this is simulator behaviour and is informative, so it becomes the feature `error_balance_orig` |
| Merchant (M) destinations with 0 balances | all PAYMENT rows | PaySim has no merchant balance data. Out of model scope (PAYMENT never fraud) |
| Misleading label `isFlaggedFraud` | a rule flag, not a label | excluded from features (leakage) |""")
P(r"""# Outlier detection on amount: IQR rule and Z-score, overall and per type
def outlier_table(frame):
    rows = []
    for t, g in [("ALL", frame)] + list(frame.groupby("type")):
        a = g.amount; q1, q3 = a.quantile([.25, .75]); iqr = q3 - q1
        iqr_out = (a > q3 + 1.5 * iqr) | (a < q1 - 1.5 * iqr)
        z_out = ((a - a.mean()) / a.std()).abs() > 3
        la = np.log1p(a); zl_out = ((la - la.mean()) / la.std()).abs() > 3
        rows.append({"type": t, "rows": len(g), "IQR_outliers": int(iqr_out.sum()), "IQR_outlier_%": round(100 * iqr_out.mean(), 2),
                     "Z>3_outliers": int(z_out.sum()), "Z>3_on_log_amount": int(zl_out.sum()),
                     "fraud_rate_in_IQR_outliers_%": round(100 * g.isFraud[iqr_out].mean(), 3) if iqr_out.any() else 0,
                     "fraud_rate_elsewhere_%": round(100 * g.isFraud[~iqr_out].mean(), 3),
                     "skew_raw": round(a.skew(), 1), "skew_log": round(la.skew(), 2)})
    return pd.DataFrame(rows)
otab = savetab(outlier_table(df), "02_outliers_amount.csv"); display(otab)
fig, ax = plt.subplots(1, 2, figsize=(14, 4))
order = ["CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER"]
samp = df.sample(400_000, random_state=SEED)
ax[0].boxplot([samp.loc[samp.type == t, "amount"] for t in order], showfliers=True, flierprops={"markersize": 1.5, "alpha": .3})
ax[0].set_xticks(range(1, 6), order); ax[0].set_title("BEFORE: raw amount (extreme right skew)"); ax[0].set_ylabel("amount")
ax[1].boxplot([np.log1p(samp.loc[samp.type == t, "amount"]) for t in order], showfliers=True, flierprops={"markersize": 1.5, "alpha": .3})
ax[1].set_xticks(range(1, 6), order); ax[1].set_title("AFTER: log(1 + amount)"); ax[1].set_ylabel("log(1+amount)")
savefig(fig, "02_outliers_before_after.png")""")
M(r"""**Outlier decision:** amount is extremely right-skewed (skew ≈ 30). The IQR rule flags millions of rows as "outliers", and **fraud is several times more frequent among them** (table above). These are not errors; they are the signal. **They are kept.** Instead of capping, the pipeline (a) uses tree models, which are insensitive to monotone scale, (b) applies a **signed-log transform + standardisation for Logistic Regression only**, and (c) adds the learned **amount-anomaly z-score** (log amount relative to its type). The before/after boxplots show the log transform making the distributions comparable without deleting anything.

**Before/after evidence:** before cleaning there were 6,362,620 rows, 0 missing, 0 duplicates. After cleaning the counts are the same, because no row needed removal. Leakage columns are marked for exclusion, and the modelling scope is TRANSFER + CASH_OUT (justified in 03/04).""")

# ------------------------------------------------------------------ 03
M(r"""---
# 03 · Exploratory Data Analysis
To avoid letting test data influence design choices, **EDA is computed on the training split only** (account-based split defined in §04; it is reused here). Exception: the dataset-level counts of transaction types in §01. Features are built with the shared module first, so the EDA also covers the engineered features.""")
P(r"""t0 = time.time()
HIST_PARQUET = PROC / "dest_step_history.parquet"     # written by the Spark notebook (01_Big_Data_Project, Section 11c)
H = None
if HIST_PARQUET.exists():
    try:
        H = pd.read_parquet(HIST_PARQUET)
        print(f"Destination history loaded from the SPARK export ({len(H):,} (nameDest, step) rows)")
        # consistency check: Spark table == shared pandas implementation, on 2,000 random destinations
        dests = pd.Series(df.nameDest.unique()).sample(2000, random_state=SEED)
        sub = df[df.nameDest.isin(dests)]
        ref = FE.destination_step_history(sub).merge(H, on=["nameDest", "step"], suffixes=("", "_spark"))
        ok = all(np.allclose(ref[c].fillna(-1), ref[c + "_spark"].fillna(-1)) for c in FE.HISTORY_COLUMNS)
        print("✅ Spark and pandas feature definitions agree" if ok else "❌ Spark/pandas mismatch: using pandas")
        if not ok: H = None
    except Exception as e:
        print("Spark export not readable here (", e, "), computing with pandas"); H = None
if H is None:
    H = FE.destination_step_history(df)
    print(f"Destination history computed with the shared pandas implementation ({len(H):,} (nameDest, step) rows)")
df["row_id"] = np.arange(len(df))                  # stable reference used for transaction IDs in the app
scope = df[df.type.isin(FE.SCOPE_TYPES)].copy()
X_all = FE.build_features(scope, FE.attach_history(scope, H))
y_all = scope.isFraud.values
split = FE.split_label(FE.split_digit(scope.nameOrig)).values
print(f"Modelling scope (TRANSFER + CASH_OUT): {len(scope):,} rows, {int(y_all.sum()):,} fraud | features: {X_all.shape[1]} | {time.time()-t0:.0f}s")
tr = split == "train"
E = X_all[tr].assign(isFraud=y_all[tr], type=scope.type.values[tr], step=scope.step.values[tr])
print(f"EDA uses the training split: {len(E):,} rows, {int(E.isFraud.sum()):,} fraud")""")
M(r"""## 03.A Univariate analysis""")
P(r"""fig, ax = plt.subplots(1, 3, figsize=(17, 4))
la = np.log10(E.amount + 1)
for cls, col, lab in [(0, BLUE, "Legitimate"), (1, ORANGE, "Fraud")]:
    ax[0].hist(la[E.isFraud == cls], bins=60, density=True, alpha=.55, color=col, label=lab)
ax[0].set_title("Amount distribution (density, log10)"); ax[0].set_xlabel("log10(1 + amount)"); ax[0].legend()
for cls, col, lab in [(0, BLUE, "Legitimate"), (1, ORANGE, "Fraud")]:
    ax[1].hist(np.log10(E.oldbalanceOrg[E.isFraud == cls] + 1), bins=60, density=True, alpha=.55, color=col, label=lab)
ax[1].set_title("Origin balance before (density, log10)"); ax[1].set_xlabel("log10(1 + oldbalanceOrg)"); ax[1].legend()
c = E.type.value_counts()
ax[2].bar(c.index, c.values, color=BLUE); ax[2].set_title("Count plot: transaction type (train scope)")
for i, v in enumerate(c.values): ax[2].text(i, v, f"{v:,}", ha="center", va="bottom")
savefig(fig, "03A_univariate.png")
sk = pd.DataFrame({c_: {"skewness": E[c_].skew(), "kurtosis": E[c_].kurt(), "skew_after_log": np.log1p(E[c_].clip(lower=0)).skew()}
                   for c_ in ["amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest", "dest_prior_txn_count"]}).T.round(2)
display(sk)""")
M(r"""**Reading:** amounts and balances are heavily skewed (very large skewness and kurtosis), and the log transform makes them close to symmetric, which is why the linear model gets a signed-log transform. Fraud amounts sit higher than legitimate ones. Fraud origin balances concentrate where the balance roughly equals the amount (next section). TRANSFER is the rarer type in scope (about 19 %) but holds half of the fraud.""")
M(r"""## 03.B Bivariate analysis""")
P(r"""cols_c = ["amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest", "orig_balance_diff",
          "error_balance_orig", "amount_to_orig_balance", "dest_prior_txn_count", "dest_steps_since_last", "hour_of_day", "isFraud"]
sE = E.sample(300_000, random_state=SEED)
corr = sE[cols_c].corr(method="spearman")
fig, ax = plt.subplots(1, 2, figsize=(17, 6.5), gridspec_kw={"width_ratios": [1.15, 1]})
from matplotlib.colors import LinearSegmentedColormap
im = ax[0].imshow(corr.values, cmap=LinearSegmentedColormap.from_list("d", ["#1757ac", "#efefef", "#c2282a"]), vmin=-1, vmax=1)
ax[0].set_xticks(range(len(cols_c)), cols_c, rotation=60, ha="right", fontsize=8); ax[0].set_yticks(range(len(cols_c)), cols_c, fontsize=8)
for i in range(len(cols_c)):
    for j in range(len(cols_c)):
        ax[0].text(j, i, f"{corr.values[i, j]:.2f}", ha="center", va="center", fontsize=6.5)
ax[0].grid(False); ax[0].set_title("Spearman correlation (rank-based: robust to skew)")
pts = pd.concat([sE[sE.isFraud == 0].sample(15_000, random_state=1), E[E.isFraud == 1]])
for cls, col, lab in [(0, BLUE, "Legitimate (sample)"), (1, ORANGE, "Fraud (all train)")]:
    d = pts[pts.isFraud == cls]
    ax[1].scatter(d.oldbalanceOrg + 1, d.amount + 1, s=5, alpha=.35, color=col, label=lab, edgecolors="none")
ax[1].set_xscale("log"); ax[1].set_yscale("log"); ax[1].plot([1, 1e8], [1, 1e8], "--", color=GREY, lw=1)
ax[1].set_xlabel("oldbalanceOrg + 1"); ax[1].set_ylabel("amount + 1"); ax[1].legend(markerscale=3)
ax[1].set_title("Scatter: amount vs origin balance")
savefig(fig, "03B_correlation_scatter.png")""")
P(r"""fig, ax = plt.subplots(1, 4, figsize=(18, 3.8))
def rate(series, name, a, xlabel, color=ORANGE):
    r_ = E.groupby(series).isFraud.mean() * 100
    a.bar(r_.index.astype(str), r_.values, color=color); a.set_title(name); a.set_ylabel("fraud rate %"); a.set_xlabel(xlabel)
rate(E.dest_is_new, "Fraud rate: destination new?", ax[0], "dest_is_new (1 = first contact)")
rate(E.orig_emptied, "Fraud rate: origin emptied?", ax[1], "orig_emptied")
rate(E.hour_of_day, "Fraud rate by hour of day", ax[2], "hour_of_day")
bins = pd.cut(E.dest_steps_since_last, [-1, 0, 1, 6, 24, 168, 742, 1e5], labels=["0", "1", "2-6", "7-24", "25-168", "169-742", "never"])
rate(bins, "Fraud rate by steps since destination's last inflow", ax[3], "steps")
savefig(fig, "03B_feature_vs_target.png")
grp = E.groupby("isFraud")[["amount", "oldbalanceOrg", "orig_emptied", "dest_zero_both", "dest_is_new", "dest_prior_txn_count",
                            "amount_to_orig_balance", "error_balance_orig"]].agg(["mean", "median"]).T.round(3)
grp.columns = ["Legitimate", "Fraud"]; display(grp)""")
M(r"""**Reading:**
* **Correlation:** `orig_balance_diff` and `oldbalanceOrg` correlate most with fraud. Old and new destination balances are almost perfectly correlated (redundant pairs, see VIF next).
* **Scatter:** fraud lies on the **diagonal amount = origin balance**: the account is emptied.
* **Feature vs target:** first-contact destinations, emptied origins and night hours all have far higher fraud rates. Destinations never seen before are the riskiest *sequence* signal.
* **GroupBy:** fraud's median `amount_to_orig_balance` is about 1 (whole balance moved). Its `error_balance_orig` is about 0, while legitimate rows usually show an inconsistency.""")
M(r"""## 03.C Multivariate & quality checks""")
P(r"""vif_cols = ["amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest", "orig_balance_diff",
            "dest_balance_diff", "error_balance_orig", "error_balance_dest", "dest_prior_txn_count", "dest_prior_amount_mean"]
V = E[vif_cols].sample(200_000, random_state=SEED).astype(float)
V = (V - V.mean()) / V.std()
def vif(frame):
    out = {}
    for c_ in frame.columns:
        Xo = np.c_[np.ones(len(frame)), frame.drop(columns=c_).values]
        beta, *_ = np.linalg.lstsq(Xo, frame[c_].values, rcond=None)
        r2 = 1 - ((frame[c_].values - Xo @ beta) ** 2).sum() / ((frame[c_].values - frame[c_].mean()) ** 2).sum()
        out[c_] = np.inf if r2 >= 1 - 1e-12 else 1 / (1 - r2)
    return pd.Series(out).sort_values(ascending=False)
vif_tab = vif(V).round(1).to_frame("VIF"); display(vif_tab)
checks = pd.DataFrame({
    "pattern / combination": ["amount > origin balance before, yet origin ends at 0", "origin balance unchanged although amount > 0",
                              "destination balance unchanged (customer dest.) although amount > 0", "amount = 0",
                              "amount exactly 10,000,000 (simulator cap)", "DEBIT share of all transactions (rare category)"],
    "rows (train scope)": [int(((E.amount > E.oldbalanceOrg) & (E.newbalanceOrig == 0)).sum()),
                           int(((E.oldbalanceOrg == E.newbalanceOrig) & (E.amount > 0)).sum()),
                           int((E.dest_zero_both == 1).sum()), int((E.amount == 0).sum()), int((E.amount == 1e7).sum()),
                           f"{100 * (df.type == 'DEBIT').mean():.2f} % (0 fraud)"],
    "fraud rate %": [round(100 * E.isFraud[(E.amount > E.oldbalanceOrg) & (E.newbalanceOrig == 0)].mean(), 3),
                     round(100 * E.isFraud[(E.oldbalanceOrg == E.newbalanceOrig) & (E.amount > 0)].mean(), 3),
                     round(100 * E.isFraud[E.dest_zero_both == 1].mean(), 3),
                     round(100 * E.isFraud[E.amount == 0].mean(), 1) if (E.amount == 0).any() else "-",
                     round(100 * E.isFraud[E.amount == 1e7].mean(), 1), "-"]})
display(checks)
from sklearn.decomposition import PCA
pc_s = E.sample(60_000, random_state=SEED); pc_s = pd.concat([pc_s[pc_s.isFraud == 0], E[E.isFraud == 1].sample(1500, random_state=SEED)])
Z = np.sign(pc_s[vif_cols]) * np.log1p(pc_s[vif_cols].abs()); Z = (Z - Z.mean()) / Z.std()
pcs = PCA(2, random_state=SEED).fit_transform(Z.fillna(0))
fig, ax = plt.subplots(figsize=(7, 5))
for cls, col, lab in [(0, BLUE, "Legitimate"), (1, ORANGE, "Fraud")]:
    m_ = pc_s.isFraud.values == cls; ax.scatter(pcs[m_, 0], pcs[m_, 1], s=4, alpha=.35, color=col, label=lab, edgecolors="none")
ax.set_title("PCA of (signed-log, standardised) numeric features"); ax.set_xlabel("PC1"); ax.set_ylabel("PC2"); ax.legend(markerscale=3)
savefig(fig, "03C_pca.png")""")
M(r"""**Reading:** VIF confirms strong **multicollinearity** among balances and their differences (they are linear combinations of each other, so the VIF is infinite or very large). This matters for **Logistic Regression** coefficients (unstable, uninterpretable individually), not for tree models. We keep the variables because the trees use them, and the linear model is regularised. Unusual combinations (an emptied origin with amount > balance; a customer destination whose balance does not move) carry high fraud rates, and they are captured by `orig_emptied` / `dest_zero_both`. **DEBIT is a rare category (0.65 %)**, and CASH_IN/DEBIT/PAYMENT have **zero fraud**, so a model trained on them could not generalise. This is why the scope is TRANSFER + CASH_OUT. In the PCA, fraud forms a distinct region, which is consistent with the very high separability reported later.""")
M(r"""## 03.D Insights & reporting: evidence-based findings""")
P(r"""F1_ = 100 * E.groupby("dest_is_new").isFraud.mean()
share_new = 100 * E.loc[E.isFraud == 1, "dest_is_new"].mean(); share_new_l = 100 * E.loc[E.isFraud == 0, "dest_is_new"].mean()
whole = (E.amount == E.oldbalanceOrg) & (E.amount > 0)
night = E.hour_of_day.between(1, 6)
findings = pd.DataFrame([
  ("F1 Fraudsters drain the account", f"{100*E.isFraud[whole].mean():.1f}% of transactions moving exactly the whole origin balance are fraud; they cover {100*whole[E.isFraud==1].mean():.1f}% of training fraud",
   "03B scatter, GroupBy", "features amount_to_orig_balance, orig_emptied; risk: may be a simulator artifact → ablation in §06"),
  ("F2 First-contact destinations are risky (sequence anomaly)", f"{share_new:.1f}% of frauds go to a destination never seen before vs {share_new_l:.1f}% of legitimate transactions; fraud rate {F1_.get(1, 0):.2f}% vs {F1_.get(0, 0):.3f}%",
   "03B feature-vs-target", "new features dest_is_new, dest_steps_since_last, dest_prior_txn_count"),
  ("F3 Night-time is anomalous", f"fraud rate at hours 1–6 = {100*E.isFraud[night].mean():.2f}% vs {100*E.isFraud[~night].mean():.3f}% otherwise",
   "03B hour plot", "feature hour_of_day; risk: depends on simulator's activity profile"),
  ("F4 Balance inconsistencies separate the classes", f"{100*(E.loc[E.isFraud==0,'error_balance_orig'].abs()>0.01).mean():.1f}% of legitimate vs {100*(E.loc[E.isFraud==1,'error_balance_orig'].abs()>0.01).mean():.1f}% of fraud show an origin balance inconsistency",
   "03B GroupBy, 02 cleaning", "feature error_balance_orig; risk: documented PaySim quirk"),
  ("F5 Amount anomalies matter but overlap", f"median fraud amount {E.amount[E.isFraud==1].median():,.0f} vs legitimate {E.amount[E.isFraud==0].median():,.0f}; heavy overlap in 03A",
   "03A histogram", "learned amount_type_zscore; amount alone is insufficient")],
  columns=["finding", "evidence (training split)", "figure / analysis", "relation to features & risks"])
savetab(findings, "03D_findings.csv"); display(findings)""")
