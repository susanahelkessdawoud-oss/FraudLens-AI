# FraudLens AI · Power BI data model

Generated from `tools/pbip_spec.py`, the same definition the PBIP is built from. All tables are imported from the CSV files the project already exports. Nothing is typed in by hand, and the 6.36M-row raw CSV is **not** loaded: Spark pre-aggregates it into `fact_transactions_agg` (11,720 rows of additive counts and sums), so every KPI is exact.

**Parameter** `DataFolder` (Text) = the project's `04_Datasets_and_Artifacts` folder, default `C:\FraudLens_AI\04_Datasets_and_Artifacts`.

## Tables, files and column types

| Table | File (under DataFolder) | Rows | Role |
|---|---|---:|---|
| `fact_transactions_agg` | `Dashboard_Data\fact_transactions_agg.csv` | 11,720 | Fact: all transactions, pre-aggregated (step × type × fraud × flag × amount bucket × dest. type) |
| `dim_time` | `Dashboard_Data\dim_time.csv` | 743 | Dimension: simulation step (hour) → day, hour, week |
| `dim_type` | `Dashboard_Data\dim_type.csv` | 5 | Dimension: transaction type |
| `dim_amount_bucket` | `Dashboard_Data\dim_amount_bucket.csv` | 6 | Dimension: amount bucket (sorted) |
| `dim_fraud_status` | `Dashboard_Data\dim_fraud_status.csv` | 2 | Dimension: 0 = Legitimate, 1 = Fraud (simulator label) |
| `fraud_transactions` | `Dashboard_Data\fraud_transactions.csv` | 8,213 | Detail: the 8,213 fraud transactions (no account IDs) |
| `balance_patterns` | `Dashboard_Data\balance_patterns.csv` | 7 | Balance behaviour by type × fraud status |
| `suspicious_patterns` | `Dashboard_Data\suspicious_patterns.csv` | 7 | Spark SQL pattern table (7 rule-style patterns over all transactions) |
| `kpi_summary` | `Dashboard_Data\kpi_summary.csv` | 1 | Reference KPI row used by the [KPI Check] measure |
| `ml_model_comparison` | `Dashboard_Data\ml_model_comparison.csv` | 6 | 3 algorithms × default/tuned (validation) |
| `ml_cross_validation` | `Dashboard_Data\ml_cross_validation.csv` | 6 | 3-fold CV results |
| `ml_final_test_metrics` | `Dashboard_Data\ml_final_test_metrics.csv` | 1 | Final model on test (recorded) |
| `ml_confusion_matrix` | `Dashboard_Data\ml_confusion_matrix.csv` | 4 | Test confusion matrix (recorded) |
| `ml_risk_tiers` | `Dashboard_Data\ml_risk_tiers.csv` | 2 | Risk tiers in use (dimension for tier) |
| `ml_shap_importance` | `Dashboard_Data\ml_shap_importance.csv` | 20 | Global SHAP importance |
| `ml_test_predictions_agg` | `Dashboard_Data\ml_test_predictions_agg.csv` | 1,823 | Fact: test predictions by step × type × tier × outcome |
| `investigation_queue` | `Processed_Datasets\investigation_queue.csv` | 5,123 | Transaction-level queue (account IDs removed in Power Query) |

### Columns and Power BI data types

**fact_transactions_agg**: `step` (Whole Number, hidden), `type` (Text, hidden), `isFraud` (Whole Number, hidden), `isFlaggedFraud` (Whole Number), `amount_bucket` (Text, hidden), `dest_type` (Text), `txn_count` (Whole Number), `total_amount` (Decimal Number), `sum_oldbalanceOrg` (Decimal Number), `sum_newbalanceOrig` (Decimal Number), `sum_oldbalanceDest` (Decimal Number), `sum_newbalanceDest` (Decimal Number), `orig_emptied_count` (Whole Number), `orig_error_count` (Whole Number), `dest_zero_both_count` (Whole Number)

**dim_time**: `step` (Whole Number), `day` (Whole Number), `hour_of_day` (Whole Number), `week` (Whole Number)

**dim_type**: `type` (Text, sort by type_order), `type_order` (Whole Number), `is_fraud_prone` (Whole Number)

