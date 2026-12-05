"""Cells for sections 4-8."""
from nb_part1 import CELLS, M, P  # noqa: F401

# ------------------------------------------------------------------ SECTION 4
M(r"""---
# 4. PySpark Data Processing
**What this section does:** demonstrates the core Big Data concepts on the real 6.36M rows: **transformations vs actions**, **lazy evaluation**, the **Catalyst query plan**, **partitioning**, **filtering**, **groupBy aggregation** and **caching**.

**Why it is necessary:** these concepts explain *why* Spark scales. Work is split into partitions processed in parallel, and nothing is computed until a result is needed, so Spark can optimise the whole chain first.

**Expected output:** the transformation finishes in milliseconds (nothing is computed yet), the action takes seconds (all rows are scanned), there is a physical plan, and there is an aggregation table showing TRANSFER with the largest average amount (about 910K).""")
P(r"""with timed("4 PySpark Data Processing"):
    # TRANSFORMATIONS: only build a plan, no data is touched
    t = time.time()
    big_transfers = (raw.filter((F.col("type") == "TRANSFER") & (F.col("amount") > 200_000))
                        .select("step", "amount", "isFraud"))
    print(f"Transformation defined in {1000*(time.time()-t):.1f} ms (lazy: nothing computed yet)")

    # ACTION: triggers distributed execution over all partitions
    t = time.time()
    n_big = big_transfers.count()
    print(f"Action count() = {n_big:,} rows in {time.time()-t:.1f} s (all 6.36M rows scanned in parallel)")

    print("\nPhysical plan chosen by the Catalyst optimizer (note the pushed-down filter):")
    big_transfers.explain()

    print("Partitions of the raw DataFrame :", raw.rdd.getNumPartitions())
    print("Rows per partition             :", raw.rdd.glom().map(len).collect())

    print("\ngroupBy aggregation (DataFrame API):")
    (raw.groupBy("type")
        .agg(F.count("*").alias("transactions"), F.round(F.avg("amount"), 2).alias("avg_amount"),
             F.round(F.sum("amount") / 1e9, 2).alias("total_amount_billions"), F.sum("isFraud").alias("fraud"))
        .orderBy(F.desc("avg_amount")).show())""")
M(r"""**Explaining the actual output:**
* Defining `big_transfers` takes **milliseconds**: Spark only recorded the steps (*lazy evaluation*). `count()` is an **action**, so Spark scans all rows, which takes a few seconds and runs one task per partition.
* In the physical plan, the `type = TRANSFER AND amount > 200000` condition is applied while scanning (**predicate pushdown**), and only 3 columns travel further (**column pruning**).
* Rows per partition shows how the 493 MB file is split into about 4 chunks of roughly 1.6M rows. Each chunk is processed by a separate task, so on a cluster each could run on a different machine.
* The aggregation confirms TRANSFER has by far the largest average amount, about 910K vs about 13K for PAYMENT.""")

