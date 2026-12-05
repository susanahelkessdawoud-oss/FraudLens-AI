"""Phase 2/3 - Spark SQL analysis, joins, EDA aggregates and Power BI exports.

Run (after spark_processing.py):  python src/spark_sql_analysis.py
Outputs:
  reports/spark_sql_results/*.csv   result of every Spark SQL query
  data/processed/eda/*.csv          aggregates used by the EDA charts
  data/powerbi/*.csv                Power BI data model tables
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pyspark.ml.feature import VectorAssembler
from pyspark.ml.stat import Correlation
from pyspark.sql import Window, functions as F

import config as C
from spark_processing import get_spark, write_single_csv

# ------------------------------------------------------------------ SQL queries
QUERIES = {
    "q01_overall_kpis": """
        SELECT COUNT(*)                                        AS total_transactions,
               SUM(amount)                                     AS total_amount,
               AVG(amount)                                     AS avg_amount,
               SUM(isFraud)                                    AS fraud_transactions,
               COUNT(*) - SUM(isFraud)                         AS legit_transactions,
               100.0 * SUM(isFraud) / COUNT(*)                 AS fraud_rate_pct,
               SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END) AS fraud_amount,
               SUM(isFlaggedFraud)                             AS flagged_transactions
        FROM transactions""",
    "q02_by_type": """
        SELECT type,
               COUNT(*)                                        AS txn_count,
               SUM(amount)                                     AS total_amount,
               AVG(amount)                                     AS avg_amount,
               SUM(isFraud)                                    AS fraud_count,
               100.0 * SUM(isFraud) / COUNT(*)                 AS fraud_rate_pct,
               SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END) AS fraud_amount,
               100.0 * SUM(isFraud) / NULLIF(SUM(SUM(isFraud)) OVER (), 0) AS share_of_all_fraud_pct
        FROM transactions
        GROUP BY type
        ORDER BY txn_count DESC""",
    "q03_by_step": """
        SELECT step, MIN(day) AS day, MIN(hour_of_day) AS hour_of_day,
               COUNT(*) AS txn_count, SUM(amount) AS total_amount,
               SUM(isFraud) AS fraud_count,
               SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END) AS fraud_amount,
               100.0 * SUM(isFraud) / COUNT(*) AS fraud_rate_pct
        FROM transactions GROUP BY step ORDER BY step""",
    "q04_by_hour": """
        SELECT hour_of_day, COUNT(*) AS txn_count, SUM(isFraud) AS fraud_count,
               100.0 * SUM(isFraud) / COUNT(*) AS fraud_rate_pct
        FROM transactions GROUP BY hour_of_day ORDER BY hour_of_day""",
    "q05_by_day": """
        SELECT day, COUNT(*) AS txn_count, SUM(amount) AS total_amount, SUM(isFraud) AS fraud_count,
               100.0 * SUM(isFraud) / COUNT(*) AS fraud_rate_pct
        FROM transactions GROUP BY day ORDER BY day""",
    "q06_by_amount_bucket": """
        SELECT amount_bucket, COUNT(*) AS txn_count, SUM(isFraud) AS fraud_count,
               100.0 * SUM(isFraud) / COUNT(*) AS fraud_rate_pct
        FROM transactions GROUP BY amount_bucket ORDER BY amount_bucket""",
    "q08_flagged_vs_actual": """
        SELECT isFlaggedFraud, isFraud, COUNT(*) AS txn_count
        FROM transactions GROUP BY isFlaggedFraud, isFraud ORDER BY isFlaggedFraud, isFraud""",
    "q09_fraud_amount_stats": """
        SELECT isFraud, COUNT(*) AS txn_count, AVG(amount) AS avg_amount,
               MIN(amount) AS min_amount, MAX(amount) AS max_amount,
               percentile_approx(amount, 0.5, 10000) AS median_amount_approx
        FROM transactions WHERE type IN ('TRANSFER', 'CASH_OUT')
        GROUP BY isFraud ORDER BY isFraud""",
    "q10_dest_type": """
        SELECT dest_type, COUNT(*) AS txn_count, SUM(isFraud) AS fraud_count,
               100.0 * SUM(isFraud) / COUNT(*) AS fraud_rate_pct
        FROM transactions GROUP BY dest_type ORDER BY dest_type""",
    # JOIN 1: per-destination aggregate joined back to transactions
    "q11_join_destination_concentration": """
        WITH dest AS (
            SELECT nameDest, COUNT(*) AS n_received, SUM(isFraud) AS fraud_received
            FROM transactions GROUP BY nameDest)
        SELECT d.fraud_received,
               COUNT(DISTINCT d.nameDest) AS destination_accounts,
               SUM(t.isFraud)             AS fraud_transactions
        FROM transactions t JOIN dest d ON t.nameDest = d.nameDest
        WHERE d.fraud_received > 0
        GROUP BY d.fraud_received ORDER BY d.fraud_received""",
    # JOIN 2: each transaction compared with its type benchmark (broadcast join)
    "q12_join_type_benchmark": """
        WITH bench AS (SELECT type, AVG(amount) AS type_avg_amount FROM transactions GROUP BY type)
        SELECT /*+ BROADCAST(b) */ t.type,
               SUM(CASE WHEN t.amount > 10 * b.type_avg_amount THEN 1 ELSE 0 END) AS txn_over_10x_type_avg,
               SUM(CASE WHEN t.amount > 10 * b.type_avg_amount THEN t.isFraud ELSE 0 END) AS fraud_over_10x_type_avg,
               SUM(t.isFraud) AS fraud_total
        FROM transactions t JOIN bench b ON t.type = b.type
        GROUP BY t.type ORDER BY t.type""",
}


def suspicious_patterns_sql():
    """q07: every rule from config evaluated in one SQL statement per rule (UNION ALL)."""
    parts = []
    for label, cond in C.SUSPICIOUS_PATTERNS:
        parts.append(f"""
        SELECT '{label}' AS pattern,
               SUM(CASE WHEN {cond} THEN 1 ELSE 0 END) AS matching_txns,
               SUM(CASE WHEN {cond} THEN isFraud ELSE 0 END) AS matching_fraud,
               SUM(isFraud) AS total_fraud
        FROM transactions""")
    union = " UNION ALL ".join(parts)
    return f"""
        SELECT pattern, matching_txns, matching_fraud,
               100.0 * matching_fraud / NULLIF(matching_txns, 0) AS fraud_rate_pct,
               100.0 * matching_fraud / NULLIF(total_fraud, 0)  AS fraud_coverage_pct
        FROM ({union}) x ORDER BY pattern"""


QUERIES["q07_suspicious_patterns"] = suspicious_patterns_sql()


def run_sql(spark):
    C.SQL_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    results = {}
    for name in sorted(QUERIES):
        t = time.time()
        res = spark.sql(QUERIES[name])
        write_single_csv(res, C.SQL_RESULTS_DIR / f"{name}.csv")
        results[name] = res
        print(f"== {name}  ({time.time() - t:.1f}s)")
        res.show(10, truncate=False)
    with open(C.SQL_RESULTS_DIR / "queries.sql", "w") as fh:
        for name in sorted(QUERIES):
            fh.write(f"-- {name}\n{QUERIES[name].strip()};\n\n")
    return results


# ------------------------------------------------------------------ EDA aggregates
CORR_COLUMNS = ["amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest",
                "orig_balance_diff", "dest_balance_diff", "error_balance_orig", "error_balance_dest",
                "hour_of_day", "isFraud"]


def eda_aggregates(spark, df):
    C.EDA_DIR.mkdir(parents=True, exist_ok=True)
    fp = df.filter(F.col("type").isin(C.FRAUD_PRONE_TYPES))

    # log10 amount histogram (bins of 0.25 decades) by class
    hist = (df.withColumn("log10_bin", F.floor(F.log10(F.col("amount") + 1) * 4) / 4)
              .groupBy("log10_bin", "isFraud").count().orderBy("log10_bin", "isFraud"))
    write_single_csv(hist, C.EDA_DIR / "amount_hist.csv")

    # balance behaviour by type and class
    bal = (df.groupBy("type", "isFraud").agg(
        F.count("*").alias("txn_count"),
        F.avg("amount").alias("avg_amount"),
        F.avg("oldbalanceOrg").alias("avg_oldbalanceOrg"),
        F.avg("orig_balance_diff").alias("avg_orig_balance_diff"),
        F.avg("dest_balance_diff").alias("avg_dest_balance_diff"),
        (100 * F.avg("orig_emptied")).alias("pct_orig_emptied"),
        (100 * F.avg("dest_zero_both")).alias("pct_dest_zero_both"),
        (100 * F.avg("orig_error_flag")).alias("pct_orig_error"),
        (100 * F.avg("dest_error_flag")).alias("pct_dest_error"),
    ).orderBy("type", "isFraud"))
    write_single_csv(bal, C.EDA_DIR / "balance_patterns.csv")

    # Pearson correlation matrix with Spark MLlib (fraud-prone subset)
    vec = VectorAssembler(inputCols=CORR_COLUMNS, outputCol="v").transform(fp.select(CORR_COLUMNS))
    m = Correlation.corr(vec, "v", "pearson").first()[0].toArray()
    rows = [(a, b, float(m[i][j])) for i, a in enumerate(CORR_COLUMNS) for j, b in enumerate(CORR_COLUMNS)]
    write_single_csv(spark.createDataFrame(rows, ["feature_x", "feature_y", "corr"]), C.EDA_DIR / "corr_matrix.csv")

    # Stratified sample for scatter plots: all fraud + ~20,000 legitimate
    n_legit = fp.filter("isFraud = 0").count()
    sample = (fp.sampleBy("isFraud", fractions={0: 20000 / n_legit, 1: 1.0}, seed=C.SEED)
                .select("type", "amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest",
                        "newbalanceDest", "error_balance_orig", "error_balance_dest", "isFraud"))
    write_single_csv(sample, C.EDA_DIR / "sample_points.csv")


# ------------------------------------------------------------------ Power BI exports
def powerbi_exports(spark, df, sql_results):
    out = C.POWERBI_DIR
    out.mkdir(parents=True, exist_ok=True)

    # Fact table at grain step x type x class x flag x amount bucket x dest type.
    # Additive measures only, so every DAX SUM/DIVIDE gives exact totals while
    # Power BI loads tens of thousands of rows instead of 6.36 million.
    fact = (df.groupBy("step", "type", "isFraud", "isFlaggedFraud", "amount_bucket", "dest_type")
              .agg(F.count("*").alias("txn_count"),
                   F.sum("amount").alias("total_amount"),
                   F.sum("oldbalanceOrg").alias("sum_oldbalanceOrg"),
                   F.sum("newbalanceOrig").alias("sum_newbalanceOrig"),
                   F.sum("oldbalanceDest").alias("sum_oldbalanceDest"),
                   F.sum("newbalanceDest").alias("sum_newbalanceDest"),
                   F.sum("orig_emptied").alias("orig_emptied_count"),
                   F.sum("orig_error_flag").alias("orig_error_count"),
                   F.sum("dest_zero_both").alias("dest_zero_both_count"))
              .orderBy("step", "type", "isFraud"))
    write_single_csv(fact, out / "fact_transactions_agg.csv")

    dim_time = (df.select("step", "day", "hour_of_day").distinct()
                  .withColumn("week", (F.floor((F.col("day") - 1) / 7) + 1).cast("int"))
                  .orderBy("step"))
    write_single_csv(dim_time, out / "dim_time.csv")

    dim_type = spark.createDataFrame(
        [(t, i + 1, int(t in C.FRAUD_PRONE_TYPES)) for i, t in enumerate(C.TRANSACTION_TYPES)],
        ["type", "type_order", "is_fraud_prone"])
    write_single_csv(dim_type, out / "dim_type.csv")

    dim_bucket = spark.createDataFrame(
        [(lbl, i + 1, float(lo), None if hi == float("inf") else float(hi))
         for i, (lbl, lo, hi) in enumerate(C.AMOUNT_BUCKETS)],
        "amount_bucket string, bucket_order int, lower_bound double, upper_bound double")
    write_single_csv(dim_bucket, out / "dim_amount_bucket.csv")

    dim_status = spark.createDataFrame([(0, "Legitimate"), (1, "Fraud")], ["isFraud", "fraud_status"])
    write_single_csv(dim_status, out / "dim_fraud_status.csv")

    # All fraud rows (identifiers removed), with a stable surrogate key
    w = Window.orderBy("step", F.desc("amount"), "type")
    fraud = (df.filter("isFraud = 1")
               .withColumn("fraud_id", F.row_number().over(w))
               .select("fraud_id", "step", "day", "hour_of_day", "type", "amount", "amount_bucket",
                       "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest",
                       "orig_balance_diff", "dest_balance_diff", "error_balance_orig",
                       "error_balance_dest", "orig_emptied", "dest_zero_both", "isFlaggedFraud"))
    write_single_csv(fraud, out / "fraud_transactions.csv")

    # Summary tables straight from the Spark SQL results
    write_single_csv(sql_results["q01_overall_kpis"], out / "kpi_summary.csv")
    write_single_csv(sql_results["q02_by_type"], out / "type_summary.csv")
    write_single_csv(sql_results["q03_by_step"], out / "time_summary.csv")
    write_single_csv(sql_results["q07_suspicious_patterns"], out / "suspicious_patterns.csv")
    write_single_csv(sql_results["q11_join_destination_concentration"], out / "dest_fraud_concentration.csv")
    write_single_csv(spark.read.csv(str(C.EDA_DIR / "balance_patterns.csv"), header=True, inferSchema=True),
                     out / "balance_patterns.csv")


def main():
    t0 = time.time()
    spark = get_spark("FraudDetection-SQL")
    df = spark.read.parquet(str(C.CLEAN_PARQUET))
    # cache(): the same 6.36M-row DataFrame is scanned by ~20 queries below;
    # keeping it in memory avoids re-reading Parquet each time.
    df.cache()
    print("Rows loaded from Parquet:", df.count())
    df.createOrReplaceTempView("transactions")
    results = run_sql(spark)
    eda_aggregates(spark, df)
    powerbi_exports(spark, df, results)
    df.unpersist()
    print(f"Done in {time.time() - t0:.1f}s")
    spark.stop()


if __name__ == "__main__":
    main()
