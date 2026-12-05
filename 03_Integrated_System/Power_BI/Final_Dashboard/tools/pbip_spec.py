"""Single source of truth for the FraudLens AI Power BI project: tables, column types, relationships, measures.

Used by build_pbip.py (writes the TMDL semantic model + PBIR report) and validate_pbip.py (checks + KPI validation).
Every table is one of the CSV files the project already exports; nothing is invented.
"""

# ---------------------------------------------------------------- tables: name -> (relative CSV path, {column: type})
# types: int = Whole number (Int64), num = Decimal number, text = Text, bool = True/False
DASH = "Dashboard_Data"
TABLES = {
    # Big Data star schema (written by notebook 01 §11; values currently from the pandas reference pipeline)
    "fact_transactions_agg": (f"{DASH}\\fact_transactions_agg.csv", {
        "step": "int", "type": "text", "isFraud": "int", "isFlaggedFraud": "int", "amount_bucket": "text", "dest_type": "text",
        "txn_count": "int", "total_amount": "num", "sum_oldbalanceOrg": "num", "sum_newbalanceOrig": "num",
        "sum_oldbalanceDest": "num", "sum_newbalanceDest": "num", "orig_emptied_count": "int", "orig_error_count": "int",
        "dest_zero_both_count": "int"}),
    "dim_time": (f"{DASH}\\dim_time.csv", {"step": "int", "day": "int", "hour_of_day": "int", "week": "int"}),
    "dim_type": (f"{DASH}\\dim_type.csv", {"type": "text", "type_order": "int", "is_fraud_prone": "int"}),
    "dim_amount_bucket": (f"{DASH}\\dim_amount_bucket.csv", {"amount_bucket": "text", "bucket_order": "int", "lower_bound": "num", "upper_bound": "num"}),
    "dim_fraud_status": (f"{DASH}\\dim_fraud_status.csv", {"isFraud": "int", "fraud_status": "text"}),
    "fraud_transactions": (f"{DASH}\\fraud_transactions.csv", {
        "fraud_id": "int", "step": "int", "day": "int", "hour_of_day": "int", "type": "text", "amount": "num", "amount_bucket": "text",
        "oldbalanceOrg": "num", "newbalanceOrig": "num", "oldbalanceDest": "num", "newbalanceDest": "num", "orig_balance_diff": "num",
        "dest_balance_diff": "num", "error_balance_orig": "num", "error_balance_dest": "num", "orig_emptied": "int",
        "dest_zero_both": "int", "isFlaggedFraud": "int"}),
    "balance_patterns": (f"{DASH}\\balance_patterns.csv", {
        "type": "text", "isFraud": "int", "txn_count": "int", "avg_amount": "num", "avg_oldbalanceOrg": "num",
        "avg_orig_balance_diff": "num", "avg_dest_balance_diff": "num", "pct_orig_emptied": "num", "pct_dest_zero_both": "num",
        "pct_orig_error": "num", "pct_dest_error": "num"}),
    "suspicious_patterns": (f"{DASH}\\suspicious_patterns.csv", {
        "pattern": "text", "matching_txns": "int", "matching_fraud": "int", "fraud_rate_pct": "num", "fraud_coverage_pct": "num"}),
    "kpi_summary": (f"{DASH}\\kpi_summary.csv", {
        "total_transactions": "int", "total_amount": "num", "avg_amount": "num", "fraud_transactions": "int",
        "legit_transactions": "int", "fraud_rate_pct": "num", "fraud_amount": "num", "flagged_transactions": "int"}),
    # Machine Learning outputs (written by notebook 02 §08; untouched test split)
    "ml_model_comparison": (f"{DASH}\\ml_model_comparison.csv", {
        "algorithm": "text", "version": "text", "selected": "bool", "val_PR_AUC": "num", "val_ROC_AUC": "num", "threshold(F1-opt)": "num",
        "val_precision": "num", "val_recall": "num", "val_F1": "num", "val_FPR": "num", "FN": "int", "FP": "int",
        "recall@0.5": "num", "precision@0.5": "num", "fit_s (1.94M rows)": "num", "score_ms_per_1k": "num"}),
    "ml_cross_validation": (f"{DASH}\\ml_cross_validation.csv", {
        "algorithm": "text", "version": "text", "cv_PR_AUC_mean": "num", "cv_PR_AUC_std": "num", "cv_ROC_AUC_mean": "num",
        "mean_fit_s_per_fold": "num", "total_s": "num"}),
    "ml_final_test_metrics": (f"{DASH}\\ml_final_test_metrics.csv", {
        "model": "text", "split": "text", "accuracy": "num", "precision": "num", "recall": "num", "f1": "num", "fpr": "num",
        "roc_auc": "num", "pr_auc": "num", "tp": "int", "fp": "int", "fn": "int", "tn": "int"}),
    "ml_confusion_matrix": (f"{DASH}\\ml_confusion_matrix.csv", {"actual_label": "text", "predicted_label": "text", "count": "int"}),
    "ml_risk_tiers": (f"{DASH}\\ml_risk_tiers.csv", {
        "tier": "text", "score_range": "text", "transactions": "int", "actual_fraud": "int", "false_alarms": "int",
        "precision_in_tier": "num", "share_of_all_fraud": "num", "cumulative_recall": "num",
        "investigations_needed_cumulative": "int", "tier_order": "int"}),
    "ml_shap_importance": (f"{DASH}\\ml_shap_importance.csv", {"feature": "text", "mean_abs_SHAP": "num", "rank": "int"}),
    "ml_test_predictions_agg": (f"{DASH}\\ml_test_predictions_agg.csv", {
        "step": "int", "type": "text", "tier": "text", "outcome": "text", "transactions": "int", "amount": "num", "fraud": "int"}),
    # Investigation queue (unseen test transactions scored by the saved pipeline; account IDs removed in Power Query)
    "investigation_queue": ("Processed_Datasets\\investigation_queue.csv", {
        "transaction_ref": "text", "step": "int", "type": "text", "amount": "num", "nameOrig": "text", "oldbalanceOrg": "num",
        "newbalanceOrig": "num", "nameDest": "text", "oldbalanceDest": "num", "newbalanceDest": "num", "risk_score": "num",
        "tier": "text", "predicted_suspicious": "int", "reason_1": "text", "reason_2": "text", "reason_3": "text", "isFraud": "int"}),
}

