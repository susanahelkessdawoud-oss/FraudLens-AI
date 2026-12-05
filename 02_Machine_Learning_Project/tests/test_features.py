"""Feature-contract tests for the shared feature module (used by the ML notebook AND the Streamlit app).

* Destination history uses strictly EARLIER steps (same-step rows excluded: their order within the hour is unknown)
  and all transaction types, and never the label.
* The keyed (nameDest, step) table equals a brute-force computation.
* If the Spark export dest_step_history.parquet exists (Big Data notebook §11c), it must equal the Python table.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "02_Machine_Learning_Project" / "Source_Code"))
from fraud_assistant import features as FE  # noqa: E402
from fraud_assistant import modeling as MD  # noqa: E402


def _random_transactions(n=400, seed=0):
    rng = np.random.default_rng(seed)
    return pd.DataFrame({
        "step": rng.integers(1, 30, n), "type": rng.choice(FE.ALL_TYPES, n),
        "amount": rng.gamma(2, 5000, n).round(2), "nameOrig": [f"C{i}" for i in range(n)],
        "oldbalanceOrg": rng.gamma(2, 8000, n).round(2), "newbalanceOrig": 0.0,
        "nameDest": rng.choice([f"D{i}" for i in range(25)], n),
        "oldbalanceDest": rng.gamma(2, 8000, n).round(2), "newbalanceDest": rng.gamma(2, 8000, n).round(2),
        "isFraud": rng.integers(0, 2, n), "isFlaggedFraud": 0})


def _brute_force(df):
    rows = []
    for i, r in df.iterrows():
        past = df[(df.nameDest == r.nameDest) & (df.step < r.step)]
        rows.append((len(past), past.amount.sum(), past.step.max() if len(past) else np.nan))
    return pd.DataFrame(rows, columns=FE.HISTORY_COLUMNS, index=df.index)


def test_history_equals_brute_force_earlier_steps_only():
    df = _random_transactions()
    got = FE.destination_history(df)
    exp = _brute_force(df)
    pd.testing.assert_frame_equal(got[FE.HISTORY_COLUMNS].astype(float), exp.astype(float), check_dtype=False)


def test_history_ignores_labels():
    df = _random_transactions()
    a = FE.destination_history(df)
    b = FE.destination_history(df.assign(isFraud=1 - df.isFraud))
    pd.testing.assert_frame_equal(a, b)


def test_same_step_rows_are_not_history():
    df = pd.DataFrame({"step": [5, 5, 6], "type": "TRANSFER", "amount": [10.0, 20.0, 30.0], "nameDest": "D1"})
    h = FE.destination_history(df)
    assert list(h.dest_prior_txn_count) == [0, 0, 2]


def test_features_exclude_labels_and_identifiers():
    assert not {"isFraud", "isFlaggedFraud", "nameOrig", "nameDest", "step"} & set(FE.FEATURES)
    X = FE.build_features(_random_transactions())
    assert list(X.columns) == FE.FEATURES


def test_split_is_by_account_and_deterministic():
    names = pd.Series([f"C{i}" for i in range(1000)])
    d1, d2 = FE.split_digit(names), FE.split_digit(names)
    assert (d1 == d2).all()
    labels = FE.split_label(d1)
    assert set(labels) == {"train", "validation", "test"}


def test_band_lift_rule_returns_upper_when_no_band_qualifies():
    y = np.r_[np.ones(10), np.zeros(990)]
    s = np.r_[np.full(10, 0.99), np.linspace(0, 0.5, 990)]
    assert MD.threshold_for_band_lift(y, s, upper=0.9, min_lift=5, min_frauds=5) == 0.9


def test_spark_history_export_matches_python_if_present():
    pq = ROOT / "04_Datasets_and_Artifacts" / "Processed_Datasets" / "dest_step_history.parquet"
    raw = ROOT / "01_Big_Data_Project" / "data" / "raw" / "PS_20174392719_1491204439457_log.csv"
    if not pq.exists() or not raw.exists():
        pytest.skip("Spark export dest_step_history.parquet not produced yet (run notebook 01 §11c in Colab)")
    spark = pd.read_parquet(pq)
    sample_dest = spark.nameDest.drop_duplicates().sample(500, random_state=0)
    df = pd.read_csv(raw, usecols=["step", "type", "amount", "nameDest"])
    py = FE.destination_step_history(df[df.nameDest.isin(sample_dest)])
    m = py.merge(spark, on=["nameDest", "step"], suffixes=("", "_spark"))
    assert len(m) == len(py)
    for c in FE.HISTORY_COLUMNS:
        assert np.allclose(m[c].fillna(-1), m[c + "_spark"].fillna(-1))
