# Shared data contracts

Every component reads and writes these schemas. **One implementation per transformation:**
* row-level features and destination history → `02_Machine_Learning_Project/Source_Code/fraud_assistant/features.py`, used by the ML notebook, the Streamlit app and the integrated demo;
* the Spark notebook implements the destination history with Window functions and is **checked against** that module (ML notebook §03 prints ✅/❌).

## C1 · Raw input transaction (PaySim)

| Column | Type | Rules (enforced by the app's validator) |
|---|---|---|
| `step` | int | ≥ 1 (1 step = 1 simulated hour; the dataset has 1–743) |
| `type` | text | one of CASH_IN, CASH_OUT, DEBIT, PAYMENT, TRANSFER (case-insensitive) |
| `amount` | number | 0 ≤ x ≤ 1e11, required |
| `oldbalanceOrg`, `newbalanceOrig`, `oldbalanceDest`, `newbalanceDest` | number | 0 ≤ x ≤ 1e11, required |
| `nameOrig` | text | optional for scoring; **never a model feature** |
| `nameDest` | text | optional; used **only** to compute the destination's past history |
| `isFraud` | 0/1 | label: training/evaluation only, never an input |
| `isFlaggedFraud` | 0/1 | simulator rule output: **excluded** (leakage) |

## C2 · Processed data (Big Data project)

`01_Big_Data_Project/data/processed/transactions_clean.parquet` (Spark, partitioned by `type`): all raw columns + `day`, `hour_of_day`, `dest_type`, `orig_balance_diff`, `dest_balance_diff`, `error_balance_orig`, `error_balance_dest`, `orig_emptied`, `dest_zero_both`, `orig_error_flag`, `dest_error_flag`, `is_large_amount`, `amount_bucket`. The definitions are in `01_Big_Data_Project/src/data_preprocessing.py`; they are identical in `features.py`.

## C3 · Destination history (Spark → ML hand-over)

`04_Datasets_and_Artifacts/Processed_Datasets/dest_step_history.parquet`, written by the Spark notebook (Section 11c):

| Column | Definition |
|---|---|
| `nameDest`, `step` | key (one row per destination and step in which it received money) |
| `dest_prior_txn_count` | number of transactions the destination received in **strictly earlier** steps |
| `dest_prior_amount_sum` | total amount received in strictly earlier steps |
| `dest_last_step` | the most recent earlier step with an incoming transaction (null = never) |

Same-step transactions are excluded because their order within the hour is unknown. No label is used.

## C4 · ML feature schema (model input)

20 features: 14 base features (also used by the Big Data MLlib models) + 5 destination-sequence features + 1 learned amount-anomaly feature. The authoritative machine-readable copy is `04_Datasets_and_Artifacts/Saved_Model_Pipeline/feature_schema.json`. The app asserts at start-up that its schema equals the saved one.

| Group | Features |
|---|---|
| Base (row level) | amount, is_transfer, hour_of_day, oldbalanceOrg, newbalanceOrig, oldbalanceDest, newbalanceDest, orig_balance_diff, dest_balance_diff, error_balance_orig, error_balance_dest, orig_emptied, dest_zero_both, amount_to_orig_balance |
| Sequence (destination history) | dest_prior_txn_count, dest_is_new, dest_steps_since_last (9999 = never), dest_prior_amount_mean, amount_to_dest_prior_mean |
| Learned in the pipeline | amount_type_zscore = (log(1+amount) − mean_type) / std_type, with mean/std **fitted on the training data** |

## C5 · Model input / output

* **Model:** `04_Datasets_and_Artifacts/Saved_Model_Pipeline/fraud_pipeline.joblib`: a complete scikit-learn `Pipeline` (amount-anomaly transformer → median imputer → classifier), fitted on the training split.
* **Input:** a DataFrame with the C4 features (built by `features.build_features`).
* **Output:** `predict_proba[:, 1]` = **risk score** in [0, 1].

## C6 · Risk score and tiers

`risk_tiers.json` (thresholds chosen on the **validation** split):

| Field | Meaning |
|---|---|
| `risk_score` | uncalibrated model score; higher = more suspicious; **not a probability** |
| `decision_threshold` | F1-optimal on validation → `predicted_suspicious = 1` |
| `high_threshold` | max(decision threshold, lowest score with ≥ 95 % precision on validation) → tier **High** |
| `medium_threshold`, `medium_used` | a Medium watch list exists only if a band below High has lift ≥ 5× the validation prevalence AND ≥ 5 validation frauds. In the current model no band qualifies: `medium_used = false`, `medium_threshold = null` |
| `tiers` | tiers in use, in order (currently `["High", "Low"]`). Consumers (app, Power BI) read this list instead of assuming three tiers |
| tier **Low** | below High (no alert); **Out of scope** = PAYMENT, CASH_IN, DEBIT (no fraud in training data; not scored) |

## C7 · Transaction reference

`transaction_ref = "TX-" + zero-padded step (3) + "-" + zero-padded row number in the original CSV (7)`, for example `TX-212-0000123`. It is stable and unique, and traceable to the original file row.

## C8 · Investigation queue (ML → app)

`04_Datasets_and_Artifacts/Processed_Datasets/investigation_queue.csv`: test-split transactions (unseen during training): every alerted (High) transaction, the 500 highest-scoring non-alerted ones (capacity-based review), and a random sample of 3,000 other Low ones.
Columns: `transaction_ref, step, type, amount, nameOrig, oldbalanceOrg, newbalanceOrig, nameDest, oldbalanceDest, newbalanceDest, risk_score, tier, predicted_suspicious, reason_1, reason_2, reason_3, isFraud`. `isFraud` is shown in the app only behind an "evaluation/demo only" toggle.
Companion: `queue_destination_history.csv` (C3 rows for the queue's destinations), so the app can rebuild each queue row's features exactly.

## C9 · Review output (app → investigators)

`03_Integrated_System/Streamlit_App/review_log.csv`: `timestamp, transaction_ref, status, investigator, note, risk_score, tier`; status ∈ {New, Under review, Reviewed – no fraud found, Escalated}. The log is append-only, and the latest entry per reference is the current status.

## C10 · Power BI tables

`04_Datasets_and_Artifacts/Dashboard_Data/` (single folder):
* **Big Data (Spark):** `fact_transactions_agg`, `dim_time`, `dim_type`, `dim_amount_bucket`, `dim_fraud_status`, `fraud_transactions`, `suspicious_patterns`, `balance_patterns`, plus the MLlib tables `model_metrics`, `confusion_matrix`, `feature_importance`, `model_curves`, `predictions_by_type`.
* **Machine Learning (scikit-learn final model):** `ml_model_comparison`, `ml_cross_validation`, `ml_final_test_metrics`, `ml_confusion_matrix`, `ml_risk_tiers`, `ml_shap_importance`, `ml_test_predictions_agg` (step × type × tier × outcome).

All tables are aggregated and contain **no account identifiers**.
