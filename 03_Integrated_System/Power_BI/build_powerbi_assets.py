"""Generates the Power BI assets from the exported tables in 04_Datasets_and_Artifacts/Dashboard_Data/.

Writes: power_query.m, fraud_theme.json, expected_values.md (next to this script)
Run:    python 03_Integrated_System/Power_BI/build_powerbi_assets.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1] / "01_Big_Data_Project"          # Big Data project (Spark outputs, config)
sys.path.insert(0, str(ROOT / "src"))
import pandas as pd  # noqa: E402

import config as C  # noqa: E402

OUT = HERE
D = C.POWERBI_DIR

# ----------------------------------------------------------- Power Query (M)
TYPES = {
    "fact_transactions_agg": {"step": "Int64.Type", "type": "type text", "isFraud": "Int64.Type",
                              "isFlaggedFraud": "Int64.Type", "amount_bucket": "type text", "dest_type": "type text",
                              "txn_count": "Int64.Type", "total_amount": "type number",
                              "sum_oldbalanceOrg": "type number", "sum_newbalanceOrig": "type number",
                              "sum_oldbalanceDest": "type number", "sum_newbalanceDest": "type number",
                              "orig_emptied_count": "Int64.Type", "orig_error_count": "Int64.Type",
                              "dest_zero_both_count": "Int64.Type"},
    "dim_time": {"step": "Int64.Type", "day": "Int64.Type", "hour_of_day": "Int64.Type", "week": "Int64.Type"},
    "dim_type": {"type": "type text", "type_order": "Int64.Type", "is_fraud_prone": "Int64.Type"},
    "dim_amount_bucket": {"amount_bucket": "type text", "bucket_order": "Int64.Type",
                          "lower_bound": "type number", "upper_bound": "type number"},
    "dim_fraud_status": {"isFraud": "Int64.Type", "fraud_status": "type text"},
    "fraud_transactions": {"fraud_id": "Int64.Type", "step": "Int64.Type", "day": "Int64.Type",
                           "hour_of_day": "Int64.Type", "type": "type text", "amount": "type number",
                           "amount_bucket": "type text", "oldbalanceOrg": "type number",
                           "newbalanceOrig": "type number", "oldbalanceDest": "type number",
                           "newbalanceDest": "type number", "orig_balance_diff": "type number",
                           "dest_balance_diff": "type number", "error_balance_orig": "type number",
                           "error_balance_dest": "type number", "orig_emptied": "Int64.Type",
                           "dest_zero_both": "Int64.Type", "isFlaggedFraud": "Int64.Type"},
    "suspicious_patterns": {"pattern": "type text", "matching_txns": "Int64.Type", "matching_fraud": "Int64.Type",
                            "fraud_rate_pct": "type number", "fraud_coverage_pct": "type number"},
    "balance_patterns": {"type": "type text", "isFraud": "Int64.Type", "txn_count": "Int64.Type",
                         "avg_amount": "type number", "avg_oldbalanceOrg": "type number",
                         "avg_orig_balance_diff": "type number", "avg_dest_balance_diff": "type number",
                         "pct_orig_emptied": "type number", "pct_dest_zero_both": "type number",
                         "pct_orig_error": "type number", "pct_dest_error": "type number"},
    "model_metrics": {"model": "type text", "feature_set": "type text", "split": "type text",
                      "threshold_type": "type text", "threshold": "type number", "accuracy": "type number",
                      "precision": "type number", "recall": "type number", "f1": "type number",
                      "roc_auc": "type number", "pr_auc": "type number", "tp": "Int64.Type", "fp": "Int64.Type",
                      "tn": "Int64.Type", "fn": "Int64.Type", "train_pr_auc": "type number",
                      "validation_pr_auc": "type number"},
    "confusion_matrix": {"model": "type text", "feature_set": "type text", "actual_label": "type text",
                         "predicted_label": "type text", "count": "Int64.Type"},
    "feature_importance": {"model": "type text", "feature_set": "type text", "feature": "type text",
                           "importance": "type number", "rank": "Int64.Type"},
    "model_curves": {"model": "type text", "feature_set": "type text", "threshold": "type number",
                     "precision": "type number", "recall": "type number", "fpr": "type number", "tpr": "type number"},
    "predictions_by_type": {"type": "type text", "actual": "Int64.Type", "predicted": "Int64.Type",
                            "count": "Int64.Type", "model": "type text"},
    # ---- Machine Learning project (final scikit-learn model): written by 02_Machine_Learning.ipynb section 08
    "ml_model_comparison": {"algorithm": "type text", "version": "type text", "selected": "type logical",
                            "val_PR_AUC": "type number", "val_ROC_AUC": "type number", "threshold(F1-opt)": "type number",
                            "val_precision": "type number", "val_recall": "type number", "val_F1": "type number",
                            "val_FPR": "type number", "FN": "Int64.Type", "FP": "Int64.Type", "recall@0.5": "type number",
                            "precision@0.5": "type number", "fit_s (1.94M rows)": "type number", "score_ms_per_1k": "type number"},
    "ml_cross_validation": {"algorithm": "type text", "version": "type text", "cv_PR_AUC_mean": "type number",
                            "cv_PR_AUC_std": "type number", "cv_ROC_AUC_mean": "type number",
                            "mean_fit_s_per_fold": "type number", "total_s": "type number"},
    "ml_final_test_metrics": {"model": "type text", "split": "type text", "accuracy": "type number", "precision": "type number",
                              "recall": "type number", "f1": "type number", "fpr": "type number", "roc_auc": "type number",
                              "pr_auc": "type number", "tp": "Int64.Type", "fp": "Int64.Type", "fn": "Int64.Type", "tn": "Int64.Type"},
    "ml_confusion_matrix": {"actual_label": "type text", "predicted_label": "type text", "count": "Int64.Type"},
    "ml_risk_tiers": {"tier": "type text", "score_range": "type text", "transactions": "Int64.Type", "actual_fraud": "Int64.Type",
                      "false_alarms": "Int64.Type", "precision_in_tier": "type number", "share_of_all_fraud": "type number",
                      "cumulative_recall": "type number", "investigations_needed_cumulative": "Int64.Type", "tier_order": "Int64.Type"},
    "ml_shap_importance": {"feature": "type text", "mean_abs_SHAP": "type number", "rank": "Int64.Type"},
    "ml_test_predictions_agg": {"step": "Int64.Type", "type": "type text", "tier": "type text", "outcome": "type text",
                                "transactions": "Int64.Type", "amount": "type number", "fraud": "Int64.Type"},
}


def power_query():
    parts = ['// Power Query (M) for every table. In Power BI Desktop:',
             '// 1) Home > Transform data > New Parameter: name = DataFolder, type = Text,',
             '//    value = full path of 04_Datasets_and_Artifacts\\Dashboard_Data WITH a trailing backslash, e.g. G:\\My Drive\\Payment_Fraud_Investigation_Assistant\\04_Datasets_and_Artifacts\\Dashboard_Data\\',
             '// 2) Home > New Source > Blank Query > Advanced Editor, paste ONE block below,',
             '//    then rename the query to the name in the comment above the block.',
             '// Types are set with culture "en-US" so decimals parse correctly on any Windows locale.', '']
    for t, cols in TYPES.items():
        # verify the columns really exist in the exported file
        if not (D / f"{t}.csv").exists():
            print("skipping (not produced yet):", t); continue
        hdr = list(pd.read_csv(D / f"{t}.csv", nrows=0).columns)
        assert hdr == list(cols), (t, hdr)
        type_list = ", ".join(f'{{"{c}", {ty}}}' for c, ty in cols.items())
        parts.append(f"// ===== Query name: {t}\nlet\n"
                     f'    Source = Csv.Document(File.Contents(DataFolder & "{t}.csv"), '
                     f'[Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),\n'
                     f"    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),\n"
                     f'    Typed = Table.TransformColumnTypes(Promoted, {{{type_list}}}, "en-US")\n'
                     f"in\n    Typed\n")
    (OUT / "power_query.m").write_text("\n".join(parts))


def theme():
    t = {"name": "Fraud Detection (validated palette)",
         "dataColors": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
         "background": "#ffffff", "foreground": "#191919", "tableAccent": "#257de0",
         "good": "#008a17", "neutral": "#f2a600", "bad": "#ec4647",
         "textClasses": {"title": {"fontFace": "Segoe UI Semibold", "fontSize": 13, "color": "#191919"},
                         "label": {"fontFace": "Segoe UI", "fontSize": 10, "color": "#666666"},
                         "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 26, "color": "#191919"}},
         "visualStyles": {"*": {"*": {"border": [{"show": False}],
                                      "background": [{"show": True, "color": {"solid": {"color": "#ffffff"}}}],
                                      "dropShadow": [{"show": False}]}},
                          "page": {"*": {"background": [{"color": {"solid": {"color": "#f4f6f9"}},
                                                         "transparency": 0}]}}}}
    (OUT / "fraud_theme.json").write_text(json.dumps(t, indent=2))


def expected_values():
    f = pd.read_csv(D / "fact_transactions_agg.csv")
    m = pd.read_csv(D / "model_metrics.csv")
    tot, fr = f.txn_count.sum(), f[f.isFraud == 1].txn_count.sum()
    amt, famt = f.total_amount.sum(), f[f.isFraud == 1].total_amount.sum()
    flag_fr = f[(f.isFlaggedFraud == 1) & (f.isFraud == 1)].txn_count.sum()
    rows = [("Total Transactions", f"{tot:,}"), ("Fraud Transactions", f"{fr:,}"),
            ("Legitimate Transactions", f"{tot - fr:,}"), ("Fraud Rate", f"{100 * fr / tot:.4f} %"),
            ("Total Transaction Amount", f"{amt:,.2f}"), ("Average Transaction Amount", f"{amt / tot:,.2f}"),
            ("Fraud Amount", f"{famt:,.2f}"), ("Fraud Amount Share", f"{100 * famt / amt:.4f} %"),
            ("Average Fraud Amount", f"{famt / fr:,.2f}"),
            ("Flagged Transactions", f"{f[f.isFlaggedFraud == 1].txn_count.sum():,}"),
            ("Flag Rule Recall", f"{100 * flag_fr / fr:.4f} %"),
            ("Origin Emptied %", f"{100 * f.orig_emptied_count.sum() / tot:.4f} %")]
    lines = ["# Expected values for the DAX measures", "",
             "Generated by `03_Integrated_System/Power_BI/build_powerbi_assets.py` from `04_Datasets_and_Artifacts/Dashboard_Data/`. With **no filters applied**, "
             "each Power BI card must show exactly these values. A mismatch means a wrong relationship, "
             "data type or measure.", "", "| Measure | Expected value (no filters) |", "|---|---|"]
    lines += [f"| {a} | {b} |" for a, b in rows]
    lines += ["", "## Per transaction type", "", "| type | Total Transactions | Fraud Transactions | Fraud Rate |",
              "|---|---|---|---|"]
    for t, g in f.groupby("type"):
        a, b = g.txn_count.sum(), g[g.isFraud == 1].txn_count.sum()
        lines.append(f"| {t} | {a:,} | {b:,} | {100 * b / a:.4f} % |")
    tuned = m[m.threshold_type == "tuned_on_validation"]
    lines += ["", "## Model page (threshold_type = tuned_on_validation)", "",
              "| model | feature_set | Precision | Recall | F1 | PR-AUC | Missed frauds (FN) | False alarms (FP) |",
              "|---|---|---|---|---|---|---|---|"]
    for _, r in tuned.iterrows():
        lines.append(f"| {r.model} | {r.feature_set} | {r.precision:.4f} | {r.recall:.4f} | {r.f1:.4f} | "
                     f"{r.pr_auc:.4f} | {int(r.fn)} | {int(r.fp)} |")
    ft = D / "ml_final_test_metrics.csv"
    if ft.exists():
        f2 = pd.read_csv(ft).iloc[0]; tr = pd.read_csv(D / "ml_risk_tiers.csv"); pa = pd.read_csv(D / "ml_test_predictions_agg.csv")
        g = lambda o: int(pa.loc[pa.outcome == o, "transactions"].sum())  # noqa: E731
        lines += ["", "## Machine Learning page (final model, untouched test split)", "",
                  f"Model: **{f2.model}**", "", "| Measure | Expected |", "|---|---|",
                  f"| ML Fraud Caught (TP) | {g('TP'):,} |", f"| ML False Alarms (FP) | {g('FP'):,} |",
                  f"| ML Missed Fraud (FN) | {g('FN'):,} |", f"| ML Fraud Recall | {f2.recall:.4f} |",
                  f"| ML Alert Precision | {f2.precision:.4f} |", f"| ML PR-AUC | {f2.pr_auc:.4f} |",
                  "", "| tier | transactions | actual fraud | false alarms | cumulative recall |", "|---|---|---|---|---|"]
        lines += [f"| {r.tier} | {r.transactions:,} | {r.actual_fraud:,} | {r.false_alarms:,} | {r.cumulative_recall:.4f} |"
                  for r in tr.itertuples()]
    (OUT / "expected_values.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    power_query()
    theme()
    expected_values()
    print("Power BI assets written to", OUT)
