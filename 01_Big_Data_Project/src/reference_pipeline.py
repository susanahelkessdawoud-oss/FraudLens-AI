"""Reference (validation) implementation of the full pipeline in pandas + scikit-learn.

Why this file exists
--------------------
The project's primary implementation is the PySpark pipeline
(spark_processing.py -> spark_sql_analysis.py -> model_training.py).
This script re-implements the SAME definitions (config.py) with pandas and
scikit-learn so that results can be cross-checked: tests/test_consistency.py
compares the Spark outputs with these reference outputs. It writes files with
identical names and columns. When the Spark pipeline is run afterwards it
overwrites data/powerbi/ with Spark-generated files, and the reference copies
stay in reports/reference_results/.

Run:  python src/reference_pipeline.py [--skip-ml]
"""
import argparse
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

import config as C

REF_DIR = C.REPORTS_DIR / "reference_results"
THRESHOLDS = [round(0.01 * i, 2) for i in range(1, 100)]


def save(df, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, float_format="%.6f")


def load():
    t = time.time()
    df = pd.read_csv(C.RAW_CSV, dtype={"step": "int32", "type": "category", "amount": "float64",
                                       "nameOrig": "object", "oldbalanceOrg": "float64",
                                       "newbalanceOrig": "float64", "nameDest": "object",
                                       "oldbalanceDest": "float64", "newbalanceDest": "float64",
                                       "isFraud": "int8", "isFlaggedFraud": "int8"})
    assert len(df) == C.EXPECTED_ROWS
    df["type"] = df["type"].astype(str)
    df["split_digit"] = (df["nameOrig"].str[1:].astype("int64") % 10).astype("int8")
    df.drop(columns="nameOrig", inplace=True)
    df["dest_type"] = df["nameDest"].str[0]
    df["nameDest"] = df["nameDest"].astype("category")
    print(f"loaded {len(df):,} rows in {time.time() - t:.0f}s")
    return df


