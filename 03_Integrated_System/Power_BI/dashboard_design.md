# Power BI dashboard design: page-by-page specification

> **Superseded (5 Dec 2026).** This file belongs to the earlier *build-it-by-hand* kit. The finished, tested report is `Payment_Fraud_Dashboard.pbix` in this folder; its model, DAX, design and checks are in `Final_Dashboard/` (`DATA_MODEL.md`, `DAX_Measures.dax`, `PowerQuery_M_Scripts.m`, `DASHBOARD_DESIGN.md`, `POWER_BI_TEST_REPORT.md`). It is kept for reference (the Colab notebook still rewrites `power_query.m` and `expected_values.md`).

Canvas: 16:9 (1280 × 720). Theme: `fraud_theme.json` (View › Themes › Browse for themes). Page background `#f4f6f9`, visuals on white cards with no borders.
Colour rule used everywhere: **Legitimate = blue `#257de0`, Fraud = orange `#f47230`**. Models: LR blue, DT orange, RF aqua `#00b894`, GBT yellow `#f2a600`. The order is CVD-validated, so don't change it.

The working HTML version of this design is `01_Big_Data_Project/dashboard/fraud_dashboard.html`. Its screenshots are in `05_Documentation_and_Demo/Screenshots/html_*.png` and can serve as the layout reference.

## Common elements (every page)

| Element | Specification |
|---|---|
| Title bar | Rectangle, fill `#0f2747`, height 60 px. Text box: "FraudLens AI · Turning Financial Data into Fraud Intelligence". Page subtitle on the right. |
| Navigation | 4 buttons (Insert › Buttons › Navigator › Page navigator), top right of the title bar |
| Slicer row (pages 1–3) | `dim_time[day]` (between slider), `dim_time[hour_of_day]` (between slider), `dim_type[type]` (tile buttons, multi-select), `dim_fraud_status[fraud_status]` (dropdown). Sync them across pages 1–3: View › Sync slicers. |
| Description | Page 1 only: one-line text box under the title, "6.36M PaySim mobile-money transactions processed with PySpark; fraud patterns and ML results". |

## Page 1: Executive Overview

| # | Visual | Fields | Notes |
|---|---|---|---|
| 1–6 | 6 × Card (new) | `[Total Transactions]`, `[Fraud Transactions]`, `[Legitimate Transactions]`, `[Total Transaction Amount]` (display units: Trillions/Billions), `[Fraud Rate]` (% 4 dp), `[Average Transaction Amount]` | Top accent line: orange for fraud cards, blue for legitimate, grey otherwise |
| 7 | 100% stacked bar | Y: two rows via a field parameter or two bars: `[Legitimate Transactions]`/`[Fraud Transactions]` and `[Legitimate Amount]`/`[Fraud Amount]` | Title "Fraud vs legitimate: share of count and value" |
| 8 | Clustered column | X: `dim_type[type]`, Y: `[Total Transactions]` | Clicking a bar cross-filters the page |
| 9 | Clustered column | X: `dim_type[type]`, Y: `[Fraud Transactions]`, colour orange | Tooltip: add `[Fraud Rate]`, `[Share of All Fraud]` |
| 10 | Line chart | X: `dim_time[day]`, Y: `[Total Transactions]` | Drill-down hierarchy: `dim_time` week › day › step |
| 11 | Line chart | X: `dim_time[day]`, Y: `[Fraud Transactions]` | Same hierarchy; reference line = average |

## Page 2: Fraud Analysis

| # | Visual | Fields | Notes |
|---|---|---|---|
| 1–5 | Cards | `[Fraud Transactions]`, `[Fraud Amount]`, `[Fraud Rate]`, `[Average Fraud Amount]`, `[Flagged Transactions]` + `[Flag Rule Recall]` | Flag Rule Recall shows the built-in rule catches 0.19% of fraud |
| 6 | Clustered column | X: `dim_type[type]`, Y: `[Fraud Transactions]` | Data labels on |
| 7 | Clustered column | X: `dim_type[type]`, Y: `[Fraud Amount]` | |
| 8 | Column | X: `dim_amount_bucket[amount_bucket]`, Y: `[Fraud Rate]` | Sort by bucket_order |
| 9 | Column | X: `dim_time[hour_of_day]`, Y: `[Fraud Rate]` | Constant line = `[Fraud Rate (Overall)]` |
| 10 | Line | X: `dim_time[step]`, Y: `[Fraud Transactions]` | Full width |
| 11 | Table | `suspicious_patterns`: pattern, matching_txns, matching_fraud, fraud_rate_pct, fraud_coverage_pct | Conditional-format data bars on the two % columns; subtitle "All 6.36M transactions; not filtered" |
| 12 | Donut (optional) | Legend `dim_type[type]`, Values `[Fraud Transactions]` | Fraud distribution by type (only 2 slices) |
| 13 | Clustered bar | Y: `ml_risk_tiers[tier]` (sorted by tier_order); X: `[Tier Fraud]`, `[Tier False Alarms]` | **False alarms vs fraud caught per risk tier** (*Watch: quantify false alarms*) |
| 14 | Line | X: `dim_time[day]`; Y: `[ML Alerts]`, `[ML False Alarms (FP)]` | Suspicious-transaction (alert) trend on the test split |

