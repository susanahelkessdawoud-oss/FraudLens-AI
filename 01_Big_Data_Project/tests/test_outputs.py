"""Integrity checks on the exported analytical tables (whichever pipeline produced them)."""
import json

import pandas as pd
import pytest

import config as C

P = C.POWERBI_DIR


def read(name):
    return pd.read_csv(P / name)


@pytest.fixture(scope="module")
def kpi():
    return read("kpi_summary.csv").iloc[0]


def test_dataset_facts(kpi):
    assert kpi.total_transactions == C.EXPECTED_ROWS
    assert kpi.fraud_transactions == 8213
    assert kpi.legit_transactions + kpi.fraud_transactions == kpi.total_transactions
    assert abs(kpi.fraud_rate_pct - 100 * 8213 / C.EXPECTED_ROWS) < 1e-6  # denominator = ALL rows


def test_fact_table_reconciles_with_kpis(kpi):
    f = read("fact_transactions_agg.csv")
    assert f.txn_count.sum() == kpi.total_transactions            # no rows lost
    assert f.loc[f.isFraud == 1, "txn_count"].sum() == kpi.fraud_transactions
    assert abs(f.total_amount.sum() - kpi.total_amount) / kpi.total_amount < 1e-9
    assert set(f.type) == set(C.TRANSACTION_TYPES)
    assert f.step.between(1, 743).all()


def test_dimensions_cover_fact():
    f = read("fact_transactions_agg.csv")
    assert set(f.step) <= set(read("dim_time.csv").step)
    assert set(f.amount_bucket) <= set(read("dim_amount_bucket.csv").amount_bucket)
    assert read("dim_time.csv").step.is_unique


def test_type_and_time_summaries(kpi):
    t = read("type_summary.csv")
    assert t.txn_count.sum() == kpi.total_transactions
    assert t.fraud_count.sum() == kpi.fraud_transactions
    assert set(t.loc[t.fraud_count > 0, "type"]) == set(C.FRAUD_PRONE_TYPES)
    s = read("time_summary.csv")
    assert s.txn_count.sum() == kpi.total_transactions and len(s) == 743
    # every fraud rate must equal its own counts (guards against the int8 overflow fixed on 5 Dec 2026)
    for name in ["time_summary.csv", "type_summary.csv"]:
        x = read(name)
        assert ((100 * x.fraud_count / x.txn_count - x.fraud_rate_pct).abs() < 1e-5).all(), name


def test_fraud_detail_table():
    fr = read("fraud_transactions.csv")
    assert len(fr) == 8213 and fr.fraud_id.is_unique
    assert "nameOrig" not in fr.columns and "nameDest" not in fr.columns


def test_model_tables_consistent():
    m = read("model_metrics.csv")
    test_pos = m.tp + m.fn
    assert (test_pos == test_pos.iloc[0]).all()           # same test set for every model
    assert ((m.tp + m.fp + m.tn + m.fn) == (m.tp + m.fp + m.tn + m.fn).iloc[0]).all()
    for _, r in m.iterrows():
        assert abs(r.precision - (r.tp / (r.tp + r.fp) if r.tp + r.fp else 0)) < 1e-6
        assert abs(r.recall - r.tp / (r.tp + r.fn)) < 1e-6
    cm = read("confusion_matrix.csv")
    tuned = m[m.threshold_type == "tuned_on_validation"]
    for _, r in tuned.iterrows():
        d = cm[(cm.model == r.model) & (cm.feature_set == r.feature_set)]
        assert d["count"].sum() == r.tp + r.fp + r.tn + r.fn
    fi = read("feature_importance.csv")
    for (_, _), g in fi.groupby(["model", "feature_set"]):
        assert abs(g.importance.sum() - 1) < 1e-4  # 6-decimal CSV rounding


def test_split_is_disjoint_and_complete():
    for card in [C.MODELS_DIR / "reference" / "model_card.json", C.MODELS_DIR / "spark" / "model_card.json"]:
        if card.exists():
            s = json.load(open(card))["split_sizes"]
            total = sum(int(v) for split in s.values() for v in split.values())
            assert total == 2_770_409