def derive(df):
    """Same derived columns as data_preprocessing.add_derived_columns."""
    df["day"] = ((df.step - 1) // 24 + 1).astype("int16")
    df["hour_of_day"] = ((df.step - 1) % 24).astype("int8")
    df["orig_balance_diff"] = df.oldbalanceOrg - df.newbalanceOrig
    df["dest_balance_diff"] = df.newbalanceDest - df.oldbalanceDest
    df["error_balance_orig"] = df.newbalanceOrig + df.amount - df.oldbalanceOrg
    df["error_balance_dest"] = df.oldbalanceDest + df.amount - df.newbalanceDest
    df["orig_emptied"] = ((df.oldbalanceOrg > 0) & (df.newbalanceOrig == 0)).astype("int8")
    df["dest_zero_both"] = ((df.oldbalanceDest == 0) & (df.newbalanceDest == 0) & (df.amount > 0)).astype("int8")
    df["orig_error_flag"] = (df.error_balance_orig.abs() > 0.01).astype("int8")
    df["dest_error_flag"] = (df.error_balance_dest.abs() > 0.01).astype("int8")
    df["is_large_amount"] = (df.amount > C.LARGE_TRANSFER_THRESHOLD).astype("int8")
    labels = [b[0] for b in C.AMOUNT_BUCKETS]
    edges = [b[1] for b in C.AMOUNT_BUCKETS] + [np.inf]
    df["amount_bucket"] = pd.cut(df.amount, bins=edges, labels=labels, right=False).astype(str)
    return df


def fraud_amt(d):
    return (d.amount * d.isFraud)


def sql_equivalents(df):
    """pandas versions of the Spark SQL queries q01..q12 (same output columns)."""
    r = {}
    n, f = len(df), int(df.isFraud.sum())
    r["q01_overall_kpis"] = pd.DataFrame([{
        "total_transactions": n, "total_amount": df.amount.sum(), "avg_amount": df.amount.mean(),
        "fraud_transactions": f, "legit_transactions": n - f, "fraud_rate_pct": 100 * f / n,
        "fraud_amount": fraud_amt(df).sum(), "flagged_transactions": int(df.isFlaggedFraud.sum())}])
    d = df.assign(fa=fraud_amt(df))
    g = d.groupby("type").agg(txn_count=("amount", "size"), total_amount=("amount", "sum"),
                              avg_amount=("amount", "mean"), fraud_count=("isFraud", "sum"),
                              fraud_amount=("fa", "sum")).reset_index()
    g["fraud_count"] = g.fraud_count.astype("int64")  # isFraud is int8: 100 * int8 overflowed for small groups
    g["fraud_rate_pct"] = 100 * g.fraud_count / g.txn_count
    g["share_of_all_fraud_pct"] = 100 * g.fraud_count / f
    r["q02_by_type"] = g[["type", "txn_count", "total_amount", "avg_amount", "fraud_count", "fraud_rate_pct",
                          "fraud_amount", "share_of_all_fraud_pct"]].sort_values("txn_count", ascending=False)
    g = d.groupby("step").agg(day=("day", "min"), hour_of_day=("hour_of_day", "min"),
                              txn_count=("amount", "size"), total_amount=("amount", "sum"),
                              fraud_count=("isFraud", "sum"), fraud_amount=("fa", "sum")).reset_index()
    g["fraud_count"] = g.fraud_count.astype("int64")  # isFraud is int8: 100 * int8 overflowed for small groups
    g["fraud_rate_pct"] = 100 * g.fraud_count / g.txn_count
    r["q03_by_step"] = g
    for key, col in [("q04_by_hour", "hour_of_day"), ("q05_by_day", "day"), ("q06_by_amount_bucket", "amount_bucket"),
                     ("q10_dest_type", "dest_type")]:
        aggs = dict(txn_count=("amount", "size"), fraud_count=("isFraud", "sum"))
        if key == "q05_by_day":
            aggs = dict(txn_count=("amount", "size"), total_amount=("amount", "sum"), fraud_count=("isFraud", "sum"))
        g = df.groupby(col).agg(**aggs).reset_index().sort_values(col)
        g["fraud_count"] = g.fraud_count.astype("int64")  # isFraud is int8: 100 * int8 overflowed for small groups
        g["fraud_rate_pct"] = 100 * g.fraud_count / g.txn_count
        r[key] = g
    # q07 suspicious patterns - same expressions as the Spark SQL
    rows = []
    for label, cond in C.SUSPICIOUS_PATTERNS:
        mask = df.eval(cond.replace(" = ", " == ").replace(" AND ", " and "))
        mt, mf = int(mask.sum()), int(df.isFraud[mask].sum())
        rows.append({"pattern": label, "matching_txns": mt, "matching_fraud": mf,
                     "fraud_rate_pct": 100 * mf / mt if mt else None, "fraud_coverage_pct": 100 * mf / f})
    r["q07_suspicious_patterns"] = pd.DataFrame(rows).sort_values("pattern")
    r["q08_flagged_vs_actual"] = (df.groupby(["isFlaggedFraud", "isFraud"]).size()
                                  .reset_index(name="txn_count"))
    fp = df[df.type.isin(C.FRAUD_PRONE_TYPES)]
    r["q09_fraud_amount_stats"] = fp.groupby("isFraud").amount.agg(
        txn_count="size", avg_amount="mean", min_amount="min", max_amount="max",
        median_amount_approx="median").reset_index()
    # q11 join: destination aggregate joined back to the transactions
    dest = df.groupby("nameDest", observed=True).agg(n_received=("isFraud", "size"),
                                                     fraud_received=("isFraud", "sum")).reset_index()
    j = df[["nameDest", "isFraud"]].merge(dest[dest.fraud_received > 0], on="nameDest", how="inner")
    r["q11_join_destination_concentration"] = (j.groupby("fraud_received")
        .agg(destination_accounts=("nameDest", "nunique"), fraud_transactions=("isFraud", "sum")).reset_index())
    # q12 join with type benchmark
    bench = df.groupby("type").amount.mean().rename("type_avg_amount").reset_index()
    j = df[["type", "amount", "isFraud"]].merge(bench, on="type")
    big = j.amount > 10 * j.type_avg_amount
    r["q12_join_type_benchmark"] = (j.assign(o=big.astype(int), of=(big & (j.isFraud == 1)).astype(int))
        .groupby("type").agg(txn_over_10x_type_avg=("o", "sum"), fraud_over_10x_type_avg=("of", "sum"),
                             fraud_total=("isFraud", "sum")).reset_index())
    for k, v in r.items():
        save(v, REF_DIR / f"{k}.csv")
    return r


CORR_COLUMNS = ["amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest",
                "orig_balance_diff", "dest_balance_diff", "error_balance_orig", "error_balance_dest",
                "hour_of_day", "isFraud"]


def eda_aggregates(df, out):
    fp = df[df.type.isin(C.FRAUD_PRONE_TYPES)]
    hist = (df.assign(log10_bin=np.floor(np.log10(df.amount + 1) * 4) / 4)
              .groupby(["log10_bin", "isFraud"]).size().reset_index(name="count"))
    save(hist, out / "amount_hist.csv")
    g = df.groupby(["type", "isFraud"])
    bal = g.agg(txn_count=("amount", "size"), avg_amount=("amount", "mean"),
                avg_oldbalanceOrg=("oldbalanceOrg", "mean"), avg_orig_balance_diff=("orig_balance_diff", "mean"),
                avg_dest_balance_diff=("dest_balance_diff", "mean"), pct_orig_emptied=("orig_emptied", "mean"),
                pct_dest_zero_both=("dest_zero_both", "mean"), pct_orig_error=("orig_error_flag", "mean"),
                pct_dest_error=("dest_error_flag", "mean")).reset_index()
    for c in ["pct_orig_emptied", "pct_dest_zero_both", "pct_orig_error", "pct_dest_error"]:
        bal[c] *= 100
    save(bal, out / "balance_patterns.csv")
    cm = fp[CORR_COLUMNS].astype("float64").corr()
    save(cm.stack().reset_index().set_axis(["feature_x", "feature_y", "corr"], axis=1), out / "corr_matrix.csv")
    legit = fp[fp.isFraud == 0].sample(n=20000, random_state=C.SEED)
    sample = pd.concat([fp[fp.isFraud == 1], legit])[["type", "amount", "oldbalanceOrg", "newbalanceOrig",
                                                       "oldbalanceDest", "newbalanceDest", "error_balance_orig",
                                                       "error_balance_dest", "isFraud"]]
    save(sample, out / "sample_points.csv")
    return bal


def powerbi_exports(df, r, bal, out):
    fact = (df.groupby(["step", "type", "isFraud", "isFlaggedFraud", "amount_bucket", "dest_type"], observed=True)
              .agg(txn_count=("amount", "size"), total_amount=("amount", "sum"),
                   sum_oldbalanceOrg=("oldbalanceOrg", "sum"), sum_newbalanceOrig=("newbalanceOrig", "sum"),
                   sum_oldbalanceDest=("oldbalanceDest", "sum"), sum_newbalanceDest=("newbalanceDest", "sum"),
                   orig_emptied_count=("orig_emptied", "sum"), orig_error_count=("orig_error_flag", "sum"),
                   dest_zero_both_count=("dest_zero_both", "sum")).reset_index())
    save(fact, out / "fact_transactions_agg.csv")
    dt = df[["step", "day", "hour_of_day"]].drop_duplicates().sort_values("step")
    dt["week"] = (dt.day - 1) // 7 + 1
    save(dt, out / "dim_time.csv")
    save(pd.DataFrame([(t, i + 1, int(t in C.FRAUD_PRONE_TYPES)) for i, t in enumerate(C.TRANSACTION_TYPES)],
                      columns=["type", "type_order", "is_fraud_prone"]), out / "dim_type.csv")
    save(pd.DataFrame([(l, i + 1, float(lo), None if hi == np.inf else float(hi))
                       for i, (l, lo, hi) in enumerate(C.AMOUNT_BUCKETS)],
                      columns=["amount_bucket", "bucket_order", "lower_bound", "upper_bound"]),
         out / "dim_amount_bucket.csv")
    save(pd.DataFrame([(0, "Legitimate"), (1, "Fraud")], columns=["isFraud", "fraud_status"]),
         out / "dim_fraud_status.csv")
    fr = (df[df.isFraud == 1].sort_values(["step", "amount", "type"], ascending=[True, False, True])
            .reset_index(drop=True))
    fr.insert(0, "fraud_id", np.arange(1, len(fr) + 1))
    save(fr[["fraud_id", "step", "day", "hour_of_day", "type", "amount", "amount_bucket", "oldbalanceOrg",
             "newbalanceOrig", "oldbalanceDest", "newbalanceDest", "orig_balance_diff", "dest_balance_diff",
             "error_balance_orig", "error_balance_dest", "orig_emptied", "dest_zero_both", "isFlaggedFraud"]],
         out / "fraud_transactions.csv")
    save(r["q01_overall_kpis"], out / "kpi_summary.csv")
    save(r["q02_by_type"], out / "type_summary.csv")
    save(r["q03_by_step"], out / "time_summary.csv")
    save(r["q07_suspicious_patterns"], out / "suspicious_patterns.csv")
    save(r["q11_join_destination_concentration"], out / "dest_fraud_concentration.csv")
    save(bal, out / "balance_patterns.csv")


# ------------------------------------------------------------------ ML
def ml_frame(df):
    d = df[df.type.isin(C.FRAUD_PRONE_TYPES)].copy()
    d["is_transfer"] = (d.type == "TRANSFER").astype("int8")
    d["amount_to_orig_balance"] = d.amount / (d.oldbalanceOrg + 1.0)
    d["split"] = np.where(d.split_digit.isin(C.TRAIN_DIGITS), "train",
                          np.where(d.split_digit.isin(C.VALID_DIGITS), "validation", "test"))
    return d


def make_model(name):
    if name == "Logistic Regression":
        return make_pipeline(StandardScaler(), LogisticRegression(C=100.0, max_iter=1000))
    if name == "Decision Tree":
        return DecisionTreeClassifier(max_depth=10, min_samples_leaf=20, random_state=C.SEED)
    if name == "Random Forest":
        return RandomForestClassifier(n_estimators=50, max_depth=12, max_samples=0.5, max_features="sqrt",
                                      n_jobs=-1, random_state=C.SEED)
    if name == "Gradient Boosting":
        return HistGradientBoostingClassifier(max_iter=60, max_depth=5, learning_rate=0.1,
                                              early_stopping=False, random_state=C.SEED)
    raise ValueError(name)


def counts_at(y, p, t):
    pred = p >= t
    tp = int((pred & (y == 1)).sum()); fp = int((pred & (y == 0)).sum())
    fn = int(((~pred) & (y == 1)).sum()); tn = int(len(y) - tp - fp - fn)
    pr = tp / (tp + fp) if tp + fp else 0.0
    rc = tp / (tp + fn) if tp + fn else 0.0
    return {"threshold": t, "tp": tp, "fp": fp, "tn": tn, "fn": fn, "accuracy": (tp + tn) / len(y),
            "precision": pr, "recall": rc, "f1": 2 * pr * rc / (pr + rc) if pr + rc else 0.0,
            "fpr": fp / (fp + tn) if fp + tn else 0.0}


def curve(y, p):
    # sort once, then count with searchsorted: fast for 99 thresholds
    pos = np.sort(p[y == 1]); neg = np.sort(p[y == 0])
    out = []
    for t in THRESHOLDS:
        tp = len(pos) - np.searchsorted(pos, t, side="left")
        fp = len(neg) - np.searchsorted(neg, t, side="left")
        out.append(counts_at_from(tp, fp, len(pos), len(neg), t))
    return out


def counts_at_from(tp, fp, P, N, t):
    tp, fp = int(tp), int(fp); fn, tn = P - tp, N - fp
    pr = tp / (tp + fp) if tp + fp else 0.0
    rc = tp / P if P else 0.0
    return {"threshold": t, "tp": tp, "fp": fp, "tn": tn, "fn": fn, "accuracy": (tp + tn) / (P + N),
            "precision": pr, "recall": rc, "f1": 2 * pr * rc / (pr + rc) if pr + rc else 0.0, "fpr": fp / N}


def run_ml(df, out):
    d = ml_frame(df)
    tr, va, te = (d[d.split == s] for s in ("train", "validation", "test"))
    sizes = {s: {int(k): int(v) for k, v in x.isFraud.value_counts().items()}
             for s, x in [("train", tr), ("validation", va), ("test", te)]}
    assert sum(sum(v.values()) for v in sizes.values()) == len(d)
    n0, n1 = sizes["train"][0], sizes["train"][1]
    w_pos, w_neg = (n0 + n1) / (2 * n1), (n0 + n1) / (2 * n0)
    sw = np.where(tr.isFraud == 1, w_pos, w_neg)
    print("split sizes", sizes, "weights", w_pos, w_neg)
    mdir = C.MODELS_DIR / "reference"
    mdir.mkdir(parents=True, exist_ok=True)
    metric_rows, curve_rows, fi_rows, res = [], [], [], {}

    def fit(name, feats):
        m = make_model(name)
        kw = {"logisticregression__sample_weight": sw} if name == "Logistic Regression" else {"sample_weight": sw}
        m.fit(tr[feats].values, tr.isFraud.values, **kw)
        return m

    def proba(m, x, feats):
        return m.predict_proba(x[feats].values)[:, 1]

    for fset, feats in [("full", C.FULL_FEATURES), ("no_balance", C.NO_BALANCE_FEATURES)]:
      for name in C.MODEL_NAMES:
        t = time.time()
        m = fit(name, feats)
        pv, pt, ptr = proba(m, va, feats), proba(m, te, feats), proba(m, tr, feats)
        yv, yt, ytr = va.isFraud.values, te.isFraud.values, tr.isFraud.values
        thr = max(curve(yv, pv), key=lambda x: x["f1"])["threshold"]
        aucs = {"roc_auc": roc_auc_score(yt, pt), "pr_auc": average_precision_score(yt, pt)}
        val_ap, tr_ap = average_precision_score(yv, pv), average_precision_score(ytr, ptr)
        for tt, th in [("default_0.5", 0.5), ("tuned_on_validation", thr)]:
            mm = counts_at(yt, pt, th)
            metric_rows.append({"model": name, "feature_set": fset, "split": "test", "threshold_type": tt,
                                **{k: mm[k] for k in ["threshold", "accuracy", "precision", "recall", "f1"]},
                                **aucs, **{k: mm[k] for k in ["tp", "fp", "tn", "fn"]},
                                "train_pr_auc": tr_ap, "validation_pr_auc": val_ap})
        for c in curve(yt, pt):
            curve_rows.append({"model": name, "feature_set": fset, "threshold": c["threshold"],
                               "precision": c["precision"], "recall": c["recall"], "fpr": c["fpr"],
                               "tpr": c["recall"]})
        if name == "Logistic Regression":
            vals = np.abs(m[-1].coef_[0])
        elif name == "Gradient Boosting":
            s = va.sample(n=200_000, random_state=C.SEED)
            vals = permutation_importance(m, s[feats].values, s.isFraud.values, scoring="average_precision",
                                          n_repeats=3, random_state=C.SEED, n_jobs=1).importances_mean
            vals = np.clip(vals, 0, None)
        else:
            vals = m.feature_importances_
        vals = vals / (vals.sum() or 1)
        order = np.argsort(-vals)
        fi_rows += [{"model": name, "feature_set": fset, "feature": feats[i], "importance": float(vals[i]),
                     "rank": r + 1} for r, i in enumerate(order)]
        suffix = "" if fset == "full" else "_no_balance"
        joblib.dump(m, mdir / f"{name.lower().replace(' ', '_')}{suffix}.joblib", compress=3)
        res[(fset, name)] = {"model": m, "thr": thr, "val_ap": val_ap}
        print(f"[{fset}] {name}: thr={thr} val_AP={val_ap:.4f} train_AP={tr_ap:.4f} test_AP={aucs['pr_auc']:.4f} "
              f"test@thr={ {k: round(v, 4) for k, v in counts_at(yt, pt, thr).items()} } ({time.time() - t:.0f}s)",
              flush=True)

    best = max(C.MODEL_NAMES, key=lambda n: res[("full", n)]["val_ap"])
    best_nb = max(C.MODEL_NAMES, key=lambda n: res[("no_balance", n)]["val_ap"])
    shutil.copy(mdir / f"{best.lower().replace(' ', '_')}.joblib", mdir / "best_model.joblib")
    res[best] = res[("full", best)]
    # reload check
    rel = joblib.load(mdir / "best_model.joblib")
    assert np.allclose(rel.predict_proba(te[C.FULL_FEATURES].values)[:, 1],
                       res[best]["model"].predict_proba(te[C.FULL_FEATURES].values)[:, 1])
    # predictions vs actual by type
    pt = res[best]["model"].predict_proba(te[C.FULL_FEATURES].values)[:, 1]
    pbt = (te.assign(predicted=(pt >= res[best]["thr"]).astype(int), actual=te.isFraud.astype(int))
             .groupby(["type", "actual", "predicted"]).size().reset_index(name="count"))
    pbt["model"] = best
    mt = pd.DataFrame(metric_rows)
    save(mt, out / "model_metrics.csv")
    cm = []
    for _, r in mt[mt.threshold_type == "tuned_on_validation"].iterrows():
        cm += [(r.model, r.feature_set, "Fraud", "Fraud", r.tp), (r.model, r.feature_set, "Legitimate", "Fraud", r.fp),
               (r.model, r.feature_set, "Legitimate", "Legitimate", r.tn),
               (r.model, r.feature_set, "Fraud", "Legitimate", r.fn)]
    save(pd.DataFrame(cm, columns=["model", "feature_set", "actual_label", "predicted_label", "count"]),
         out / "confusion_matrix.csv")
    save(pd.DataFrame(fi_rows), out / "feature_importance.csv")
    save(pd.DataFrame(curve_rows), out / "model_curves.csv")
    save(pbt, out / "predictions_by_type.csv")
    card = {"best_model": best, "selection_metric": "validation PR-AUC (average precision)",
            "threshold": res[best]["thr"], "features": C.FULL_FEATURES,
            "best_model_no_balance_features": best_nb,
            "threshold_no_balance": res[("no_balance", best_nb)]["thr"],
            "no_balance_features": C.NO_BALANCE_FEATURES,
            "class_weights": {"w_pos": w_pos, "w_neg": w_neg}, "split_sizes": sizes,
            "implementation": "scikit-learn reference run"}
    json.dump(card, open(mdir / "model_card.json", "w"), indent=2)
    print(json.dumps(card, indent=2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-ml", action="store_true")
    ap.add_argument("--ml-only", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    df = derive(load())
    if not a.ml_only:
        r = sql_equivalents(df)
        bal = eda_aggregates(df, C.EDA_DIR)
        powerbi_exports(df, r, bal, C.POWERBI_DIR)
        print(f"analytics done {time.time() - t0:.0f}s", flush=True)
    if not a.skip_ml:
        run_ml(df, C.POWERBI_DIR)
    # keep a reference copy of every Power BI table
    for p in C.POWERBI_DIR.glob("*.csv"):
        shutil.copy(p, REF_DIR / f"powerbi_{p.name}")
    print(f"total {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
