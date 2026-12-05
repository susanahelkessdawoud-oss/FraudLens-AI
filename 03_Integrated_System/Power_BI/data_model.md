# Power BI data model

> **Superseded (5 Dec 2026).** This file belongs to the earlier *build-it-by-hand* kit. The finished, tested report is `Payment_Fraud_Dashboard.pbix` in this folder; its model, DAX, design and checks are in `Final_Dashboard/` (`DATA_MODEL.md`, `DAX_Measures.dax`, `PowerQuery_M_Scripts.m`, `DASHBOARD_DESIGN.md`, `POWER_BI_TEST_REPORT.md`). It is kept for reference (the Colab notebook still rewrites `power_query.m` and `expected_values.md`).

## Pipeline

```
PS_..._log.csv (6,362,620 rows, 493.5 MB)
   │  spark_processing.py      (ingest with explicit schema, quality checks, cleaning, derived columns)
   ▼
transactions_clean.parquet (partitioned by type)
   │  spark_sql_analysis.py    (Spark SQL, joins, groupBy aggregations)
   │  model_training.py        (Spark MLlib models + evaluation)
   ▼
04_Datasets_and_Artifacts/Dashboard_Data/*.csv  ◄── also written by 02_Machine_Learning.ipynb (ml_* tables)
   │  Power Query (power_query.m)
   ▼
star schema  ──►  DAX measures  ──►  4 report pages
```

The raw 6.36M-row table is **not** loaded into Power BI. Spark pre-aggregates it into a fact table of **11,720 rows** with only additive columns. Every KPI is therefore exact, and the file loads in seconds. Identifiers (`nameOrig`, `nameDest`) are never exported.

## Tables

| Table | Rows | Grain / purpose | Produced by |
|---|---|---|---|
| `fact_transactions_agg` | 11,720 | step × type × isFraud × isFlaggedFraud × amount_bucket × dest_type, with counts and sums | Spark `groupBy` |
| `dim_time` | 743 | one row per step (hour): day 1–31, hour_of_day 0–23, week | Spark `distinct` |
| `dim_type` | 5 | transaction type, sort order, fraud-prone flag | Spark |
| `dim_amount_bucket` | 6 | amount bucket label, sort order, bounds | Spark |
| `dim_fraud_status` | 2 | 0 = Legitimate, 1 = Fraud | Spark |
| `fraud_transactions` | 8,213 | every fraudulent transaction (no identifiers) | Spark `filter` + `row_number` |
| `suspicious_patterns` | 7 | rule → matching transactions, fraud rate, fraud coverage | Spark SQL q07 |
| `balance_patterns` | 7 | type × isFraud balance behaviour | Spark `groupBy` |
| `model_metrics` | 16 | model × feature set × threshold type: test-set metrics and counts | Spark MLlib |
| `confusion_matrix` | 32 | model × feature set × actual × predicted | Spark MLlib |
| `feature_importance` | 68 | model × feature set × feature | Spark MLlib |
| `model_curves` | 792 | precision / recall / FPR at 99 thresholds | Spark MLlib |
| `predictions_by_type` | 6 | best model: type × actual × predicted | Spark MLlib |

**Machine Learning tables** (final scikit-learn model, untouched test split; written by `02_Machine_Learning.ipynb` §08):

| Table | Grain / purpose |
|---|---|
| `ml_model_comparison` | 3 algorithms × default/tuned: validation PR-AUC, precision, recall, F1, FPR, FN, FP, runtime; `selected` flag |
| `ml_cross_validation` | 3-fold CV results (mean ± std) on the development sample |
| `ml_final_test_metrics` | one row: final model on test (accuracy, precision, recall, F1, FPR, ROC-AUC, PR-AUC, TP/FP/FN/TN) |
| `ml_confusion_matrix` | actual × predicted counts (test) |
| `ml_risk_tiers` | tiers in use (High / Low; Medium only if validation justified it): transactions, actual fraud, **false alarms**, precision, cumulative recall |
| `ml_shap_importance` | global mean \|SHAP\| per feature |
| `ml_test_predictions_agg` | step × type × tier × outcome (TP/FP/FN/TN): transactions, amount, fraud, used for trends and false-alarm analysis |

`kpi_summary.csv`, `type_summary.csv`, `time_summary.csv` and `dest_fraud_concentration.csv` are exported too. They are Spark SQL results kept for validation and optional tables. The measures do not need them.

## Relationships (all single-direction, many-to-one, filter flows from dimension to fact)

| From (many) | To (one) | Key |
|---|---|---|
| `fact_transactions_agg[step]` | `dim_time[step]` | step |
| `fact_transactions_agg[type]` | `dim_type[type]` | type |
| `fact_transactions_agg[amount_bucket]` | `dim_amount_bucket[amount_bucket]` | amount_bucket |
| `fact_transactions_agg[isFraud]` | `dim_fraud_status[isFraud]` | isFraud |
| `fraud_transactions[step]` | `dim_time[step]` | step |
| `fraud_transactions[type]` | `dim_type[type]` | type |
| `fraud_transactions[amount_bucket]` | `dim_amount_bucket[amount_bucket]` | amount_bucket |
| `balance_patterns[type]` | `dim_type[type]` | type |
| `predictions_by_type[type]` | `dim_type[type]` | type |
| `model_metrics[model]`, `confusion_matrix[model]`, `feature_importance[model]`, `model_curves[model]` | `DimModel[model]` | model |
| `model_metrics[feature_set]`, `confusion_matrix[feature_set]`, `feature_importance[feature_set]`, `model_curves[feature_set]` | `DimFeatureSet[feature_set]` | feature_set |

| `ml_test_predictions_agg[step]` | `dim_time[step]` | step |
| `ml_test_predictions_agg[type]` | `dim_type[type]` | type |
| `ml_test_predictions_agg[tier]` | `ml_risk_tiers[tier]` | tier (sort `tier` by `tier_order`) |

`DimModel` and `DimFeatureSet` are DAX calculated tables (see `dax_measures.md` §5). They relate to the Spark MLlib tables, which are kept as the Big Data project's model baseline. `ml_model_comparison`, `ml_cross_validation`, `ml_final_test_metrics`, `ml_confusion_matrix` and `ml_shap_importance` are standalone tables (no relationship needed).

`suspicious_patterns` is computed over the full dataset and has no relationship, so slicers do not change it. Give its visual the subtitle "All 6.36M transactions; not filtered".

## Sort-by-column settings

* `dim_type[type]` → sort by `type_order`
* `dim_amount_bucket[amount_bucket]` → sort by `bucket_order`

## Column definitions (derived in Spark: `src/data_preprocessing.py`)

| Column | Definition |
|---|---|
| `day` | `floor((step − 1) / 24) + 1` |
| `hour_of_day` | `(step − 1) mod 24` |
| `dest_type` | first letter of `nameDest`: C = customer, M = merchant |
| `orig_balance_diff` | `oldbalanceOrg − newbalanceOrig` |
| `dest_balance_diff` | `newbalanceDest − oldbalanceDest` |
| `error_balance_orig` | `newbalanceOrig + amount − oldbalanceOrg` (0 when the balances explain the amount) |
| `error_balance_dest` | `oldbalanceDest + amount − newbalanceDest` |
| `orig_emptied` | 1 if `oldbalanceOrg > 0` and `newbalanceOrig = 0` |
| `dest_zero_both` | 1 if both destination balances are 0 while `amount > 0` |
| `amount_bucket` | < 1K, 1K–10K, 10K–100K, 100K–1M, 1M–10M, ≥ 10M |
