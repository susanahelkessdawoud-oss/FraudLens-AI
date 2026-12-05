"""Fast PySpark unit tests on a tiny in-memory DataFrame (needs pyspark + Java)."""
import pytest

pyspark = pytest.importorskip("pyspark")

import config as C  # noqa: E402


@pytest.fixture(scope="module")
def spark():
    from spark_processing import get_spark
    s = get_spark("tests", driver_memory="1g")
    yield s
    s.stop()


ROWS = [
    (1, "TRANSFER", 1000.0, "C100", 1000.0, 0.0, "C200", 0.0, 0.0, 1, 0),
    (2, "PAYMENT", 50.0, "C101", 500.0, 450.0, "M300", 0.0, 0.0, 0, 0),
    (25, "CASH_OUT", 300.0, "C108", 100.0, 0.0, "C201", 10.0, 310.0, 0, 0),
    (25, "CASH_OUT", 300.0, "C108", 100.0, 0.0, "C201", 10.0, 310.0, 0, 0),   # duplicate
    (3, None, 1.0, "C109", 0.0, 0.0, "C1", 0.0, 0.0, 0, 0),                    # missing type
]


def test_clean_and_derive(spark):
    from spark_processing import RAW_SCHEMA
    from data_preprocessing import clean_transactions, add_derived_columns
    df = spark.createDataFrame(ROWS, RAW_SCHEMA)
    clean, log = clean_transactions(df)
    assert log["dropped_missing_key"] == 1 and log["dropped_duplicates"] == 1 and log["rows_after"] == 3
    d = {r["step"]: r for r in add_derived_columns(clean).collect()}
    assert d[1]["orig_emptied"] == 1 and d[1]["dest_zero_both"] == 1 and d[1]["error_balance_orig"] == 0
    assert d[25]["day"] == 2 and d[25]["hour_of_day"] == 0 and d[2]["dest_type"] == "M"
    assert d[1]["amount_bucket"] == "2. 1K-10K"


def test_ml_features_and_split(spark):
    from spark_processing import RAW_SCHEMA
    from data_preprocessing import add_derived_columns
    from feature_engineering import add_ml_features
    df = add_ml_features(add_derived_columns(spark.createDataFrame(ROWS[:3], RAW_SCHEMA)))
    r = {x["nameOrig"]: x for x in df.collect()}
    assert set(r) == {"C100", "C108"}               # PAYMENT filtered out
    assert r["C100"]["split"] == "train" and r["C108"]["split"] == "test"
    assert r["C100"]["is_transfer"] == 1


def test_sql_queries_parse(spark):
    from spark_processing import RAW_SCHEMA
    from data_preprocessing import add_derived_columns
    from spark_sql_analysis import QUERIES
    add_derived_columns(spark.createDataFrame(ROWS[:3], RAW_SCHEMA)).createOrReplaceTempView("transactions")
    for name, q in QUERIES.items():
        spark.sql(q).collect()
