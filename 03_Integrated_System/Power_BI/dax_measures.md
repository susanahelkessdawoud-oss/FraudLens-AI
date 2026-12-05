# DAX measures

> **Superseded (5 Dec 2026).** This file belongs to the earlier *build-it-by-hand* kit. The finished, tested report is `Payment_Fraud_Dashboard.pbix` in this folder; its model, DAX, design and checks are in `Final_Dashboard/` (`DATA_MODEL.md`, `DAX_Measures.dax`, `PowerQuery_M_Scripts.m`, `DASHBOARD_DESIGN.md`, `POWER_BI_TEST_REPORT.md`). It is kept for reference (the Colab notebook still rewrites `power_query.m` and `expected_values.md`).

All measures are written for the data model in `data_model.md`. Table and column names are exactly those of the CSV files in `04_Datasets_and_Artifacts/Dashboard_Data/`. Create a table named **_Measures** to hold them (Home › Enter data › empty table named `_Measures`, then delete its column once the measures are in it).

With no filters applied, the values must match `expected_values.md`.

> **Why `SUM(txn_count)` and not `COUNTROWS`?** The fact table is pre-aggregated by Spark. Each row is a group of transactions (step × type × fraud status × flag × amount bucket × destination type). Counting rows would count groups, not transactions. Every measure therefore sums the additive columns and divides sums. The result is exact at any filter level.

## 1. Core KPIs (pages 1–3)

```DAX
Total Transactions =
SUM ( fact_transactions_agg[txn_count] )

Fraud Transactions =
CALCULATE ( [Total Transactions], fact_transactions_agg[isFraud] = 1 )

Legitimate Transactions =
CALCULATE ( [Total Transactions], fact_transactions_agg[isFraud] = 0 )

-- Denominator = ALL transactions in the current filter context (not only TRANSFER/CASH_OUT)
Fraud Rate =
DIVIDE ( [Fraud Transactions], [Total Transactions] )
-- Format: Percentage, 4 decimals

Total Transaction Amount =
SUM ( fact_transactions_agg[total_amount] )

Average Transaction Amount =
DIVIDE ( [Total Transaction Amount], [Total Transactions] )

Fraud Amount =
CALCULATE ( [Total Transaction Amount], fact_transactions_agg[isFraud] = 1 )

Legitimate Amount =
CALCULATE ( [Total Transaction Amount], fact_transactions_agg[isFraud] = 0 )

Fraud Amount Share =
DIVIDE ( [Fraud Amount], [Total Transaction Amount] )

Average Fraud Amount =
DIVIDE ( [Fraud Amount], [Fraud Transactions] )

Average Legitimate Amount =
DIVIDE ( [Legitimate Amount], [Legitimate Transactions] )
```

## 2. Fraud analysis (page 2)

```DAX
-- Share of all fraud that falls in the current type / bucket / hour
Share of All Fraud =
DIVIDE (
    [Fraud Transactions],
    CALCULATE ( [Fraud Transactions], ALL ( dim_type ), ALL ( dim_amount_bucket ), ALL ( dim_time ) )
)

-- Overall fraud rate ignoring the slicers; use as a reference line
Fraud Rate (Overall) =
CALCULATE ( [Fraud Rate], ALL ( fact_transactions_agg ), ALL ( dim_type ), ALL ( dim_time ),
            ALL ( dim_amount_bucket ), ALL ( dim_fraud_status ) )

Flagged Transactions =
CALCULATE ( [Total Transactions], fact_transactions_agg[isFlaggedFraud] = 1 )

-- Recall of the simulator's built-in rule (isFlaggedFraud): fraud it caught / all fraud
Flag Rule Recall =
DIVIDE (
    CALCULATE ( [Total Transactions],
                fact_transactions_agg[isFlaggedFraud] = 1, fact_transactions_agg[isFraud] = 1 ),
    [Fraud Transactions]
)

Fraud Transactions per Day =
DIVIDE ( [Fraud Transactions], DISTINCTCOUNT ( dim_time[day] ) )

-- Detail table (fraud_transactions): one row = one fraud
Fraud Count (Detail) =
COUNTROWS ( fraud_transactions )

Fraud Emptying Origin % =
DIVIDE ( CALCULATE ( COUNTROWS ( fraud_transactions ), fraud_transactions[orig_emptied] = 1 ),
         [Fraud Count (Detail)] )
```

## 3. Transaction and balance analysis (page 3)

```DAX
Transactions per Hour =
DIVIDE ( [Total Transactions], DISTINCTCOUNT ( dim_time[step] ) )

Avg Origin Balance Before =
DIVIDE ( SUM ( fact_transactions_agg[sum_oldbalanceOrg] ), [Total Transactions] )

Avg Origin Balance After =
DIVIDE ( SUM ( fact_transactions_agg[sum_newbalanceOrig] ), [Total Transactions] )

Avg Destination Balance Before =
DIVIDE ( SUM ( fact_transactions_agg[sum_oldbalanceDest] ), [Total Transactions] )

Avg Destination Balance After =
DIVIDE ( SUM ( fact_transactions_agg[sum_newbalanceDest] ), [Total Transactions] )

Origin Emptied % =
DIVIDE ( SUM ( fact_transactions_agg[orig_emptied_count] ), [Total Transactions] )

Origin Balance Error % =
DIVIDE ( SUM ( fact_transactions_agg[orig_error_count] ), [Total Transactions] )

Destination Unchanged % =
DIVIDE ( SUM ( fact_transactions_agg[dest_zero_both_count] ), [Total Transactions] )
```