# ------------------------------------------------------------------ SECTION 5
M(r"""---
# 5. Data Cleaning
**What this section does:** applies documented cleaning rules, each counted and logged; adds 14 derived analytical columns; and saves the result as **Parquet partitioned by transaction type**, on local disk and on Google Drive.

**Why it is necessary:** analysis and models need consistent, enriched data. Parquet is a columnar, compressed format, so later queries read only the columns they need, and partitioning by `type` lets queries on TRANSFER/CASH_OUT skip the other folders (*partition pruning*).

**Cleaning rules:** (1) drop rows missing step/type/amount/isFraud; (2) fill missing balances with 0 and flag them; (3) drop exact duplicates; (4) drop unknown types and negative amounts. **Every count is logged, so no row disappears silently.**

**Expected output:** all cleaning counts are 0, 6,362,620 rows are written, and the derived columns are listed. In `DEMO_MODE`, or when the Parquet already exists on Drive, the saved data is reused.""")
P(r"""BALANCES = ["oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest"]
AMOUNT_BUCKETS = [("1. < 1K", 0, 1e3), ("2. 1K-10K", 1e3, 1e4), ("3. 10K-100K", 1e4, 1e5),
                  ("4. 100K-1M", 1e5, 1e6), ("5. 1M-10M", 1e6, 1e7), ("6. >= 10M", 1e7, None)]
TRANSACTION_TYPES = ["CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER"]
FRAUD_PRONE_TYPES = ["TRANSFER", "CASH_OUT"]

def clean_transactions(df):
    log = {"rows_before": df.count()}
    df = df.dropna(subset=["step", "type", "amount", "isFraud"])
    log["dropped_missing_key"] = log["rows_before"] - df.count()
    any_null = F.lit(False)
    for c in BALANCES:
        any_null = any_null | F.col(c).isNull()
    df = df.withColumn("balance_imputed", any_null.cast("int")).fillna(0.0, subset=BALANCES).fillna(0, subset=["isFlaggedFraud"])
    log["rows_with_imputed_balance"] = df.agg(F.sum("balance_imputed")).first()[0] or 0
    n1 = df.count(); df = df.dropDuplicates(); n2 = df.count()
    log["dropped_duplicates"] = n1 - n2
    df = df.filter(F.col("type").isin(TRANSACTION_TYPES) & (F.col("amount") >= 0))
    log["rows_after"] = df.count()
    log["dropped_invalid_type_or_amount"] = n2 - log["rows_after"]
    return df, log

def amount_bucket_expr():
    e = None
    for label, lo, hi in AMOUNT_BUCKETS:
        cond = (F.col("amount") >= lo) if hi is None else ((F.col("amount") >= lo) & (F.col("amount") < hi))
        e = F.when(cond, label) if e is None else e.when(cond, label)
    return e

def add_derived_columns(df):
    return (df
        .withColumn("day", (F.floor((F.col("step") - 1) / 24) + 1).cast("int"))
        .withColumn("hour_of_day", F.pmod(F.col("step") - 1, F.lit(24)).cast("int"))
        .withColumn("dest_type", F.substring("nameDest", 1, 1))
        .withColumn("orig_balance_diff", F.col("oldbalanceOrg") - F.col("newbalanceOrig"))
        .withColumn("dest_balance_diff", F.col("newbalanceDest") - F.col("oldbalanceDest"))
        .withColumn("error_balance_orig", F.col("newbalanceOrig") + F.col("amount") - F.col("oldbalanceOrg"))
        .withColumn("error_balance_dest", F.col("oldbalanceDest") + F.col("amount") - F.col("newbalanceDest"))
        .withColumn("orig_emptied", ((F.col("oldbalanceOrg") > 0) & (F.col("newbalanceOrig") == 0)).cast("int"))
        .withColumn("dest_zero_both", ((F.col("oldbalanceDest") == 0) & (F.col("newbalanceDest") == 0) & (F.col("amount") > 0)).cast("int"))
        .withColumn("orig_error_flag", (F.abs(F.col("error_balance_orig")) > 0.01).cast("int"))
        .withColumn("dest_error_flag", (F.abs(F.col("error_balance_dest")) > 0.01).cast("int"))
        .withColumn("is_large_amount", (F.col("amount") > 200_000).cast("int"))
        .withColumn("amount_bucket", amount_bucket_expr()))
print("Cleaning and feature functions defined.")""")
P(r"""PARQUET_LOCAL, PARQUET_DRIVE = L_("transactions_clean.parquet"), P_("data", "processed", "transactions_clean.parquet")
CLEAN_LOG_PATH = P_("reports", "cleaning_log.json")

with timed("5 Data Cleaning"):
    if done(PARQUET_DRIVE) and done(CLEAN_LOG_PATH) and (DEMO_MODE or not FORCE_RERUN):
        print("Saved Parquet found on Drive: reusing it (set FORCE_RERUN=True to rebuild).")
        copy_from_drive(PARQUET_DRIVE, PARQUET_LOCAL)
        clean_log = json.load(open(CLEAN_LOG_PATH))
    else:
        check(not DEMO_MODE, "DEMO_MODE needs a previous full run (no saved Parquet found)")
        clean, clean_log = clean_transactions(raw)
        enriched = add_derived_columns(clean)
        (enriched.repartition("type").write.mode("overwrite")
                 .partitionBy("type").parquet(PARQUET_LOCAL))
        print("Parquet written locally, copying to Drive ...")
        copy_to_drive(PARQUET_LOCAL, PARQUET_DRIVE)
        json.dump(clean_log, open(CLEAN_LOG_PATH, "w"), indent=2)
    print("Cleaning log:", json.dumps(clean_log, indent=1))
    df = spark.read.parquet(PARQUET_LOCAL)
    n_clean = df.count()
    fact("rows_after_cleaning", n_clean); fact("rows_discarded", EXPECTED_ROWS - n_clean)
    check(n_clean == EXPECTED_ROWS, f"Clean Parquet holds {n_clean:,} rows: no row discarded")
    print("Columns:", df.columns)
    print("Parquet folders (one per type):", sorted(os.listdir(PARQUET_LOCAL)))
    df.select("step", "day", "hour_of_day", "type", "amount", "orig_balance_diff", "error_balance_orig",
              "orig_emptied", "dest_zero_both", "amount_bucket", "isFraud").show(5)
raw.unpersist()""")
M(r"""**Explaining the actual output:**
* The cleaning log shows **0** dropped rows for every rule. Balance inconsistencies are **not** "fixed": in PaySim they are simulator behaviour, and they become features (`error_balance_orig/dest`).
* **Derived columns:** `day` and `hour_of_day` come from `step`; the `*_balance_diff` columns hold the money that actually moved; the `error_balance_*` columns hold the part of the amount not explained by the balances; `orig_emptied` and `dest_zero_both` are behaviour flags; `amount_bucket` is for slicing.
* The Parquet folder contains `type=CASH_IN/ … type=TRANSFER/`, Spark's partitioned layout. It is saved on Drive, so a disconnect never forces this step to run again.""")