# Columns renamed in Power Query (names with characters that make DAX/visual references fragile)
RENAMES = {"ml_model_comparison": {"threshold(F1-opt)": "threshold_F1_opt", "recall@0.5": "recall_at_0_5",
                                   "precision@0.5": "precision_at_0_5", "fit_s (1.94M rows)": "fit_seconds_1_94M_rows"}}
# Columns removed in Power Query (account identifiers are never shown in the dashboard)
REMOVED = {"investigation_queue": ["nameOrig", "nameDest"]}
# Columns added in Power Query: (name, type, M expression over the row)
ADDED = {
    "investigation_queue": [
        ("risk_band", "text", 'if [risk_score] >= 0.999 then "6. ≥ 0.999 (alert)" else if [risk_score] >= 0.5 then "5. 0.5 – 0.999" '
                              'else if [risk_score] >= 0.1 then "4. 0.1 – 0.5" else if [risk_score] >= 0.01 then "3. 0.01 – 0.1" '
                              'else if [risk_score] >= 0.001 then "2. 0.001 – 0.01" else "1. < 0.001"'),
        ("review_flag", "text", 'if [predicted_suspicious] = 1 then "Flagged for review" else "Not flagged"'),
        ("synthetic_label", "text", 'if [isFraud] = 1 then "Fraud (synthetic label)" else "Legitimate (synthetic label)"'),
    ],
    "ml_confusion_matrix": [
        ("actual_order", "int", 'if [actual_label] = "Fraud" then 1 else 2'),
        ("predicted_order", "int", 'if [predicted_label] = "Fraud" then 1 else 2'),
    ],
}
SORT_BY = {("dim_type", "type"): "type_order", ("dim_amount_bucket", "amount_bucket"): "bucket_order",
           ("ml_risk_tiers", "tier"): "tier_order", ("ml_confusion_matrix", "actual_label"): "actual_order",
           ("ml_confusion_matrix", "predicted_label"): "predicted_order"}
HIDDEN = {("fact_transactions_agg", c) for c in ["step", "type", "isFraud", "amount_bucket"]} | \
         {("fraud_transactions", c) for c in ["step", "type", "amount_bucket"]} | \
         {("ml_test_predictions_agg", c) for c in ["step", "type", "tier"]} | \
         {("investigation_queue", "step")} | {("balance_patterns", c) for c in ["type", "isFraud"]}