## Page 3: Transaction Analysis

| # | Visual | Fields | Notes |
|---|---|---|---|
| 1–5 | Cards | `[Total Transactions]`, `[Total Transaction Amount]`, `[Average Transaction Amount]`, `[Transactions per Hour]`, `[Origin Emptied %]` | |
| 6 | Line | X: `dim_time[step]`, Y: `[Total Transactions]` | Shows the daily cycle and the drop after step ~400 |
| 7 | Bar | Y: `dim_type[type]`, X: `[Average Transaction Amount]` | TRANSFER ≈ 910K vs PAYMENT ≈ 13K |
| 8 | Column | X: `dim_amount_bucket[amount_bucket]`, Y: `[Total Transactions]` | Amount distribution |
| 9 | Clustered column | X: Values-on-rows of `[Avg Origin Balance Before]`, `[Avg Origin Balance After]`, `[Avg Destination Balance Before]`, `[Avg Destination Balance After]`; Legend: `dim_fraud_status[fraud_status]` | Origin and destination balance analysis |
| 10 | Matrix | Rows `dim_type[type]`; values: Transactions, Total amount, Average amount, Fraud, Fraud Rate, Origin Emptied %, Origin Balance Error %, Destination Unchanged % | Type comparison |

## Page 4: Machine Learning Performance

Shows the **final model of the Machine Learning project** (scikit-learn, selected on validation PR-AUC, evaluated once on the untouched test split). The Spark MLlib tables remain available as the Big Data baseline (optional visual 9).

| # | Visual | Fields | Notes |
|---|---|---|---|
| 1 | Text box | "Final model: `[Selected Model]` · risk score is not a probability · synthetic data (upper bound; see ablation)" | |
| 2–7 | Cards | `[ML Fraud Recall]`, `[ML Alert Precision]`, `[ML F1]`, `[ML PR AUC]`, `[ML Missed Fraud (FN)]`, `[ML False Alarms (FP)]` | Recall and false alarms first: the *Watch* item |
| 8 | Clustered column | X: `ml_model_comparison[algorithm]`; Legend: `version` (default / tuned); Y: `val_PR_AUC` | **Default vs tuned** comparison |
| 9 | Table | `ml_model_comparison`: algorithm, version, val_precision, val_recall, val_F1, FN, FP, fit_s | Conditional formatting on FN and FP |
| 10 | Matrix (confusion matrix) | Rows `ml_confusion_matrix[actual_label]`, Columns `predicted_label`, Values `count` | Title: "Actual label (rows) vs model prediction (columns), test split" |
| 11 | Table | `ml_risk_tiers`: tier, score_range, transactions, actual_fraud, false_alarms, precision_in_tier, cumulative_recall | Investigation workload per tier |
| 12 | Bar | Y: `ml_shap_importance[feature]`, X: `[SHAP Importance]` | Global explainability (top 10, sorted) |
| 13 (optional) | Table | Spark MLlib `model_metrics` (feature_set slicer) | Big Data project baseline models |

## Interactivity checklist

* Slicers: day, hour, type, fraud status (pages 1–3), synced. Feature set, threshold type and model (page 4).
* Cross-filtering: the default *filter* interaction between the type/bucket/time charts on each page.
* Drill-down: `dim_time` hierarchy week › day › hour_of_day › step on the trend lines.
* Tooltips: add `[Fraud Rate]`, `[Share of All Fraud]`, `[Average Transaction Amount]` to the tooltip wells. Optionally build a tooltip page (Page information › Allow use as tooltip) with three cards.
* Navigation: page-navigator buttons on every page; bookmark "Reset filters" bound to a button.
