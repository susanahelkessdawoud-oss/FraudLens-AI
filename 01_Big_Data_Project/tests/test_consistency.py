"""Cross-check: Spark SQL results vs the pandas reference results.

Skipped until the Spark pipeline has been run (reports/spark_sql_results/ exists).
"""
import pandas as pd
import pytest

import config as C

REF = C.REPORTS_DIR / "reference_results"
QUERIES = ["q01_overall_kpis", "q02_by_type", "q03_by_step", "q04_by_hour", "q05_by_day",
           "q06_by_amount_bucket", "q07_suspicious_patterns", "q08_flagged_vs_actual",
           "q10_dest_type", "q11_join_destination_concentration", "q12_join_type_benchmark"]


@pytest.mark.parametrize("q", QUERIES)
def test_spark_matches_reference(q):
    sp = C.SQL_RESULTS_DIR / f"{q}.csv"
    if not sp.exists():
        pytest.skip("Spark pipeline not run yet")
    a, b = pd.read_csv(sp), pd.read_csv(REF / f"{q}.csv")
    key = a.columns[0]
    a, b = a.sort_values(key).reset_index(drop=True), b.sort_values(key).reset_index(drop=True)
    assert list(a.columns) == list(b.columns)
    for c in a.columns:
        if pd.api.types.is_numeric_dtype(a[c]):
            assert ((a[c] - b[c]).abs() <= 1e-4 * b[c].abs().clip(lower=1)).all(), c
        else:
            assert (a[c].astype(str) == b[c].astype(str)).all(), c