**dim_amount_bucket**: `amount_bucket` (Text, sort by bucket_order), `bucket_order` (Whole Number), `lower_bound` (Decimal Number), `upper_bound` (Decimal Number)

**dim_fraud_status**: `isFraud` (Whole Number), `fraud_status` (Text)

**fraud_transactions**: `fraud_id` (Whole Number), `step` (Whole Number, hidden), `day` (Whole Number), `hour_of_day` (Whole Number), `type` (Text, hidden), `amount` (Decimal Number), `amount_bucket` (Text, hidden), `oldbalanceOrg` (Decimal Number), `newbalanceOrig` (Decimal Number), `oldbalanceDest` (Decimal Number), `newbalanceDest` (Decimal Number), `orig_balance_diff` (Decimal Number), `dest_balance_diff` (Decimal Number), `error_balance_orig` (Decimal Number), `error_balance_dest` (Decimal Number), `orig_emptied` (Whole Number), `dest_zero_both` (Whole Number), `isFlaggedFraud` (Whole Number)

**balance_patterns**: `type` (Text, hidden), `isFraud` (Whole Number, hidden), `txn_count` (Whole Number), `avg_amount` (Decimal Number), `avg_oldbalanceOrg` (Decimal Number), `avg_orig_balance_diff` (Decimal Number), `avg_dest_balance_diff` (Decimal Number), `pct_orig_emptied` (Decimal Number), `pct_dest_zero_both` (Decimal Number), `pct_orig_error` (Decimal Number), `pct_dest_error` (Decimal Number)

**suspicious_patterns**: `pattern` (Text), `matching_txns` (Whole Number), `matching_fraud` (Whole Number), `fraud_rate_pct` (Decimal Number), `fraud_coverage_pct` (Decimal Number)

**kpi_summary**: `total_transactions` (Whole Number), `total_amount` (Decimal Number), `avg_amount` (Decimal Number), `fraud_transactions` (Whole Number), `legit_transactions` (Whole Number), `fraud_rate_pct` (Decimal Number), `fraud_amount` (Decimal Number), `flagged_transactions` (Whole Number)

**ml_model_comparison**: `algorithm` (Text), `version` (Text), `selected` (True/False), `val_PR_AUC` (Decimal Number), `val_ROC_AUC` (Decimal Number), `threshold_F1_opt` (Decimal Number), `val_precision` (Decimal Number), `val_recall` (Decimal Number), `val_F1` (Decimal Number), `val_FPR` (Decimal Number), `FN` (Whole Number), `FP` (Whole Number), `recall_at_0_5` (Decimal Number), `precision_at_0_5` (Decimal Number), `fit_seconds_1_94M_rows` (Decimal Number), `score_ms_per_1k` (Decimal Number)
  *(renamed: threshold(F1-opt) → threshold_F1_opt, recall@0.5 → recall_at_0_5, precision@0.5 → precision_at_0_5, fit_s (1.94M rows) → fit_seconds_1_94M_rows)*

**ml_cross_validation**: `algorithm` (Text), `version` (Text), `cv_PR_AUC_mean` (Decimal Number), `cv_PR_AUC_std` (Decimal Number), `cv_ROC_AUC_mean` (Decimal Number), `mean_fit_s_per_fold` (Decimal Number), `total_s` (Decimal Number)

**ml_final_test_metrics**: `model` (Text), `split` (Text), `accuracy` (Decimal Number), `precision` (Decimal Number), `recall` (Decimal Number), `f1` (Decimal Number), `fpr` (Decimal Number), `roc_auc` (Decimal Number), `pr_auc` (Decimal Number), `tp` (Whole Number), `fp` (Whole Number), `fn` (Whole Number), `tn` (Whole Number)

**ml_confusion_matrix**: `actual_label` (Text, sort by actual_order), `predicted_label` (Text, sort by predicted_order), `count` (Whole Number), `actual_order` (Whole Number), `predicted_order` (Whole Number)
  *(added in Power Query: actual_order, predicted_order)*