# ---------------------------------------------------------------- relationships: (from table, from column) -> (to table, to column)
# all many-to-one, single direction (dimension filters fact); no many-to-many, no bidirectional filters
RELATIONSHIPS = [
    ("fact_transactions_agg", "step", "dim_time", "step"),
    ("fact_transactions_agg", "type", "dim_type", "type"),
    ("fact_transactions_agg", "amount_bucket", "dim_amount_bucket", "amount_bucket"),
    ("fact_transactions_agg", "isFraud", "dim_fraud_status", "isFraud"),
    ("fraud_transactions", "step", "dim_time", "step"),
    ("fraud_transactions", "type", "dim_type", "type"),
    ("fraud_transactions", "amount_bucket", "dim_amount_bucket", "amount_bucket"),
    ("balance_patterns", "type", "dim_type", "type"),
    ("balance_patterns", "isFraud", "dim_fraud_status", "isFraud"),
    ("ml_test_predictions_agg", "step", "dim_time", "step"),
    ("ml_test_predictions_agg", "type", "dim_type", "type"),
    ("ml_test_predictions_agg", "tier", "ml_risk_tiers", "tier"),
    ("investigation_queue", "step", "dim_time", "step"),
    ("investigation_queue", "type", "dim_type", "type"),
    ("investigation_queue", "tier", "ml_risk_tiers", "tier"),
]

