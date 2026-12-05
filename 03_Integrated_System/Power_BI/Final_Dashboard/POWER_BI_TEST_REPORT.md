# Power BI testing report: Payment_Fraud_Dashboard

**Tested on:** 5 Dec 2026, 11:44–11:53 (Cairo), Power BI Desktop 2.160.1151.0 on Windows. The project folder was `C:\FraudLens_AI`.
**Report:** `03_Integrated_System/Power_BI/Payment_Fraud_Dashboard.pbix`. It was saved from the PBIP source in `Final_Dashboard/` after a full refresh.
**Result:** 26 of 26 Desktop checks passed and 149 of 149 script checks passed. Three things were not tested; they are listed at the end.

The values were read from screenshots of the running report. They are in `05_Documentation_and_Demo/Screenshots/powerbi_*.png`.

## 1. What was inspected and what was wrong

| # | Component | Finding | Fix |
|---|---|---|---|
| 1 | `Dashboard_Data/time_summary.csv` (and `reference_results/q03_by_step.csv`) | 741 of 743 `fraud_rate_pct` values were wrong, and 343 were negative (step 3: −0.20 % instead of 0.72 %). Cause: in `src/reference_pipeline.py`, `isFraud` is `int8`, so `100 * fraud_count` overflowed for small groups. The counts were correct. | Cast to `int64` before the division (3 places). The column was recalculated from the file's own counts; every other column is unchanged. A new test in `tests/test_outputs.py` checks each rate against its counts. The Spark SQL version was never affected. |
| 2 | Previous report `FraudLens_AI_Dashboard.pbix` | It worked with no blank visuals, but its pages did not match the required structure. Page 1 had no Legitimate Transactions card and no volume trend. There was no separate Fraud Analysis page, no suspicious-pattern visual, no risk tiers or prediction analysis on the ML page, and no Reset Filters. | Rebuilt as `Payment_Fraud_Dashboard` with the four required pages (section 3). |
| 3 | ML page metrics | Precision, recall and F1 were shown as recorded values only. | They are now recalculated in DAX from the four confusion-matrix counts. A **Metrics Check** measure compares them with the notebook's recorded values and shows ✔ on the page. ROC-AUC and PR-AUC stay as recorded values, because they need per-transaction scores that Power BI does not hold. |
| 4 | Card "High-risk alerts" | It showed **(Blank)** when the risk-tier slicer was set to Low. | It now uses a measure that returns 0. |
| 5 | Legacy hand-build kit (`power_query.m`, `dax_measures.md`, `data_model.md`, `dashboard_design.md`, `expected_values.md`, `fraud_theme.json`) | These are instructions for building a report by hand; they are not used by the PBIX. `dashboard_design.md` describes features that were never built (hour slicer, drill-down hierarchy, bookmarks). `power_query.m` and `expected_values.md` are rewritten by the Colab notebook. | Kept unchanged so the notebook still works, and marked as superseded by `Final_Dashboard/`. |
| 6 | `suspicious_patterns.csv` | Exported but not loaded in the model. | Added as a table and shown on page 2. |

No Power Query error, DAX error or missing source was found. The model has 17 tables, 15 relationships and 61 measures. All relationships are many-to-one and single-direction, and there are no many-to-many relationships or ambiguous paths. The script checks this against the data (`KPI_VALIDATION_REPORT.md`, section 2).

## 2. Desktop checks (executed)

