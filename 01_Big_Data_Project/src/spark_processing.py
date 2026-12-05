"""Phase 2 - PySpark ingestion, data-quality analysis, cleaning and storage.

Run:  python src/spark_processing.py
Output:
  data/processed/transactions_clean.parquet   (partitioned by `type`)
  reports/spark_quality_report.json
"""
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import (DecimalType, DoubleType, IntegerType, StringType,
                               StructField, StructType)

import config as C
from data_preprocessing import add_derived_columns, clean_transactions

# Explicit schema: avoids a second pass over 493 MB for schema inference and
# guarantees correct types (inferSchema would read the whole file again).
RAW_SCHEMA = StructType([
    StructField("step", IntegerType(), True),
    StructField("type", StringType(), True),
    StructField("amount", DoubleType(), True),
    StructField("nameOrig", StringType(), True),
    StructField("oldbalanceOrg", DoubleType(), True),
    StructField("newbalanceOrig", DoubleType(), True),
    StructField("nameDest", StringType(), True),
    StructField("oldbalanceDest", DoubleType(), True),
    StructField("newbalanceDest", DoubleType(), True),
    StructField("isFraud", IntegerType(), True),
    StructField("isFlaggedFraud", IntegerType(), True),
])


def get_spark(app_name: str = "FraudDetection", driver_memory: str = "4g") -> SparkSession:
    """Create a local SparkSession.

    local[*] uses every CPU core as a parallel executor slot. Shuffle partitions
    are lowered from the default 200 to 16 because on a single machine 200 tiny
    tasks add scheduling overhead; adaptive query execution (AQE) then
    coalesces partitions further at runtime.
    """
    spark = (SparkSession.builder
             .appName(app_name)
             .master("local[*]")
             .config("spark.driver.memory", driver_memory)
             .config("spark.sql.shuffle.partitions", "16")
             .config("spark.sql.adaptive.enabled", "true")
             .config("spark.serializer", "org.apache.spark.serializer.KryoSerializer")
             .getOrCreate())
    spark.sparkContext.setLogLevel("WARN")
    return spark


def load_raw(spark: SparkSession, path=C.RAW_CSV):
    """Lazy transformation: nothing is read until an action (count, write...) runs."""
    return spark.read.csv(str(path), header=True, schema=RAW_SCHEMA, mode="PERMISSIVE")


def quality_report(df) -> dict:
    """Data-quality analysis with Spark actions (one aggregation per check)."""
    total = df.count()
    # Null count for every column in ONE pass over the data
    nulls = df.select([F.sum(F.col(c).isNull().cast("int")).alias(c) for c in df.columns]).first().asDict()
    distinct_rows = df.distinct().count()
    fraud = {str(r["isFraud"]): r["count"] for r in df.groupBy("isFraud").count().collect()}
    types = {r["type"]: r["count"] for r in df.groupBy("type").count().orderBy(F.desc("count")).collect()}
    numeric = ["step", "amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest"]
    describe = {r["summary"]: {c: r[c] for c in numeric} for r in df.select(numeric).describe().collect()}
    negatives = df.select([F.sum((F.col(c) < 0).cast("int")).alias(c) for c in numeric]).first().asDict()
    return {
        "total_rows": total,
        "n_columns": len(df.columns),
        "schema": {f.name: f.dataType.simpleString() for f in df.schema.fields},
        "null_counts": nulls,
        "duplicate_rows": total - distinct_rows,
        "fraud_counts": fraud,
        "fraud_rate_pct": 100.0 * fraud.get("1", 0) / total,
        "type_counts": types,
        "negative_value_counts": negatives,
        "describe": describe,
        "partitions": df.rdd.getNumPartitions(),
    }


def write_single_csv(df, path: Path):
    """Write a (small, aggregated) Spark DataFrame as ONE clean CSV file.

    Doubles are cast to DECIMAL so that Power BI never receives scientific
    notation such as 1.0E7. coalesce(1) is safe because inputs are aggregates.
    """
    # DECIMAL results of Spark SQL too: a zero DECIMAL(38,11) would otherwise be written as "0E-11".
    for f in df.schema.fields:
        if isinstance(f.dataType, (DoubleType, DecimalType)):
            df = df.withColumn(f.name, F.round(F.col(f.name), 6).cast(DecimalType(24, 6)))
    path = Path(path)
    tmp = path.with_suffix(".tmpdir")
    df.coalesce(1).write.mode("overwrite").option("header", True).csv(str(tmp))
    part = next(tmp.glob("part-*.csv"))
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(part), str(path))
    shutil.rmtree(tmp)


def main():
    t0 = time.time()
    spark = get_spark("FraudDetection-Processing")
    raw = load_raw(spark)
    raw.printSchema()

    print("Running data-quality analysis on the raw data ...")
    report = {"raw": quality_report(raw)}
    assert report["raw"]["total_rows"] == C.EXPECTED_ROWS, "Unexpected row count!"

    clean, cleaning_log = clean_transactions(raw)
    enriched = add_derived_columns(clean)

    # Repartition by `type` before a partitioned write: each type's rows end up
    # together, giving one tidy folder per type (partition pruning for queries
    # such as WHERE type IN ('TRANSFER','CASH_OUT')).
    (enriched.repartition("type")
             .write.mode("overwrite")
             .partitionBy("type")
             .parquet(str(C.CLEAN_PARQUET)))

    written = spark.read.parquet(str(C.CLEAN_PARQUET))
    report["cleaning_log"] = cleaning_log
    report["processed_rows"] = written.count()
    report["processed_columns"] = written.columns
    report["rows_discarded"] = report["raw"]["total_rows"] - report["processed_rows"]
    report["runtime_seconds"] = round(time.time() - t0, 1)
    C.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(C.REPORTS_DIR / "spark_quality_report.json", "w") as fh:
        json.dump(report, fh, indent=2, default=str)
    print(json.dumps({k: v for k, v in report.items() if k != "raw"}, indent=2, default=str))
    spark.stop()


if __name__ == "__main__":
    main()