**ml_risk_tiers**: `tier` (Text, sort by tier_order), `score_range` (Text), `transactions` (Whole Number), `actual_fraud` (Whole Number), `false_alarms` (Whole Number), `precision_in_tier` (Decimal Number), `share_of_all_fraud` (Decimal Number), `cumulative_recall` (Decimal Number), `investigations_needed_cumulative` (Whole Number), `tier_order` (Whole Number)

**ml_shap_importance**: `feature` (Text), `mean_abs_SHAP` (Decimal Number), `rank` (Whole Number)

**ml_test_predictions_agg**: `step` (Whole Number, hidden), `type` (Text, hidden), `tier` (Text, hidden), `outcome` (Text), `transactions` (Whole Number), `amount` (Decimal Number), `fraud` (Whole Number)

**investigation_queue**: `transaction_ref` (Text), `step` (Whole Number, hidden), `type` (Text), `amount` (Decimal Number), `oldbalanceOrg` (Decimal Number), `newbalanceOrig` (Decimal Number), `oldbalanceDest` (Decimal Number), `newbalanceDest` (Decimal Number), `risk_score` (Decimal Number), `tier` (Text), `predicted_suspicious` (Whole Number), `reason_1` (Text), `reason_2` (Text), `reason_3` (Text), `isFraud` (Whole Number), `risk_band` (Text), `review_flag` (Text), `synthetic_label` (Text)
  *(removed in Power Query: nameOrig, nameDest; added in Power Query: risk_band, review_flag, synthetic_label)*

There is **no Date column**: PaySim has no calendar dates. `step` is a simulated hour (1–743) and `day` = (step − 1) ÷ 24 + 1, so trends use `dim_time[day]` as a whole number.

## Relationships (all many-to-one, single direction, active)

| From (many) | To (one) |
|---|---|
| `fact_transactions_agg[step]` | `dim_time[step]` |
| `fact_transactions_agg[type]` | `dim_type[type]` |
| `fact_transactions_agg[amount_bucket]` | `dim_amount_bucket[amount_bucket]` |
| `fact_transactions_agg[isFraud]` | `dim_fraud_status[isFraud]` |
| `fraud_transactions[step]` | `dim_time[step]` |
| `fraud_transactions[type]` | `dim_type[type]` |
| `fraud_transactions[amount_bucket]` | `dim_amount_bucket[amount_bucket]` |
| `balance_patterns[type]` | `dim_type[type]` |
| `balance_patterns[isFraud]` | `dim_fraud_status[isFraud]` |
| `ml_test_predictions_agg[step]` | `dim_time[step]` |
| `ml_test_predictions_agg[type]` | `dim_type[type]` |
| `ml_test_predictions_agg[tier]` | `ml_risk_tiers[tier]` |
| `investigation_queue[step]` | `dim_time[step]` |
| `investigation_queue[type]` | `dim_type[type]` |
| `investigation_queue[tier]` | `ml_risk_tiers[tier]` |

Standalone tables (no relationship needed): `kpi_summary`, `ml_model_comparison`, `ml_cross_validation`, `ml_final_test_metrics`, `ml_confusion_matrix`, `ml_shap_importance`, `suspicious_patterns`. They hold recorded results and are shown as they are.

**Why no double counting:** facts are filtered only by dimensions. The two facts (`fact_transactions_agg` for all data, `ml_test_predictions_agg` for the ML test split) are never added together, and measures always SUM the additive count columns (never COUNTROWS on aggregated rows). The risk-tier slicer filters only the ML tables; type and day slicers filter both.

## Measures

61 measures; full DAX in `DAX_Measures.dax`.