# ---------------------------------------------------------------- measures: home table -> [(name, DAX, format, display folder)]
F = "fact_transactions_agg"
P = "ml_test_predictions_agg"
M = "ml_final_test_metrics"
MEASURES = {
    F: [
        ("Total Transactions", f"SUM ( {F}[txn_count] )", "#,0", "1 Core KPIs"),
        ("Fraud Transactions", f"CALCULATE ( [Total Transactions], {F}[isFraud] = 1 )", "#,0", "1 Core KPIs"),
        ("Legitimate Transactions", f"CALCULATE ( [Total Transactions], {F}[isFraud] = 0 )", "#,0", "1 Core KPIs"),
        ("Fraud Rate", "DIVIDE ( [Fraud Transactions], [Total Transactions] )", "0.0000%", "1 Core KPIs"),
        ("Total Transaction Amount", f"SUM ( {F}[total_amount] )", "#,0", "1 Core KPIs"),
        ("Fraud Amount", f"CALCULATE ( [Total Transaction Amount], {F}[isFraud] = 1 )", "#,0", "1 Core KPIs"),
        ("Legitimate Amount", f"CALCULATE ( [Total Transaction Amount], {F}[isFraud] = 0 )", "#,0", "1 Core KPIs"),
        ("Fraud Amount Share", "DIVIDE ( [Fraud Amount], [Total Transaction Amount] )", "0.00%", "1 Core KPIs"),
        ("Average Transaction Amount", "DIVIDE ( [Total Transaction Amount], [Total Transactions] )", "#,0.00", "1 Core KPIs"),
        ("Average Fraud Amount", "DIVIDE ( [Fraud Amount], [Fraud Transactions] )", "#,0.00", "1 Core KPIs"),
        ("Rule-Flagged Frauds", f"CALCULATE ( [Total Transactions], {F}[isFraud] = 1, {F}[isFlaggedFraud] = 1 )", "#,0", "2 Existing rule"),
        ("Rule Recall", "DIVIDE ( [Rule-Flagged Frauds], [Fraud Transactions] )", "0.00%", "2 Existing rule"),
        ("Origin Emptied Rate", f"DIVIDE ( SUM ( {F}[orig_emptied_count] ), [Total Transactions] )", "0.00%", "3 Balance analysis"),
        ("Origin Emptied Rate (Fraud)", f"CALCULATE ( [Origin Emptied Rate], {F}[isFraud] = 1 )", "0.00%", "3 Balance analysis"),
        ("Origin Emptied Rate (Legitimate)", f"CALCULATE ( [Origin Emptied Rate], {F}[isFraud] = 0 )", "0.00%", "3 Balance analysis"),
        ("Destination Zero-Balance Rate", f"DIVIDE ( SUM ( {F}[dest_zero_both_count] ), [Total Transactions] )", "0.00%", "3 Balance analysis"),
        ("Origin Balance Error Rate", f"DIVIDE ( SUM ( {F}[orig_error_count] ), [Total Transactions] )", "0.00%", "3 Balance analysis"),
        ("Average Origin Balance Before", f"DIVIDE ( SUM ( {F}[sum_oldbalanceOrg] ), [Total Transactions] )", "#,0", "3 Balance analysis"),
        ("Average Origin Balance After", f"DIVIDE ( SUM ( {F}[sum_newbalanceOrig] ), [Total Transactions] )", "#,0", "3 Balance analysis"),
        ("Average Destination Balance Before", f"DIVIDE ( SUM ( {F}[sum_oldbalanceDest] ), [Total Transactions] )", "#,0", "3 Balance analysis"),
        ("Average Destination Balance After", f"DIVIDE ( SUM ( {F}[sum_newbalanceDest] ), [Total Transactions] )", "#,0", "3 Balance analysis"),
        ("Fraud Records (detail table)", "COUNTROWS ( fraud_transactions )", "#,0", "9 Validation"),
        ("KPI Check", f'VAR t = CALCULATE ( [Total Transactions], REMOVEFILTERS () ) VAR f = CALCULATE ( [Fraud Transactions], REMOVEFILTERS () ) '
                      f'RETURN IF ( t = MAX ( kpi_summary[total_transactions] ) && f = MAX ( kpi_summary[fraud_transactions] ) '
                      f'&& f = CALCULATE ( [Fraud Records (detail table)], REMOVEFILTERS () ), '
                      f'"✔ Totals match the exported KPI table", "✖ Totals differ from the KPI table: check the data folder" )', None, "9 Validation"),
    ],
    P: [
        ("Test Transactions", f"SUM ( {P}[transactions] )", "#,0", "ML test split"),
        ("Test Actual Frauds", f"SUM ( {P}[fraud] )", "#,0", "ML test split"),
        ("High-Risk Alerts", f'CALCULATE ( [Test Transactions], {P}[tier] = "High" )', "#,0", "ML test split"),
        ("Alerts Confirmed by Label (TP)", f'CALCULATE ( [Test Transactions], {P}[outcome] = "TP" ) + 0', "#,0", "ML test split"),
        ("False Alarms (FP)", f'CALCULATE ( [Test Transactions], {P}[outcome] = "FP" ) + 0', "#,0", "ML test split"),
        ("Missed Frauds (FN)", f'CALCULATE ( [Test Transactions], {P}[outcome] = "FN" ) + 0', "#,0", "ML test split"),
        ("Alert Precision", "DIVIDE ( [Alerts Confirmed by Label (TP)], [Alerts Confirmed by Label (TP)] + [False Alarms (FP)] )", "0.00%", "ML test split"),
        ("Fraud Recall", "DIVIDE ( [Alerts Confirmed by Label (TP)], [Alerts Confirmed by Label (TP)] + [Missed Frauds (FN)] )", "0.00%", "ML test split"),
        ("Alerts in Selection", "[High-Risk Alerts] + 0", "#,0", "ML test split"),
        ("Alerted Amount", f'CALCULATE ( SUM ( {P}[amount] ), {P}[tier] = "High" )', "#,0", "ML test split"),
    ],
    M: [  # recorded values from the ML notebook (not recalculated in Power BI)
        ("Test Precision (recorded)", f"MAX ( {M}[precision] )", "0.0000", "Final model (recorded)"),
        ("Test Recall (recorded)", f"MAX ( {M}[recall] )", "0.0000", "Final model (recorded)"),
        ("Test F1 (recorded)", f"MAX ( {M}[f1] )", "0.0000", "Final model (recorded)"),
        ("Test ROC-AUC (recorded)", f"MAX ( {M}[roc_auc] )", "0.0000", "Final model (recorded)"),
        ("Test PR-AUC (recorded)", f"MAX ( {M}[pr_auc] )", "0.0000", "Final model (recorded)"),
        ("Test Accuracy (recorded)", f"MAX ( {M}[accuracy] )", "0.0000", "Final model (recorded)"),
        ("Test False Positives (recorded)", f"MAX ( {M}[fp] )", "#,0", "Final model (recorded)"),
        ("Test False Negatives (recorded)", f"MAX ( {M}[fn] )", "#,0", "Final model (recorded)"),
        ("Final Model Name", f"MAX ( {M}[model] )", None, "Final model (recorded)"),
    ],
    "ml_model_comparison": [
        ("Validation PR-AUC", "AVERAGE ( ml_model_comparison[val_PR_AUC] )", "0.0000", "Model comparison"),
        ("Validation ROC-AUC", "AVERAGE ( ml_model_comparison[val_ROC_AUC] )", "0.0000", "Model comparison"),
        ("Validation Precision", "AVERAGE ( ml_model_comparison[val_precision] )", "0.0000", "Model comparison"),
        ("Validation Recall", "AVERAGE ( ml_model_comparison[val_recall] )", "0.0000", "Model comparison"),
        ("Validation F1", "AVERAGE ( ml_model_comparison[val_F1] )", "0.0000", "Model comparison"),
    ],
    "ml_confusion_matrix": [  # recalculated in DAX from the four confusion-matrix counts (not hard-coded)
        ("Confusion Count", "SUM ( ml_confusion_matrix[count] )", "#,0", None),
        ("CM True Positives", 'CALCULATE ( SUM ( ml_confusion_matrix[count] ), ml_confusion_matrix[actual_label] = "Fraud", ml_confusion_matrix[predicted_label] = "Fraud" ) + 0', "#,0", "From confusion matrix"),
        ("CM False Positives", 'CALCULATE ( SUM ( ml_confusion_matrix[count] ), ml_confusion_matrix[actual_label] = "Legitimate", ml_confusion_matrix[predicted_label] = "Fraud" ) + 0', "#,0", "From confusion matrix"),
        ("CM False Negatives", 'CALCULATE ( SUM ( ml_confusion_matrix[count] ), ml_confusion_matrix[actual_label] = "Fraud", ml_confusion_matrix[predicted_label] = "Legitimate" ) + 0', "#,0", "From confusion matrix"),
        ("CM True Negatives", 'CALCULATE ( SUM ( ml_confusion_matrix[count] ), ml_confusion_matrix[actual_label] = "Legitimate", ml_confusion_matrix[predicted_label] = "Legitimate" ) + 0', "#,0", "From confusion matrix"),
        ("Precision (test)", "DIVIDE ( [CM True Positives], [CM True Positives] + [CM False Positives] )", "0.0000", "From confusion matrix"),
        ("Recall (test)", "DIVIDE ( [CM True Positives], [CM True Positives] + [CM False Negatives] )", "0.0000", "From confusion matrix"),
        ("F1 (test)", "DIVIDE ( 2 * [Precision (test)] * [Recall (test)], [Precision (test)] + [Recall (test)] )", "0.0000", "From confusion matrix"),
        ("Accuracy (test)", "DIVIDE ( [CM True Positives] + [CM True Negatives], [CM True Positives] + [CM False Positives] + [CM False Negatives] + [CM True Negatives] )", "0.00000", "From confusion matrix"),
        ("Metrics Check", 'IF ( ABS ( [Precision (test)] - [Test Precision (recorded)] ) < 1e-9 && ABS ( [Recall (test)] - [Test Recall (recorded)] ) < 1e-9 && ABS ( [F1 (test)] - [Test F1 (recorded)] ) < 1e-9, "✔ P, R, F1 from confusion matrix = notebook", "✖ Recalculated metrics differ from notebook" )', None, "From confusion matrix"),
    ],
    "ml_shap_importance": [("Mean |SHAP| (top 10)", "IF ( MAX ( ml_shap_importance[rank] ) <= 10, SUM ( ml_shap_importance[mean_abs_SHAP] ) )", "0.000", None)],
    "ml_cross_validation": [("CV PR-AUC (mean)", "AVERAGE ( ml_cross_validation[cv_PR_AUC_mean] )", "0.0000", None)],
    "investigation_queue": [
        ("Queue Transactions", "COUNTROWS ( investigation_queue )", "#,0", None),
        ("Average Risk Score", "AVERAGE ( investigation_queue[risk_score] )", "0.0000", None),
    ],
}

# ---------------------------------------------------------------- theme colours
NAVY, BLUE, TEAL = "#0B1F3A", "#1F6FB2", "#14A3A3"
RED, ORANGE, GREEN = "#D62839", "#F28C28", "#2E9E5B"
PAGE_BG, TEXT, MUTED = "#F4F6FA", "#1B2433", "#5A6478"