# ------------------------------------------------------------------ SECTION 6
M(r"""---
# 6. Spark SQL Analysis
**What this section does:** registers the cleaned data as the SQL view `transactions` and runs **12 Spark SQL queries**: KPIs, fraud by type (with a window function), trends by step/hour/day, amount buckets, 7 suspicious-pattern rules, the built-in flag vs actual fraud, amount statistics, destination type, and **two joins** (a destination-account aggregate joined back, and a broadcast join with a per-type benchmark). Every result is saved to Drive.

**Why it is necessary:** SQL is how analysts and BI tools query big data. Spark SQL runs the same distributed engine as the DataFrame API.

**Expected output (key values):** total 6,362,620 · fraud 8,213 · fraud rate 0.129082 % · total amount about 1.144 trillion · TRANSFER fraud rate 0.7688 %, CASH_OUT 0.1840 %, other types 0 · rule P1 "amount = oldbalanceOrg" → 8,018 rows, 100 % fraud · isFlaggedFraud catches only 16 frauds.""")
P(r'''SUSPICIOUS_PATTERNS = [
    ("P1 Whole origin balance moved (amount = oldbalanceOrg > 0)", "amount = oldbalanceOrg AND amount > 0"),
    ("P2 Origin account emptied (old > 0, new = 0)", "orig_emptied = 1"),
    ("P3 Customer destination shows no balance change", "dest_zero_both = 1 AND dest_type = 'C'"),
    ("P4 Origin balance error (|error| > 0.01)", "orig_error_flag = 1"),
    ("P5 TRANSFER above 200K", "type = 'TRANSFER' AND amount > 200000"),
    ("P6 Amount at simulator cap (= 10,000,000)", "amount = 10000000"),
    ("P7 P1 AND P3 combined", "amount = oldbalanceOrg AND amount > 0 AND dest_zero_both = 1 AND dest_type = 'C'")]

QUERIES = {
 "q01_overall_kpis": """SELECT COUNT(*) AS total_transactions, SUM(amount) AS total_amount, AVG(amount) AS avg_amount,
        SUM(isFraud) AS fraud_transactions, COUNT(*) - SUM(isFraud) AS legit_transactions,
        100.0 * SUM(isFraud) / COUNT(*) AS fraud_rate_pct,
        SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END) AS fraud_amount,
        SUM(isFlaggedFraud) AS flagged_transactions FROM transactions""",
 "q02_by_type": """SELECT type, COUNT(*) AS txn_count, SUM(amount) AS total_amount, AVG(amount) AS avg_amount,
        SUM(isFraud) AS fraud_count, 100.0 * SUM(isFraud) / COUNT(*) AS fraud_rate_pct,
        SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END) AS fraud_amount,
        100.0 * SUM(isFraud) / NULLIF(SUM(SUM(isFraud)) OVER (), 0) AS share_of_all_fraud_pct
        FROM transactions GROUP BY type ORDER BY txn_count DESC""",
 "q03_by_step": """SELECT step, MIN(day) AS day, MIN(hour_of_day) AS hour_of_day, COUNT(*) AS txn_count,
        SUM(amount) AS total_amount, SUM(isFraud) AS fraud_count,
        SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END) AS fraud_amount,
        100.0 * SUM(isFraud) / COUNT(*) AS fraud_rate_pct FROM transactions GROUP BY step ORDER BY step""",
 "q04_by_hour": """SELECT hour_of_day, COUNT(*) AS txn_count, SUM(isFraud) AS fraud_count,
        100.0 * SUM(isFraud) / COUNT(*) AS fraud_rate_pct FROM transactions GROUP BY hour_of_day ORDER BY hour_of_day""",
 "q05_by_day": """SELECT day, COUNT(*) AS txn_count, SUM(amount) AS total_amount, SUM(isFraud) AS fraud_count,
        100.0 * SUM(isFraud) / COUNT(*) AS fraud_rate_pct FROM transactions GROUP BY day ORDER BY day""",
 "q06_by_amount_bucket": """SELECT amount_bucket, COUNT(*) AS txn_count, SUM(isFraud) AS fraud_count,
        100.0 * SUM(isFraud) / COUNT(*) AS fraud_rate_pct FROM transactions GROUP BY amount_bucket ORDER BY amount_bucket""",
 "q08_flagged_vs_actual": """SELECT isFlaggedFraud, isFraud, COUNT(*) AS txn_count FROM transactions
        GROUP BY isFlaggedFraud, isFraud ORDER BY isFlaggedFraud, isFraud""",
 "q09_fraud_amount_stats": """SELECT isFraud, COUNT(*) AS txn_count, AVG(amount) AS avg_amount, MIN(amount) AS min_amount,
        MAX(amount) AS max_amount, percentile_approx(amount, 0.5, 10000) AS median_amount_approx
        FROM transactions WHERE type IN ('TRANSFER', 'CASH_OUT') GROUP BY isFraud ORDER BY isFraud""",
 "q10_dest_type": """SELECT dest_type, COUNT(*) AS txn_count, SUM(isFraud) AS fraud_count,
        100.0 * SUM(isFraud) / COUNT(*) AS fraud_rate_pct FROM transactions GROUP BY dest_type ORDER BY dest_type""",
 "q11_join_destination_concentration": """WITH dest AS (SELECT nameDest, COUNT(*) AS n_received, SUM(isFraud) AS fraud_received
                     FROM transactions GROUP BY nameDest)
        SELECT d.fraud_received, COUNT(DISTINCT d.nameDest) AS destination_accounts, SUM(t.isFraud) AS fraud_transactions
        FROM transactions t JOIN dest d ON t.nameDest = d.nameDest
        WHERE d.fraud_received > 0 GROUP BY d.fraud_received ORDER BY d.fraud_received""",
 "q12_join_type_benchmark": """WITH bench AS (SELECT type, AVG(amount) AS type_avg_amount FROM transactions GROUP BY type)
        SELECT /*+ BROADCAST(b) */ t.type,
               SUM(CASE WHEN t.amount > 10 * b.type_avg_amount THEN 1 ELSE 0 END) AS txn_over_10x_type_avg,
               SUM(CASE WHEN t.amount > 10 * b.type_avg_amount THEN t.isFraud ELSE 0 END) AS fraud_over_10x_type_avg,
               SUM(t.isFraud) AS fraud_total
        FROM transactions t JOIN bench b ON t.type = b.type GROUP BY t.type ORDER BY t.type""",
}
_parts = [f"""SELECT '{label}' AS pattern, SUM(CASE WHEN {cond} THEN 1 ELSE 0 END) AS matching_txns,
              SUM(CASE WHEN {cond} THEN isFraud ELSE 0 END) AS matching_fraud, SUM(isFraud) AS total_fraud
              FROM transactions""" for label, cond in SUSPICIOUS_PATTERNS]
QUERIES["q07_suspicious_patterns"] = f"""SELECT pattern, matching_txns, matching_fraud,
        100.0 * matching_fraud / NULLIF(matching_txns, 0) AS fraud_rate_pct,
        100.0 * matching_fraud / NULLIF(total_fraud, 0) AS fraud_coverage_pct
        FROM ({' UNION ALL '.join(_parts)}) x ORDER BY pattern"""

def write_single_csv(sdf, path, parquet_path=None):
    # Write a SMALL Spark result as ONE clean CSV (and optionally one Parquet file).
    # Doubles become DECIMAL(24,6) so Power BI never sees scientific notation like 1.0E7.
    # DECIMAL results of Spark SQL are normalised too (a zero DECIMAL(38,11) would otherwise print as "0E-11").
    for f_ in sdf.schema.fields:
        if isinstance(f_.dataType, (DoubleType, DecimalType)):
            sdf = sdf.withColumn(f_.name, F.round(F.col(f_.name), 6).cast(DecimalType(24, 6)))
    tmp = L_("tmp", "out_" + os.path.basename(path))
    sdf.coalesce(1).write.mode("overwrite").option("header", True).csv(tmp)
    copy_to_drive(glob.glob(os.path.join(tmp, "part-*.csv"))[0], path)
    shutil.rmtree(tmp, ignore_errors=True)
    if parquet_path:
        sdf.coalesce(1).write.mode("overwrite").parquet(tmp)
        copy_to_drive(glob.glob(os.path.join(tmp, "part-*.parquet"))[0], parquet_path)
        shutil.rmtree(tmp, ignore_errors=True)
print(len(QUERIES), "Spark SQL queries defined.")''')
P(r"""with timed("6 Spark SQL Analysis"):
    df = spark.read.parquet(PARQUET_LOCAL)
    df.cache()                                   # ~20 queries reuse this DataFrame
    df.createOrReplaceTempView("transactions")
    print("Cached rows:", f"{df.count():,}")
    SQL = {}
    for name in sorted(QUERIES):
        t = time.time()
        SQL[name] = spark.sql(QUERIES[name])
        write_single_csv(SQL[name], P_("reports", "spark_sql_results", f"{name}.csv"))
        print(f"\n=== {name}  ({time.time()-t:.1f}s)")
        SQL[name].show(10, truncate=False)
    with open(P_("reports", "spark_sql_results", "queries.sql"), "w") as fh:
        for name in sorted(QUERIES):
            fh.write(f"-- {name}\n{QUERIES[name].strip()};\n\n")
    k = SQL["q01_overall_kpis"].first()
    fact("total_amount", float(k["total_amount"])); fact("fraud_amount", float(k["fraud_amount"]))
    check(k["total_transactions"] == EXPECTED_ROWS and k["fraud_transactions"] == 8213,
          "Spark SQL KPIs: 6,362,620 transactions, 8,213 fraud")""")