| Measure | Home table | Folder | Format | DAX |
|---|---|---|---|---|
| Total Transactions | fact_transactions_agg | 1 Core KPIs | #,0 | `SUM ( fact_transactions_agg[txn_count] )` |
| Fraud Transactions | fact_transactions_agg | 1 Core KPIs | #,0 | `CALCULATE ( [Total Transactions], fact_transactions_agg[isFraud] = 1 )` |
| Legitimate Transactions | fact_transactions_agg | 1 Core KPIs | #,0 | `CALCULATE ( [Total Transactions], fact_transactions_agg[isFraud] = 0 )` |
| Fraud Rate | fact_transactions_agg | 1 Core KPIs | 0.0000% | `DIVIDE ( [Fraud Transactions], [Total Transactions] )` |
| Total Transaction Amount | fact_transactions_agg | 1 Core KPIs | #,0 | `SUM ( fact_transactions_agg[total_amount] )` |
| Fraud Amount | fact_transactions_agg | 1 Core KPIs | #,0 | `CALCULATE ( [Total Transaction Amount], fact_transactions_agg[isFraud] = 1 )` |
| Legitimate Amount | fact_transactions_agg | 1 Core KPIs | #,0 | `CALCULATE ( [Total Transaction Amount], fact_transactions_agg[isFraud] = 0 )` |
| Fraud Amount Share | fact_transactions_agg | 1 Core KPIs | 0.00% | `DIVIDE ( [Fraud Amount], [Total Transaction Amount] )` |
| Average Transaction Amount | fact_transactions_agg | 1 Core KPIs | #,0.00 | `DIVIDE ( [Total Transaction Amount], [Total Transactions] )` |
| Average Fraud Amount | fact_transactions_agg | 1 Core KPIs | #,0.00 | `DIVIDE ( [Fraud Amount], [Fraud Transactions] )` |
| Rule-Flagged Frauds | fact_transactions_agg | 2 Existing rule | #,0 | `CALCULATE ( [Total Transactions], fact_transactions_agg[isFraud] = 1, fact_transactions_agg[isFlaggedFraud] = 1 )` |
| Rule Recall | fact_transactions_agg | 2 Existing rule | 0.00% | `DIVIDE ( [Rule-Flagged Frauds], [Fraud Transactions] )` |
| Origin Emptied Rate | fact_transactions_agg | 3 Balance analysis | 0.00% | `DIVIDE ( SUM ( fact_transactions_agg[orig_emptied_count] ), [Total Transactions] )` |
| Origin Emptied Rate (Fraud) | fact_transactions_agg | 3 Balance analysis | 0.00% | `CALCULATE ( [Origin Emptied Rate], fact_transactions_agg[isFraud] = 1 )` |
| Origin Emptied Rate (Legitimate) | fact_transactions_agg | 3 Balance analysis | 0.00% | `CALCULATE ( [Origin Emptied Rate], fact_transactions_agg[isFraud] = 0 )` |
| Destination Zero-Balance Rate | fact_transactions_agg | 3 Balance analysis | 0.00% | `DIVIDE ( SUM ( fact_transactions_agg[dest_zero_both_count] ), [Total Transactions] )` |
| Origin Balance Error Rate | fact_transactions_agg | 3 Balance analysis | 0.00% | `DIVIDE ( SUM ( fact_transactions_agg[orig_error_count] ), [Total Transactions] )` |
| Average Origin Balance Before | fact_transactions_agg | 3 Balance analysis | #,0 | `DIVIDE ( SUM ( fact_transactions_agg[sum_oldbalanceOrg] ), [Total Transactions] )` |
| Average Origin Balance After | fact_transactions_agg | 3 Balance analysis | #,0 | `DIVIDE ( SUM ( fact_transactions_agg[sum_newbalanceOrig] ), [Total Transactions] )` |
| Average Destination Balance Before | fact_transactions_agg | 3 Balance analysis | #,0 | `DIVIDE ( SUM ( fact_transactions_agg[sum_oldbalanceDest] ), [Total Transactions] )` |
| Average Destination Balance After | fact_transactions_agg | 3 Balance analysis | #,0 | `DIVIDE ( SUM ( fact_transactions_agg[sum_newbalanceDest] ), [Total Transactions] )` |
| Fraud Records (detail table) | fact_transactions_agg | 9 Validation | #,0 | `COUNTROWS ( fraud_transactions )` |
| KPI Check | fact_transactions_agg | 9 Validation | text | `VAR t = CALCULATE ( [Total Transactions], REMOVEFILTERS () ) VAR f = CALCULATE ( [Fraud Transactions], REMOVEFILTERS () ) RETURN IF ( t = MAX ( kpi_summary[total_transactions] ) && f = MAX ( kpi_summary[fraud_transactions] ) && f = CALCULATE ( [Fraud Records (detail table)], REMOVEFILTERS () ), "✔ Totals match the exported KPI table", "✖ Totals differ from the KPI table: check the data folder" )` |
| Test Transactions | ml_test_predictions_agg | ML test split | #,0 | `SUM ( ml_test_predictions_agg[transactions] )` |
| Test Actual Frauds | ml_test_predictions_agg | ML test split | #,0 | `SUM ( ml_test_predictions_agg[fraud] )` |
| High-Risk Alerts | ml_test_predictions_agg | ML test split | #,0 | `CALCULATE ( [Test Transactions], ml_test_predictions_agg[tier] = "High" )` |
| Alerts Confirmed by Label (TP) | ml_test_predictions_agg | ML test split | #,0 | `CALCULATE ( [Test Transactions], ml_test_predictions_agg[outcome] = "TP" ) + 0` |
| False Alarms (FP) | ml_test_predictions_agg | ML test split | #,0 | `CALCULATE ( [Test Transactions], ml_test_predictions_agg[outcome] = "FP" ) + 0` |
| Missed Frauds (FN) | ml_test_predictions_agg | ML test split | #,0 | `CALCULATE ( [Test Transactions], ml_test_predictions_agg[outcome] = "FN" ) + 0` |
| Alert Precision | ml_test_predictions_agg | ML test split | 0.00% | `DIVIDE ( [Alerts Confirmed by Label (TP)], [Alerts Confirmed by Label (TP)] + [False Alarms (FP)] )` |
| Fraud Recall | ml_test_predictions_agg | ML test split | 0.00% | `DIVIDE ( [Alerts Confirmed by Label (TP)], [Alerts Confirmed by Label (TP)] + [Missed Frauds (FN)] )` |
| Alerts in Selection | ml_test_predictions_agg | ML test split | #,0 | `[High-Risk Alerts] + 0` |
| Alerted Amount | ml_test_predictions_agg | ML test split | #,0 | `CALCULATE ( SUM ( ml_test_predictions_agg[amount] ), ml_test_predictions_agg[tier] = "High" )` |
| Test Precision (recorded) | ml_final_test_metrics | Final model (recorded) | 0.0000 | `MAX ( ml_final_test_metrics[precision] )` |
| Test Recall (recorded) | ml_final_test_metrics | Final model (recorded) | 0.0000 | `MAX ( ml_final_test_metrics[recall] )` |
| Test F1 (recorded) | ml_final_test_metrics | Final model (recorded) | 0.0000 | `MAX ( ml_final_test_metrics[f1] )` |
| Test ROC-AUC (recorded) | ml_final_test_metrics | Final model (recorded) | 0.0000 | `MAX ( ml_final_test_metrics[roc_auc] )` |
| Test PR-AUC (recorded) | ml_final_test_metrics | Final model (recorded) | 0.0000 | `MAX ( ml_final_test_metrics[pr_auc] )` |
| Test Accuracy (recorded) | ml_final_test_metrics | Final model (recorded) | 0.0000 | `MAX ( ml_final_test_metrics[accuracy] )` |
| Test False Positives (recorded) | ml_final_test_metrics | Final model (recorded) | #,0 | `MAX ( ml_final_test_metrics[fp] )` |
| Test False Negatives (recorded) | ml_final_test_metrics | Final model (recorded) | #,0 | `MAX ( ml_final_test_metrics[fn] )` |
| Final Model Name | ml_final_test_metrics | Final model (recorded) | text | `MAX ( ml_final_test_metrics[model] )` |
| Validation PR-AUC | ml_model_comparison | Model comparison | 0.0000 | `AVERAGE ( ml_model_comparison[val_PR_AUC] )` |
| Validation ROC-AUC | ml_model_comparison | Model comparison | 0.0000 | `AVERAGE ( ml_model_comparison[val_ROC_AUC] )` |
| Validation Precision | ml_model_comparison | Model comparison | 0.0000 | `AVERAGE ( ml_model_comparison[val_precision] )` |
| Validation Recall | ml_model_comparison | Model comparison | 0.0000 | `AVERAGE ( ml_model_comparison[val_recall] )` |
| Validation F1 | ml_model_comparison | Model comparison | 0.0000 | `AVERAGE ( ml_model_comparison[val_F1] )` |
| Confusion Count | ml_confusion_matrix |  | #,0 | `SUM ( ml_confusion_matrix[count] )` |
| CM True Positives | ml_confusion_matrix | From confusion matrix | #,0 | `CALCULATE ( SUM ( ml_confusion_matrix[count] ), ml_confusion_matrix[actual_label] = "Fraud", ml_confusion_matrix[predicted_label] = "Fraud" ) + 0` |
| CM False Positives | ml_confusion_matrix | From confusion matrix | #,0 | `CALCULATE ( SUM ( ml_confusion_matrix[count] ), ml_confusion_matrix[actual_label] = "Legitimate", ml_confusion_matrix[predicted_label] = "Fraud" ) + 0` |
| CM False Negatives | ml_confusion_matrix | From confusion matrix | #,0 | `CALCULATE ( SUM ( ml_confusion_matrix[count] ), ml_confusion_matrix[actual_label] = "Fraud", ml_confusion_matrix[predicted_label] = "Legitimate" ) + 0` |
| CM True Negatives | ml_confusion_matrix | From confusion matrix | #,0 | `CALCULATE ( SUM ( ml_confusion_matrix[count] ), ml_confusion_matrix[actual_label] = "Legitimate", ml_confusion_matrix[predicted_label] = "Legitimate" ) + 0` |
| Precision (test) | ml_confusion_matrix | From confusion matrix | 0.0000 | `DIVIDE ( [CM True Positives], [CM True Positives] + [CM False Positives] )` |
| Recall (test) | ml_confusion_matrix | From confusion matrix | 0.0000 | `DIVIDE ( [CM True Positives], [CM True Positives] + [CM False Negatives] )` |
| F1 (test) | ml_confusion_matrix | From confusion matrix | 0.0000 | `DIVIDE ( 2 * [Precision (test)] * [Recall (test)], [Precision (test)] + [Recall (test)] )` |
| Accuracy (test) | ml_confusion_matrix | From confusion matrix | 0.00000 | `DIVIDE ( [CM True Positives] + [CM True Negatives], [CM True Positives] + [CM False Positives] + [CM False Negatives] + [CM True Negatives] )` |
| Metrics Check | ml_confusion_matrix | From confusion matrix | text | `IF ( ABS ( [Precision (test)] - [Test Precision (recorded)] ) < 1e-9 && ABS ( [Recall (test)] - [Test Recall (recorded)] ) < 1e-9 && ABS ( [F1 (test)] - [Test F1 (recorded)] ) < 1e-9, "✔ P, R, F1 from confusion matrix = notebook", "✖ Recalculated metrics differ from notebook" )` |
| Mean |SHAP| (top 10) | ml_shap_importance |  | 0.000 | `IF ( MAX ( ml_shap_importance[rank] ) <= 10, SUM ( ml_shap_importance[mean_abs_SHAP] ) )` |
| CV PR-AUC (mean) | ml_cross_validation |  | 0.0000 | `AVERAGE ( ml_cross_validation[cv_PR_AUC_mean] )` |
| Queue Transactions | investigation_queue |  | #,0 | `COUNTROWS ( investigation_queue )` |
| Average Risk Score | investigation_queue |  | 0.0000 | `AVERAGE ( investigation_queue[risk_score] )` |

## Pages and visuals

**Executive Overview**: card, clusteredBarChart, clusteredColumnChart, donutChart, lineChart, pageNavigator, textbox (13 visuals)
**Fraud Analysis**: actionButton, card, clusteredBarChart, clusteredColumnChart, lineChart, pageNavigator, slicer, tableEx, textbox (16 visuals)
**Transaction Investigation**: actionButton, card, clusteredBarChart, clusteredColumnChart, pageNavigator, slicer, tableEx, textbox (16 visuals)
**Machine Learning Performance**: card, clusteredBarChart, clusteredColumnChart, pageNavigator, pivotTable, tableEx, textbox (19 visuals)
