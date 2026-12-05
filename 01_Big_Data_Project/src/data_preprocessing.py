"""Cleaning rules and derived columns (PySpark DataFrame API).

All rules are logged so that no row is silently discarded.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pyspark.sql import functions as F

import config as C

KEY_COLUMNS = ["step", "type", "amount", "isFraud"]
BALANCE_COLUMNS = ["oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest"]


def clean_transactions(df):
    """Apply documented cleaning rules and return (clean_df, log).

    Rules
    1. Rows missing a key column (step, type, amount, isFraud) cannot be
       analysed or labelled -> dropped and counted.
    2. Missing balances -> filled with 0.0 (PaySim records unknown merchant
       balances as 0), with a flag column recording that imputation happened.
    3. Missing isFlaggedFraud -> 0.
    4. Exact duplicate rows -> removed and counted.
    5. Rows with an unknown transaction type or negative amount -> dropped and counted.
    On the actual PaySim file every count is 0 (verified), so no rows are lost.
    """
    log = {}
    n0 = df.count()

    df = df.dropna(subset=KEY_COLUMNS)
    n1 = df.count()
    log["dropped_missing_key"] = n0 - n1

    null_balance = None
    for c in BALANCE_COLUMNS:
        cond = F.col(c).isNull()
        null_balance = cond if null_balance is None else (null_balance | cond)
    df = df.withColumn("balance_imputed", null_balance.cast("int"))
    df = df.fillna(0.0, subset=BALANCE_COLUMNS).fillna(0, subset=["isFlaggedFraud"])
    log["rows_with_imputed_balance"] = df.agg(F.sum("balance_imputed")).first()[0] or 0

    df = df.dropDuplicates()
    n2 = df.count()
    log["dropped_duplicates"] = n1 - n2

    df = df.filter(F.col("type").isin(C.TRANSACTION_TYPES) & (F.col("amount") >= 0))
    n3 = df.count()
    log["dropped_invalid_type_or_amount"] = n2 - n3
    log["rows_before"] = n0
    log["rows_after"] = n3
    return df, log


def amount_bucket_expr(col="amount"):
    expr = None
    for label, lo, hi in C.AMOUNT_BUCKETS:
        cond = F.col(col) >= lo if hi == float("inf") else (F.col(col) >= lo) & (F.col(col) < hi)
        expr = F.when(cond, F.lit(label)) if expr is None else expr.when(cond, F.lit(label))
    return expr


def add_derived_columns(df):
    """Derived analytical columns (all are row-level transformations: lazy, no shuffle)."""
    return (df
        # time: step = 1 simulated hour; 743 steps ~ 31 days
        .withColumn("day", (F.floor((F.col("step") - 1) / 24) + 1).cast("int"))
        .withColumn("hour_of_day", F.pmod(F.col("step") - 1, F.lit(24)).cast("int"))
        # destination account kind: C = customer, M = merchant
        .withColumn("dest_type", F.substring("nameDest", 1, 1))
        # balance movements
        .withColumn("orig_balance_diff", F.col("oldbalanceOrg") - F.col("newbalanceOrig"))
        .withColumn("dest_balance_diff", F.col("newbalanceDest") - F.col("oldbalanceDest"))
        # balance errors: amount not explained by the balance change
        .withColumn("error_balance_orig", F.col("newbalanceOrig") + F.col("amount") - F.col("oldbalanceOrg"))
        .withColumn("error_balance_dest", F.col("oldbalanceDest") + F.col("amount") - F.col("newbalanceDest"))
        # indicators
        .withColumn("orig_emptied", ((F.col("oldbalanceOrg") > 0) & (F.col("newbalanceOrig") == 0)).cast("int"))
        .withColumn("dest_zero_both", ((F.col("oldbalanceDest") == 0) & (F.col("newbalanceDest") == 0)
                                       & (F.col("amount") > 0)).cast("int"))
        .withColumn("orig_error_flag", (F.abs(F.col("error_balance_orig")) > 0.01).cast("int"))
        .withColumn("dest_error_flag", (F.abs(F.col("error_balance_dest")) > 0.01).cast("int"))
        .withColumn("is_large_amount", (F.col("amount") > C.LARGE_TRANSFER_THRESHOLD).cast("int"))
        .withColumn("amount_bucket", amount_bucket_expr())
    )