M(r"""### 🎤 Live demo cell: ask Spark a new question
Useful during the presentation. The data is cached in memory, so Spark answers a fresh SQL question over all 6.36M rows in a few seconds. Edit the query live if a professor asks something.""")
P(r'''t0 = time.time()
spark.sql("""
    SELECT hour_of_day, COUNT(*) AS transactions, SUM(isFraud) AS fraud,
           ROUND(100.0 * SUM(isFraud) / COUNT(*), 2) AS fraud_rate_pct
    FROM transactions
    GROUP BY hour_of_day
    ORDER BY fraud_rate_pct DESC
    LIMIT 6""").show()
print(f"Answered over {EXPECTED_ROWS:,} rows in {time.time() - t0:.1f} s")''')
M(r"""**Explaining the actual output:**
* **q01**: fraud is 0.13 % of transactions but about 12.06 billion of value (1.05 %).
* **q02**: **all fraud is TRANSFER (4,097) or CASH_OUT (4,116)**. The window function `SUM(SUM(isFraud)) OVER ()` gives each type's share of all fraud (about 50 % / 50 %).
* **q04**: at hours 2–4, about 300 frauds meet only 1–2 thousand legitimate transactions, so the fraud rate reaches 16–22 %.
* **q07**: rule **P1 (amount = whole origin balance)** matches 8,018 transactions, **all of them fraud**, covering 97.6 % of fraud. This is so clean that it hints at a simulator artifact, which we test in Section 9.
* **q08**: the simulator's own rule (`isFlaggedFraud`) flags only 16 frauds (0.19 %).
* **q11 (join)**: about 8,125 destination accounts received exactly one fraud and 44 received two, so there are no large "mule" accounts.
* **q12 (broadcast join)**: CASH_OUT transactions above 10× the type average are about 96 % fraud.""")