| # | Check | How | Result |
|---|---|---|---|
| 1 | Project opens | Open `Payment_Fraud_Dashboard.pbip` | ✅ Opened with 4 pages and no error |
| 2 | All queries load | Refresh now | ✅ 17 tables loaded and no query error |
| 3 | Page 1 cards | Read after refresh | ✅ 6,362,620 · 6,354,407 · 8,213 · 0.1291 % · 12,056,415,428 · 1.05 % |
| 4 | Page 1 charts | Donut, volume trend, fraud by type, volume by type | ✅ All four rendered. Fraud is 0.13 %; CASH_OUT and TRANSFER each have about 4.1K frauds |
| 5 | Page 2 cards | No filter | ✅ 8,213 · 0.1291 % · 1,467,967.30 |
| 6 | Page 2 charts and tables | Fraud rate by type, trend, amount, origin emptied, patterns, balance | ✅ TRANSFER 0.7688 %, CASH_OUT 0.1840 %; 7 patterns; 7 balance rows |
| 7 | Slicer: Transaction type = TRANSFER | Page 2 | ✅ 4,097 fraud, 0.7688 %, average 1,480,891.67; every visual filtered |
| 8 | Two slicers: TRANSFER + Fraud status = Fraud | Page 2 | ✅ 4,097, 100 %; the balance table shows only the TRANSFER Fraud row |
| 9 | Patterns table not filtered | Same filter | ✅ Unchanged (stated in its title: the table covers all transactions) |
| 10 | Reset filters, page 2 | Ctrl+click the button | ✅ Back to 8,213 · 0.1291 % with all slicers cleared |
| 11 | Page 3 cards | No filter | ✅ 1,623 · 1,623 · 0 · 6 · 99.63 % |
| 12 | Page 3 tables and charts | Tiers, fraud by tier, risk distribution, queue, explanation | ✅ All rendered; the queue is sorted by risk score |
| 13 | Slicer: Risk tier = Low | Page 3 | ✅ 0 alerts · 0 · 0 · 6 missed · 0.00 % (the tier holds only the 6 missed frauds) |
| 14 | Reset filters, page 3 | Ctrl+click | ✅ Back to 1,623 … 99.63 % |
| 15 | Page 4 cards | No filter | ✅ Precision 1.0000 · Recall 0.9963 · F1 0.9982 · ROC-AUC 0.9997 · PR-AUC 0.9974 · Accuracy 0.99999 · FP 0 · FN 6 |
| 16 | Confusion matrix | Page 4 | ✅ 1,623 / 6 / 0 / 551,785; total 553,414 |
| 17 | Model comparison | Chart and table | ✅ 6 rows; Hist Gradient Boosting default selected with PR-AUC 0.9977 |
| 18 | Cross-validation table | Page 4 | ✅ 6 rows |
| 19 | Risk tiers | Page 4 | ✅ High 1,623 / 1,623; Low 551,791 / 6 |
| 20 | Prediction analysis | Page 4 | ✅ CASH_OUT: 829 fraud, 824 alerts; TRANSFER: 800 fraud, 799 alerts (sums 1,629 and 1,623) |
| 21 | SHAP importance | Page 4 | ✅ newbalanceOrig 3.407, error_balance_orig 3.280 … (top 10; the 10th bar needs a small scroll) |
| 22 | Metrics Check | Page 4 | ✅ "✔ P, R, F1 from confusion matrix = notebook" |
| 23 | Cross-filtering | Click the CASH_OUT bar on page 1 | ✅ 2,237,500 · 4,116 · 0.1840 %; the other visuals were highlighted or filtered |
| 24 | Page navigation | Ctrl+click a navigator button | ✅ Jumped to the Machine Learning page |
| 25 | No unexpected blanks | All 4 pages, no filters | ✅ None |
| 26 | Save as PBIX | File › Save as › Power BI file | ✅ `Payment_Fraud_Dashboard.pbix` (1,698,147 bytes) contains the data model and 4 pages |

Two problems found during testing were fixed and retested: the Reset buttons were nearly invisible, and the page 4 "Prediction analysis" chart was too small. The three test rounds are shown in the screenshots.

## 3. Pages as built

| Page | Contents | Slicers |
|---|---|---|
| 1 Executive Overview | Cards: total, legitimate, fraud, fraud rate, fraud amount, fraud share of amount. Charts: fraud distribution donut, volume trend by simulated day, fraud by type, volume by type | Cross-filtering |
| 2 Fraud Analysis | Cards: fraud, fraud rate, average fraud amount. Charts: fraud rate by type, fraud trend, fraud amount by size, origin emptied (fraud vs legitimate). Tables: suspicious patterns, balance patterns | Type, fraud status, simulated day; Reset |
| 3 Transaction Investigation | Cards: alerts, TP, FP, FN, recall. Risk-tier table, fraud by tier, risk-score distribution, a "can and cannot establish" text, investigation queue | Risk tier, type; Reset |
| 4 Machine Learning Performance | 8 metric cards, PR-AUC comparison, per-algorithm table, cross-validation, confusion matrix, risk tiers, prediction analysis by type, SHAP top 10, Metrics Check | Cross-filtering |

There are no visuals for data the project does not have. PaySim has no calendar dates, so trends use the simulated day. There is no customer data, so account IDs are removed. There is no calibrated probability, so scores are labelled as risk scores.

## 4. Expected values (no filters)

The full list of 60 compared KPIs with their sources is in `KPI_VALIDATION_REPORT.md`. The main values are below.

| KPI | Value | Source |
|---|---:|---|
| Total transactions | 6,362,620 | kpi_summary.csv |
| Fraud transactions | 8,213 | kpi_summary.csv |
| Legitimate transactions | 6,354,407 | kpi_summary.csv |
| Fraud rate | 0.1291 % | 8,213 ÷ 6,362,620 |
| TRANSFER fraud / rate | 4,097 / 0.7688 % | type_summary.csv |
| CASH_OUT fraud / rate | 4,116 / 0.1840 % | type_summary.csv |
| Transactions by type | CASH_OUT 2,237,500 · PAYMENT 2,151,495 · CASH_IN 1,399,284 · TRANSFER 532,909 · DEBIT 41,432 | type_summary.csv |
| Test confusion matrix | TP 1,623 · FP 0 · FN 6 · TN 551,785 (total 553,414) | model_card.json |
| Precision / recall / F1 | 1.0000 / 0.9963 / 0.9982 | recalculated in DAX = model_card.json |
| ROC-AUC / PR-AUC | 0.9997 / 0.9974 | recorded (ml_final_test_metrics.csv) |
| Risk tiers | High: 1,623 transactions, 1,623 fraud · Low: 551,791 transactions, 6 fraud | ml_risk_tiers.csv |

## 5. Not tested

* **Refresh after moving the project folder.** The `DataFolder` parameter handles this (see the guide, step 4), but Desktop was only run from `C:\FraudLens_AI`.
* **Publishing to the Power BI Service.** This was not required.
* **Spark-produced CSV files.** The dashboard currently reads the files produced by the pandas reference pipeline. After the Colab run, refresh and compare with section 4; the totals must be identical, and `tests/test_consistency.py` checks this.
