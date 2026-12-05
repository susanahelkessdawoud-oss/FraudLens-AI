> **Finished report (recommended):** `Payment_Fraud_Dashboard.pbix` in this folder, tested in Power BI Desktop. Its source and guide are in `Final_Dashboard/` (`POWER_BI_EXECUTION_GUIDE.md`). This page is the manual fallback.

> **Superseded (5 Dec 2026).** This file belongs to the earlier *build-it-by-hand* kit. The finished, tested report is `Payment_Fraud_Dashboard.pbix` in this folder; its model, DAX, design and checks are in `Final_Dashboard/` (`DATA_MODEL.md`, `DAX_Measures.dax`, `PowerQuery_M_Scripts.m`, `DASHBOARD_DESIGN.md`, `POWER_BI_TEST_REPORT.md`). It is kept for reference (the Colab notebook still rewrites `power_query.m` and `expected_values.md`).

# Power BI guide: connect the Spark outputs and build the dashboard

> **Status.** A `.pbix` file is **not** included: it can only be created in Power BI Desktop on Windows. Everything needed to build the report is here: the data tables, the Power Query scripts, the DAX measures, the theme, a layout spec, a working HTML reference dashboard and the expected KPI values. Building the report takes about 1–2 hours by following the steps below.

## 0. Prerequisites

* Windows 10/11 with **Power BI Desktop** (free, Microsoft Store). Power BI Desktop does **not** run in Google Colab; the report is built on your PC.
* `04_Datasets_and_Artifacts/Dashboard_Data/` holds the tables. It ships with the reference-run tables. After you run `01_Big_Data_Analytics.ipynb` (Spark) and `02_Machine_Learning.ipynb`, it holds your own Spark and ML outputs (both notebooks verify them).

## 1. Get the Spark output from Google Drive onto Windows

Pick **one** option:

| Option | How | DataFolder value |
|---|---|---|
| **A. Google Drive for desktop** (recommended: Refresh picks up new Colab runs) | Install *Google Drive for desktop*, sign in; Drive appears as drive `G:` | `G:\My Drive\FraudLens_AI\04_Datasets_and_Artifacts\Dashboard_Data\` |
| **B. Use the ZIP directly** | Extract `FraudLens_AI_FINAL_VERIFIED.zip` on Windows (it already contains the tables), e.g. to `C:\PFIA\` | `C:\PFIA\FraudLens_AI\04_Datasets_and_Artifacts\Dashboard_Data\` |

Everything else you need is in `03_Integrated_System/Power_BI/` (this guide, DAX, theme, `power_query.m`, `expected_values.md`).

## 2. Load the data

1. Open Power BI Desktop › **Transform data** › **Manage parameters › New parameter**: name `DataFolder`, type *Text*, current value = the path from step 1 **including the trailing backslash**.
2. For each block in `03_Integrated_System/Power_BI/power_query.m`: **New Source › Blank Query › Advanced Editor**, paste the block, then rename the query to the name in its comment (for example `fact_transactions_agg`).
   *Quicker alternative:* **Get Data › Text/CSV** for each file. Then check that every numeric column is *Decimal number* or *Whole number*, and set File › Options › Regional settings to English (United States) if your Windows uses a decimal comma.
   *Parquet alternative:* the same tables exist as Parquet in `Dashboard_Data/parquet/` (after a Colab run) (**Get Data › Parquet**); types come with the file.
3. Load these 20 tables: the 13 Spark tables `fact_transactions_agg`, `dim_time`, `dim_type`, `dim_amount_bucket`, `dim_fraud_status`, `fraud_transactions`, `suspicious_patterns`, `balance_patterns`, `model_metrics`, `confusion_matrix`, `feature_importance`, `model_curves`, `predictions_by_type`, and the 7 Machine Learning tables `ml_model_comparison`, `ml_cross_validation`, `ml_final_test_metrics`, `ml_confusion_matrix`, `ml_risk_tiers`, `ml_shap_importance`, `ml_test_predictions_agg`.
4. **Close & Apply**.

## 3. Model

1. **Model view**: delete any relationships Power BI auto-detected, then create the ones listed in `data_model.md` (many-to-one, single direction).
2. **Modeling › New table**: create `DimModel` and `DimFeatureSet` (DAX in `dax_measures.md` §5) and relate them to the four model tables.
3. Sort-by-column: `dim_type[type]` by `type_order`, `dim_amount_bucket[amount_bucket]` by `bucket_order`.
4. In `dim_time`, create a hierarchy `Time` = week › day › hour_of_day › step.
5. Hide technical columns (`*_count`, `sum_*`) from report view. Measures use them; users shouldn't drag them.

## 4. Measures

Create a `_Measures` table and add every measure from `dax_measures.md`. Set their formats as given in its §6.

**Verify:** put the KPI measures on cards with no filters. They must equal `expected_values.md` exactly: Total Transactions **6,362,620**, Fraud Transactions **8,213**, Fraud Rate **0.1291 %**, and so on. Then filter type = TRANSFER: Fraud Transactions must be **4,097**.

## 5. Theme and pages

1. View › Themes › Browse for themes › `03_Integrated_System/Power_BI/fraud_theme.json`.
2. Build the four pages as specified in `dashboard_design.md`. Use `05_Documentation_and_Demo/Screenshots/html_page*.png` as the visual layout reference.
3. Sync the slicers on pages 1–3 (View › Sync slicers).
4. Add page-navigator buttons and a "Reset filters" bookmark.

## 6. Final checks before submission

| Check | How |
|---|---|
| KPIs match Spark | Cards vs `expected_values.md` / `reports/spark_sql_results/q01_overall_kpis.csv` |
| Fraud rate denominator | With type = TRANSFER, Fraud Rate must be 0.7688 % (4,097 / 532,909) |
| Slicers work | Day 1 only → Total Transactions 574,255 |
| Status slicer | Fraud status = Fraud → Total Transactions 8,213 |
| ML page | Cards equal the "Machine Learning page" section of `expected_values.md` (final model, test split) |
| Predictions vs labels | Confusion-matrix rows are actual labels, columns are predictions; titles say so |

Then **File › Save as** a new `.pbix` (the tested report is already `03_Integrated_System/Power_BI/Payment_Fraud_Dashboard.pbix`). Take one screenshot per page (Windows: `Win + Shift + S`).

## Refreshing after re-running Spark

Re-run the Colab notebook. The CSVs in `04_Datasets_and_Artifacts/Dashboard_Data/` are overwritten in place: with option A just press **Refresh** in Power BI; with option B download the folder again first.