# ------------------------------------------------------------------ SECTION 7
M(r"""---
# 7. Exploratory Data Analysis
**What this section does:** computes every chart's data **in Spark** (aggregations, a correlation matrix with MLlib, a stratified sample), then plots the small results with Matplotlib. Figures are saved to `reports/figures/` on Drive.

**Why it is necessary:** EDA reveals the patterns that guide feature engineering and model choice. The pattern *aggregate in Spark, plot locally* is how big data is visualised: plotting 6.36M raw points is neither possible nor useful.

**Expected output:** 8 figures, each followed by its interpretation.""")
P(r"""import matplotlib.pyplot as plt, matplotlib.ticker as mt, numpy as np, pandas as pd
from IPython.display import display
LEGIT, FRAUD, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
plt.rcParams.update({"figure.dpi": 100, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": "#e6e6e6", "axes.axisbelow": True, "axes.titleweight": "bold",
                     "axes.titlelocation": "left", "legend.frameon": False})
def big(x, _=None):
    for d, s in [(1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")]:
        if abs(x) >= d: return f"{x/d:.1f}{s}"
    return f"{x:.0f}"
def savefig(fig, name):
    fig.savefig(P_("reports", "figures", name), dpi=150, bbox_inches="tight", facecolor="white")
    plt.show()
EDA = {}   # small pandas tables, each produced by a Spark aggregation
fp = df.filter(F.col("type").isin(FRAUD_PRONE_TYPES))
print("Plot helpers ready.")""")

P(r"""# Figure 1: transaction types, fraud by type, fraud rate by type
EDA["types"] = SQL["q02_by_type"].toPandas().sort_values("type")
t_ = EDA["types"]
fig, ax = plt.subplots(1, 3, figsize=(16, 4))
ax[0].bar(t_.type, t_.txn_count, color=LEGIT); ax[0].set_title("Transactions by type"); ax[0].yaxis.set_major_formatter(mt.FuncFormatter(big))
ax[1].bar(t_.type, t_.fraud_count, color=FRAUD); ax[1].set_title("Fraud transactions by type")
ax[2].bar(t_.type, t_.fraud_rate_pct.astype(float), color=FRAUD); ax[2].set_title("Fraud rate within type (%)")
for a, col, f in [(ax[0], "txn_count", big), (ax[1], "fraud_count", lambda v: f"{v:,.0f}"), (ax[2], "fraud_rate_pct", lambda v: f"{v:.3f}%")]:
    for x, v in zip(t_.type, t_[col].astype(float)): a.text(x, v, f(v), ha="center", va="bottom", fontsize=9)
    a.tick_params(axis="x", labelsize=8.5); a.grid(axis="x", visible=False)
savefig(fig, "fig01_02_types_and_fraud.png")""")
M(r"""**Interpretation:** CASH_OUT (35 %) and PAYMENT (34 %) dominate the volume, but **fraud exists only in TRANSFER and CASH_OUT**, split almost exactly in half. TRANSFER is about 4× riskier (0.77 % vs 0.18 %). **Conclusion:** the model only needs to score these two types (2,770,409 rows); PAYMENT, CASH_IN and DEBIT can be classified as legitimate by rule.""")

P(r"""# Figure 2: amount distribution by class (log10 bins computed in Spark)
EDA["amount_hist"] = (df.withColumn("log10_bin", F.floor(F.log10(F.col("amount") + 1) * 4) / 4)
                        .groupBy("log10_bin", "isFraud").count().orderBy("log10_bin").toPandas())
write_single_csv(spark.createDataFrame(EDA["amount_hist"]), P_("data", "processed", "eda", "amount_hist.csv"))
h = EDA["amount_hist"]
fig, ax = plt.subplots(figsize=(10, 4))
for cls, col, lab in [(0, LEGIT, "Legitimate"), (1, FRAUD, "Fraud")]:
    d = h[h.isFraud == cls].sort_values("log10_bin")
    ax.step(d.log10_bin.astype(float), 100 * d["count"] / d["count"].sum(), where="post", color=col, lw=2, label=lab)
ax.set_xticks(range(0, 9)); ax.set_xticklabels([big(10 ** i) for i in range(0, 9)])
ax.set_title("Transaction amount distribution (share of each class)"); ax.set_xlabel("Amount (log scale)"); ax.set_ylabel("% of class"); ax.legend()
savefig(fig, "fig03_amount_distribution.png")
SQL["q09_fraud_amount_stats"].show()""")
M(r"""**Interpretation:** fraud is shifted towards **larger amounts**: the median fraud is about 441K vs about 171K for legitimate TRANSFER/CASH_OUT, and the fraud mean is about 1.47M vs 0.31M. The two distributions still overlap heavily, so **amount alone cannot separate fraud**. The sharp right edge of the fraud curve is the simulator's 10-million cap per transaction.""")

