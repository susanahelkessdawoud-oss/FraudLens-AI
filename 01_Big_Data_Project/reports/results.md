# Results

Source: `04_Datasets_and_Artifacts/Dashboard_Data/model_metrics.csv` and the other tables in `04_Datasets_and_Artifacts/Dashboard_Data/`, produced by the reference run (`reports/reference_ml_log.txt`). Test split: 553,414 TRANSFER/CASH_OUT transactions, of which 1,629 are fraud.

## 1. Descriptive KPIs (all 6,362,620 transactions)

| KPI | Value |
|---|---|
| Total transactions | 6,362,620 |
| Fraud / legitimate | 8,213 / 6,354,407 |
| Fraud rate (fraud ÷ all transactions) | 0.1291 % |
| Total amount | 1.144 trillion |
| Fraud amount | 12.06 billion (1.05 % of value) |
| Average amount (all / fraud) | 179,862 / 1,467,967 |
| Built-in rule `isFlaggedFraud` | 16 flagged, all fraud: recall 0.19 % |

## 2. Model comparison: all features, threshold tuned on validation

| Model | Threshold | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC | TP | FP | FN | Train PR-AUC |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Logistic Regression | 0.99 | 0.9977 | 0.5905 | 0.7311 | 0.6533 | 0.9924 | 0.7015 | 1,191 | 826 | 438 | 0.6989 |
| Decision Tree | 0.99 | 1.0000 | 0.9975 | 0.9963 | 0.9969 | 0.9988 | 0.9968 | 1,623 | 4 | 6 | 0.9998 |
| **Random Forest** | **0.84** | **1.0000** | **1.0000** | **0.9963** | **0.9982** | **0.9992** | **0.9975** | **1,623** | **0** | **6** | 1.0000 |
| Gradient Boosting | 0.82 | 1.0000 | 0.9933 | 0.9963 | 0.9948 | 0.9992 | 0.9944 | 1,623 | 11 | 6 | 0.9933 |

Accuracies of 1.0000 are rounded; the true values are 0.99997–0.99999.

**At the default threshold 0.5** (same models): Random Forest catches 1,624 frauds (1 more) but raises 79 false alarms. Decision Tree has 208 FP and Gradient Boosting 246. Logistic Regression catches 1,578 frauds but with 17,701 false alarms (precision 0.08). Class weighting pushes probabilities upwards, which is why tuning the threshold on validation matters.

**Selected model: Random Forest** (highest validation PR-AUC, 0.9976). It misses 6 of 1,629 test frauds (5 CASH_OUT, 1 TRANSFER) and raises no false alarms at threshold 0.84. It is selected over the Decision Tree because ensembles are less sensitive to the exact training sample. Its train PR-AUC of 1.000 against test 0.9975 shows only a minimal overfitting gap.

**Feature importance (Random Forest):** `amount_to_orig_balance` 0.316, `error_balance_orig` 0.294, `orig_balance_diff` 0.079, `orig_emptied` 0.074, `oldbalanceOrg` 0.070. Everything the model relies on describes **how the origin balance relates to the amount**.

## 3. Ablation: without any balance feature (amount, type, hour only)

| Model | Threshold | Precision | Recall | F1 | PR-AUC | FN | FP | Train PR-AUC |
|---|---|---|---|---|---|---|---|---|
| Logistic Regression | 0.95 | 0.0517 | 0.1160 | 0.0715 | 0.0198 | 1,440 | 3,468 | 0.0196 |
| **Decision Tree** | 0.99 | 0.5556 | 0.3192 | 0.4055 | 0.3433 | 1,109 | 416 | 0.3899 |
| Random Forest | 0.95 | 0.3954 | 0.3192 | 0.3533 | 0.2989 | 1,109 | 795 | 0.4933 |
| Gradient Boosting | 0.98 | 0.4935 | 0.3254 | 0.3922 | 0.3199 | 1,099 | 544 | 0.3425 |

Without balances, the best model (Decision Tree, selected on validation PR-AUC 0.3645) catches only about a third of fraud. Random Forest overfits in this setting (train 0.49 vs test 0.30). Most of the predictive power therefore comes from the balance columns, and pattern P1 (amount = whole origin balance) alone isolates 97.6 % of fraud with 100 % precision. The Kaggle documentation warns that fraud rows' balances are affected by the simulator's cancellation logic. **The near-perfect full-feature scores should be read as an upper bound for this simulated dataset, not as an expected real-world performance.** The ablation gives a conservative lower bound.

## 4. Key findings

1. Fraud exists only in TRANSFER (0.77 % fraud rate) and CASH_OUT (0.18 %). PAYMENT, CASH_IN and DEBIT contain none.
2. Fraud empties the origin account (96–99 % of fraud rows) and moves exactly the full balance (97.6 %).
3. Fraud is constant over time (about 11 per hour), while legitimate traffic follows a daily cycle. Night hours have fraud rates of 16–22 %.
4. Fraud rate rises with amount: 1.9 % for 1M–10M and 5.1 % for ≥ 10M.
5. The simulator's own rule (`isFlaggedFraud`) catches 0.19 % of fraud. A balance-aware model catches 99.6 % on held-out data.
6. Accuracy is misleading: even the weakest model scores 0.991 or more.