## 4. Machine-learning page (page 4)

Use these with a slicer on `model_metrics[threshold_type]` (default **tuned_on_validation**) and on `DimFeatureSet[feature_set]`. Each measure returns the value for the single model in context (table rows, or a model slicer).

```DAX
Model Accuracy  = AVERAGE ( model_metrics[accuracy] )
Model Precision = AVERAGE ( model_metrics[precision] )
Model Recall    = AVERAGE ( model_metrics[recall] )
Model F1        = AVERAGE ( model_metrics[f1] )
Model ROC AUC   = AVERAGE ( model_metrics[roc_auc] )
Model PR AUC    = AVERAGE ( model_metrics[pr_auc] )

-- Recomputed from the counts as a cross-check of the stored metric
Model Recall (from counts) =
DIVIDE ( SUM ( model_metrics[tp] ), SUM ( model_metrics[tp] ) + SUM ( model_metrics[fn] ) )

Missed Frauds (FN)  = SUM ( model_metrics[fn] )
False Alarms (FP)   = SUM ( model_metrics[fp] )
Frauds Caught (TP)  = SUM ( model_metrics[tp] )

-- Train vs test gap: large positive values indicate overfitting
Overfitting Gap (PR AUC) =
AVERAGE ( model_metrics[train_pr_auc] ) - AVERAGE ( model_metrics[pr_auc] )

Confusion Count = SUM ( confusion_matrix[count] )

Feature Importance = SUM ( feature_importance[importance] )

-- Predictions vs actual labels (best model, test split)
Predicted Fraud = CALCULATE ( SUM ( predictions_by_type[count] ), predictions_by_type[predicted] = 1 )
Actual Fraud    = CALCULATE ( SUM ( predictions_by_type[count] ), predictions_by_type[actual] = 1 )
```

## 5. Calculated tables (Modeling › New table)

```DAX
DimModel =
DISTINCT ( SELECTCOLUMNS ( model_metrics, "model", model_metrics[model] ) )

DimFeatureSet =
DATATABLE (
    "feature_set", STRING, "feature_set_label", STRING,
    { { "full", "All features (incl. balances)" }, { "no_balance", "Without balance features" } }
)
```

## 6. Machine Learning project: final model, risk tiers and false alarms (pages 2 and 4)

```DAX
-- From the test-split predictions (outcome = TP / FP / FN / TN)
ML Test Transactions = SUM ( ml_test_predictions_agg[transactions] )
ML Fraud Caught (TP) = CALCULATE ( [ML Test Transactions], ml_test_predictions_agg[outcome] = "TP" )
ML False Alarms (FP) = CALCULATE ( [ML Test Transactions], ml_test_predictions_agg[outcome] = "FP" )
ML Missed Fraud (FN) = CALCULATE ( [ML Test Transactions], ml_test_predictions_agg[outcome] = "FN" )
ML Alerts            = [ML Fraud Caught (TP)] + [ML False Alarms (FP)]

ML Fraud Recall   = DIVIDE ( [ML Fraud Caught (TP)], [ML Fraud Caught (TP)] + [ML Missed Fraud (FN)] )
ML Alert Precision = DIVIDE ( [ML Fraud Caught (TP)], [ML Alerts] )
ML False Alarm Rate = DIVIDE ( [ML False Alarms (FP)],
                        CALCULATE ( [ML Test Transactions], ml_test_predictions_agg[outcome] IN { "FP", "TN" } ) )

-- Risk tiers (investigation workload)
Tier Transactions = SUM ( ml_risk_tiers[transactions] )
Tier False Alarms = SUM ( ml_risk_tiers[false_alarms] )
Tier Fraud        = SUM ( ml_risk_tiers[actual_fraud] )
Tier Precision    = DIVIDE ( [Tier Fraud], [Tier Transactions] )

-- Final-model card values
ML PR AUC  = MAX ( ml_final_test_metrics[pr_auc] )
ML ROC AUC = MAX ( ml_final_test_metrics[roc_auc] )
ML F1      = MAX ( ml_final_test_metrics[f1] )
Selected Model = CALCULATE ( SELECTEDVALUE ( ml_model_comparison[algorithm] ), ml_model_comparison[selected] = TRUE () )
SHAP Importance = SUM ( ml_shap_importance[mean_abs_SHAP] )
```

`ML Fraud Recall` and `ML Alert Precision` respond to the type, time and tier slicers. Example: recall for TRANSFER only, false alarms per day.

## 7. Formatting

| Measure | Format |
|---|---|
| Fraud Rate, Fraud Amount Share, Share of All Fraud, Flag Rule Recall, *%* measures | Percentage, 2–4 decimals |
| Amount measures | Whole number with thousands separator; on KPI cards set display units to Billions/Millions |
| Model metrics | Decimal, 4 places |
| Counts | Whole number, thousands separator |