P(r"""# Figure 3: volume and fraud over time (Spark SQL q03), two panels with one scale each
EDA["by_step"] = SQL["q03_by_step"].toPandas()
s_ = EDA["by_step"]
fig, ax = plt.subplots(2, 1, figsize=(14, 6), sharex=True)
ax[0].plot(s_.step, s_.txn_count, color=LEGIT, lw=1); ax[0].set_title("Transactions per hour (step)"); ax[0].yaxis.set_major_formatter(mt.FuncFormatter(big))
ax[1].plot(s_.step, s_.fraud_count, color=FRAUD, lw=1); ax[1].set_title("Fraud transactions per hour (step)")
ax[1].set_xlabel("Step (1 step = 1 simulated hour; 743 steps ≈ 31 days)")
savefig(fig, "fig04_time_trends.png")
print(f"Share of all transactions in steps 1-400: {s_[s_.step <= 400].txn_count.sum() / s_.txn_count.sum():.1%}")
print(f"Fraud per step: mean {s_.fraud_count.mean():.1f}, min {s_.fraud_count.min()}, max {s_.fraud_count.max()}")""")
M(r"""**Interpretation:** legitimate traffic follows a **daily cycle** and almost disappears after step about 400 (about 91 % of transactions happen in steps 1–400). **Fraud stays roughly constant at about 11 per hour** for the whole month. **Conclusion:** fraud in this simulator does not depend on calendar time, so `step`/`day` is not used as a model feature, because the model would only learn the simulation calendar.""")

P(r"""# Figure 4: hour-of-day pattern (Spark SQL q04)
EDA["by_hour"] = SQL["q04_by_hour"].toPandas()
hr = EDA["by_hour"]
fig, ax = plt.subplots(1, 2, figsize=(14, 4))
ax[0].bar(hr.hour_of_day, hr.txn_count, color=LEGIT); ax[0].set_title("All transactions by hour of day"); ax[0].yaxis.set_major_formatter(mt.FuncFormatter(big))
ax[1].bar(hr.hour_of_day, hr.fraud_rate_pct.astype(float), color=FRAUD); ax[1].set_title("Fraud rate by hour of day (%)")
for a in ax: a.set_xlabel("Hour of day = (step - 1) mod 24")
savefig(fig, "fig05_hour_of_day.png")
display(hr.sort_values("fraud_rate_pct", ascending=False).head(4))""")
M(r"""**Interpretation:** between about 01:00 and 06:00 there are very few legitimate transactions, but fraudsters keep operating, so **16–22 % of transactions at hours 2–4 are fraud**, against about 0.07 % during the day. **Conclusion:** `hour_of_day` is a useful feature, and night-time transactions deserve extra scrutiny.""")

P(r"""# Figure 5: balance behaviour of fraud vs legitimate (Spark groupBy)
EDA["balance"] = (df.groupBy("type", "isFraud").agg(
        F.count("*").alias("txn_count"), F.avg("amount").alias("avg_amount"),
        F.avg("oldbalanceOrg").alias("avg_oldbalanceOrg"), F.avg("orig_balance_diff").alias("avg_orig_balance_diff"),
        F.avg("dest_balance_diff").alias("avg_dest_balance_diff"),
        (100 * F.avg("orig_emptied")).alias("pct_orig_emptied"), (100 * F.avg("dest_zero_both")).alias("pct_dest_zero_both"),
        (100 * F.avg("orig_error_flag")).alias("pct_orig_error"), (100 * F.avg("dest_error_flag")).alias("pct_dest_error"))
    .orderBy("type", "isFraud").toPandas())
write_single_csv(spark.createDataFrame(EDA["balance"]), P_("data", "processed", "eda", "balance_patterns.csv"))
b_ = EDA["balance"][EDA["balance"].type.isin(FRAUD_PRONE_TYPES)]
mets = [("pct_orig_emptied", "Origin\nemptied"), ("pct_dest_zero_both", "Dest. stays\nat 0"),
        ("pct_orig_error", "Origin\nbalance error"), ("pct_dest_error", "Dest.\nbalance error")]
fig, axes = plt.subplots(1, 2, figsize=(14, 4.3), sharey=True)
for a, ty in zip(axes, FRAUD_PRONE_TYPES):
    x = np.arange(len(mets))
    for k_, (cls, col, lab) in enumerate([(0, LEGIT, "Legitimate"), (1, FRAUD, "Fraud")]):
        row = b_[(b_.type == ty) & (b_.isFraud == cls)].iloc[0]
        vals = [float(row[m]) for m, _ in mets]
        a.bar(x + (k_ - .5) * .36, vals, width=.34, color=col, label=lab)
        for xi, v in zip(x, vals): a.text(xi + (k_ - .5) * .36, v, f"{v:.0f}%", ha="center", va="bottom", fontsize=8.5)
    a.set_xticks(x); a.set_xticklabels([l for _, l in mets]); a.set_title(ty); a.grid(axis="x", visible=False)
axes[0].set_ylabel("% of transactions"); axes[0].legend(loc="upper center")
savefig(fig, "fig06_balance_patterns.png")""")
M(r"""**Interpretation:** fraud **empties the origin account** in 96–99 % of cases (legitimate: about 42 %). For fraudulent TRANSFERs the **destination balance stays at 0** in 99 % of cases. Conversely, legitimate rows almost always show an **origin balance error** (89–96 %), while fraud almost never does (1 %). **Conclusion:** balance behaviour is by far the strongest fraud signal. The dataset authors warn that balances of fraud rows are affected by the simulator, so Section 9 also trains models **without** balance features.""")

P(r"""# Figure 6: amount vs origin balance (stratified sample computed by Spark: all fraud + ~20,000 legitimate)
n_legit_fp = fp.filter("isFraud = 0").count()
EDA["sample"] = (fp.sampleBy("isFraud", fractions={0: 20000 / n_legit_fp, 1: 1.0}, seed=SEED)
                   .select("type", "amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest",
                           "error_balance_orig", "error_balance_dest", "isFraud").toPandas())
sp_ = EDA["sample"]
fig, ax = plt.subplots(figsize=(7.5, 6))
for cls, col, lab in [(0, LEGIT, "Legitimate (sample)"), (1, FRAUD, "Fraud (all)")]:
    d = sp_[sp_.isFraud == cls]
    ax.scatter(d.oldbalanceOrg + 1, d.amount + 1, s=7, alpha=.35, color=col, label=lab, edgecolors="none")
ax.set_xscale("log"); ax.set_yscale("log"); ax.plot([1, 1e8], [1, 1e8], "--", color="#666", lw=1)
ax.set_xlabel("Origin balance before (+1, log)"); ax.set_ylabel("Amount (+1, log)")
ax.set_title("Amount vs origin balance (TRANSFER + CASH_OUT)"); ax.legend(markerscale=2, loc="lower right")
savefig(fig, "fig07_amount_vs_balance.png")
print(f"Sample: {(sp_.isFraud == 1).sum():,} fraud + {(sp_.isFraud == 0).sum():,} legitimate points")""")
M(r"""**Interpretation:** the fraud points (orange) lie on the dashed **diagonal amount = origin balance**: the fraudster transfers *everything*. Legitimate transactions spread across the plane. This is the visual form of rule P1 from Spark SQL.""")

P(r"""# Figure 7: correlation matrix computed with Spark MLlib (TRANSFER + CASH_OUT)
from pyspark.ml.feature import VectorAssembler
from pyspark.ml.stat import Correlation
CORR_COLS = ["amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest", "orig_balance_diff",
             "dest_balance_diff", "error_balance_orig", "error_balance_dest", "hour_of_day", "isFraud"]
vec = VectorAssembler(inputCols=CORR_COLS, outputCol="v").transform(fp.select(CORR_COLS))
cm_ = Correlation.corr(vec, "v", "pearson").first()[0].toArray()
EDA["corr"] = pd.DataFrame(cm_, index=CORR_COLS, columns=CORR_COLS)
corr_long = EDA["corr"].stack().reset_index(); corr_long.columns = ["feature_x", "feature_y", "corr"]
write_single_csv(spark.createDataFrame(corr_long), P_("data", "processed", "eda", "corr_matrix.csv"))
from matplotlib.colors import LinearSegmentedColormap
fig, ax = plt.subplots(figsize=(9, 7.5))
im = ax.imshow(cm_, cmap=LinearSegmentedColormap.from_list("d", ["#1757ac", "#84b9f3", "#efefef", "#f39a9a", "#c2282a"]), vmin=-1, vmax=1)
ax.set_xticks(range(len(CORR_COLS))); ax.set_xticklabels(CORR_COLS, rotation=45, ha="right", fontsize=8.5)
ax.set_yticks(range(len(CORR_COLS))); ax.set_yticklabels(CORR_COLS, fontsize=8.5); ax.grid(False)
for i in range(len(CORR_COLS)):
    for j in range(len(CORR_COLS)):
        ax.text(j, i, f"{cm_[i, j]:.2f}", ha="center", va="center", fontsize=7, color="white" if abs(cm_[i, j]) > .7 else "black")
fig.colorbar(im, ax=ax, shrink=.8); ax.set_title("Pearson correlation (Spark MLlib), TRANSFER + CASH_OUT")
savefig(fig, "fig08_correlation.png")
display(EDA["corr"]["isFraud"].drop("isFraud").sort_values(key=abs, ascending=False).round(3).to_frame("corr with isFraud"))""")
M(r"""**Interpretation:** `orig_balance_diff` (about 0.48) and `oldbalanceOrg` (about 0.35) correlate most with fraud; `amount` correlates only weakly (about 0.07). Old and new destination balances are almost perfectly collinear (> 0.99). Pearson correlation only captures *linear* relations, and the key fraud rule (amount = balance) is non-linear, which is why tree models beat logistic regression later.""")

P(r"""# Figure 8: suspicious-pattern rules (q07) and fraud rate by amount bucket (q06)
EDA["patterns"] = SQL["q07_suspicious_patterns"].toPandas().sort_values("pattern", ascending=False)
EDA["buckets"] = SQL["q06_by_amount_bucket"].toPandas()
p_, a_ = EDA["patterns"], EDA["buckets"]
fig, ax = plt.subplots(1, 3, figsize=(18, 4.6), gridspec_kw={"width_ratios": [1.25, 1, 1]})
ax[0].barh(p_.pattern.str[:2], p_.fraud_rate_pct.astype(float), color=FRAUD); ax[0].set_title("Rule precision: % of matches that are fraud")
ax[1].barh(p_.pattern.str[:2], p_.fraud_coverage_pct.astype(float), color=LEGIT); ax[1].set_title("Rule coverage: % of all fraud matched")
ax[2].bar(a_.amount_bucket.str[3:], a_.fraud_rate_pct.astype(float), color=FRAUD); ax[2].set_title("Fraud rate by amount bucket (%)")
ax[2].tick_params(axis="x", labelsize=8)
savefig(fig, "fig09_10_patterns_and_buckets.png")
display(p_.sort_values("pattern")[["pattern", "matching_txns", "matching_fraud", "fraud_rate_pct", "fraud_coverage_pct"]])""")
M(r"""**Interpretation:** **P1 (amount = whole origin balance)** is 100 % precise and covers 97.6 % of fraud. P5 (TRANSFER > 200K, the scope of the simulator's `isFlaggedFraud` rule) covers only a third of fraud with 0.67 % precision. The fraud rate grows steadily with the amount: 1.9 % for 1M–10M and 5.1 % for ≥ 10M.

**EDA conclusions:** (1) model only TRANSFER + CASH_OUT; (2) balance behaviour is the dominant signal; (3) hour of day matters; (4) amount helps but is weak alone; (5) a near-perfect single rule is a warning sign of a simulator artifact, so we must check the models without balance data.""")

# ------------------------------------------------------------------ SECTION 8
M(r"""---
# 8. Feature Engineering
**What this section does:** builds the modelling table: keeps TRANSFER and CASH_OUT, adds model features, creates a **reproducible train / validation / test split**, and computes **class weights** from the training data only.

**Why it is necessary:** good features and a leakage-free split matter more than the choice of algorithm.

| Decision | Reason |
|---|---|
| Only TRANSFER + CASH_OUT (2,770,409 rows) | the other types contain zero fraud |
| No `nameOrig` / `nameDest` as features | identifiers, not behaviour |
| No `isFlaggedFraud` | output of the simulator's rule; leakage risk |
| No `step` / `day` | the model would learn the simulation calendar |
| Split on the last digit of `nameOrig` (0–6 train, 7 validation, 8–9 test) | deterministic, reproducible, disjoint by account, about stratified |
| Class weights (fraud × ~170) | keeps all 1.94M training rows instead of discarding 99 % by undersampling |

**Expected output:** train 1,940,219 rows (5,707 fraud) · validation 276,776 (877) · test 553,414 (1,629) · fraud weight about 169.99, legitimate about 0.5015.""")
P(r"""FULL_FEATURES = ["amount", "is_transfer", "hour_of_day", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest",
                 "newbalanceDest", "orig_balance_diff", "dest_balance_diff", "error_balance_orig", "error_balance_dest",
                 "orig_emptied", "dest_zero_both", "amount_to_orig_balance"]
NO_BALANCE_FEATURES = ["amount", "is_transfer", "hour_of_day"]

with timed("8 Feature Engineering"):
    data = (df.filter(F.col("type").isin(FRAUD_PRONE_TYPES))
              .withColumn("label", F.col("isFraud").cast("double"))
              .withColumn("is_transfer", (F.col("type") == "TRANSFER").cast("int"))
              .withColumn("amount_to_orig_balance", F.col("amount") / (F.col("oldbalanceOrg") + 1.0))
              .withColumn("split_digit", F.pmod(F.substring("nameOrig", 2, 20).cast("long"), F.lit(10)))
              .withColumn("split", F.when(F.col("split_digit") <= 6, "train")
                                    .when(F.col("split_digit") == 7, "validation").otherwise("test")))
    counts = {(r["split"], int(r["label"])): r["count"] for r in data.groupBy("split", "label").count().collect()}
    n_tr = counts[("train", 0)] + counts[("train", 1)]
    W_POS, W_NEG = n_tr / (2.0 * counts[("train", 1)]), n_tr / (2.0 * counts[("train", 0)])
    wcol = F.when(F.col("label") == 1.0, F.lit(W_POS)).otherwise(F.lit(W_NEG))
    keep = FULL_FEATURES + ["label", "class_weight", "type", "isFraud"]
    train = data.filter("split = 'train'").withColumn("class_weight", wcol).select(keep).cache()
    valid = data.filter("split = 'validation'").withColumn("class_weight", wcol).select(keep).cache()
    test  = data.filter("split = 'test'").withColumn("class_weight", wcol).select(keep).cache()
    SPLIT_SIZES = {s: {"0": counts[(s, 0)], "1": counts[(s, 1)]} for s in ["train", "validation", "test"]}
    for s, v in SPLIT_SIZES.items():
        print(f"{s:<11} {v['0'] + v['1']:>9,} rows  | fraud {v['1']:>5,} ({100 * v['1'] / (v['0'] + v['1']):.3f} %)")
    print(f"Class weights (from TRAIN only): fraud = {W_POS:.2f}, legitimate = {W_NEG:.4f}")
    total_ml = sum(v["0"] + v["1"] for v in SPLIT_SIZES.values())
    fact("ml_rows", total_ml); fact("split_sizes", SPLIT_SIZES)
    check(total_ml == 2_770_409, f"Splits are disjoint and complete: {total_ml:,} TRANSFER/CASH_OUT rows")
    check(counts[("test", 1)] + counts[("validation", 1)] + counts[("train", 1)] == 8213, "All 8,213 frauds are in the modelling table")
    train.select(FULL_FEATURES[:7] + ["label", "class_weight"]).show(3)""")
M(r"""**Explaining the actual output:** the three splits add up to exactly 2,770,409 rows and contain all 8,213 frauds, so nothing is lost or duplicated. The fraud share is about 0.29–0.32 % in every split (approximately stratified). Each fraud row weighs about 170× a legitimate row, so both classes contribute equally to the training loss. The weights are computed on the training split only, to avoid leakage.""")
