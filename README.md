# 🔎 FraudLens AI

**Turning Financial Data into Fraud Intelligence**
*Explainable Mobile-Money Fraud Investigation Assistant*

FraudLens AI processes 6.36 million **synthetic** PaySim mobile-money transactions with Apache Spark. It ranks TRANSFER and CASH_OUT transactions by fraud risk with a scikit-learn model and explains every score with SHAP. A Streamlit app lets human investigators review, escalate and annotate cases, and a Power BI dashboard gives managers the aggregated picture.

> Academic project (Big Data + Machine Learning courses), Field 03 · ID 11 "Payment Fraud Investigation Assistant". PaySim is **simulated** data: nothing here describes real customers or real bank transactions, and the results do **not** show real-world fraud-detection performance.

---

## Contents
[Status](#project-status-what-is-verified-and-what-is-pending) · [Problem](#problem-and-objectives) · [How it works](#how-it-works) · [Results](#results) · [Explainability](#explainable-ai) · [App](#streamlit-investigation-app) · [Power BI](#power-bi-dashboard) · [Structure](#project-structure) · [Dataset](#dataset) · [Setup](#installation-and-setup) · [Run](#how-to-run) · [Tests](#tests) · [Limitations](#limitations) · [Team](#team)

## Project status: what is verified and what is pending

| Status | Component |
|---|---|
| ✅ **Implemented and tested** (in this repository's build environment) | ML notebook executed end to end; 3 algorithms with CV and tuning; test evaluation; validation-based risk tiers; exact TreeSHAP (local accuracy < 1e-8, brute-force cross-check); saved pipeline reloads with identical scores; Streamlit app **logic** (pytest: validation, history modes, notebook-to-app score equality on all 5,123 queue rows, review log); integrated demo notebook; Power BI data tables and their consistency checks |
| 🟡 **Implemented, not yet executed** | **All PySpark stages** (ingestion, cleaning, Spark SQL, joins, Window functions, Parquet, MLlib, Power BI export, the §11c Spark → ML history export). PySpark/Java could not be installed here. The code is statically checked, its non-Spark cells were run on the full data, and its numbers come from an equivalent **pandas reference pipeline**; the first Colab run self-checks against them. **Streamlit UI in a real runtime:** tests are written (`test_app_ui_real.py`) and skip without Streamlit. Official `shap` package cross-check: runs automatically in Colab |
| ⏳ **Pending deliverables** | Streamlit screenshots (needs a real Streamlit run); team names on covers |

Details, commands and evidence: [`05_Documentation_and_Demo/FINAL_VERIFICATION_CHECKLIST.md`](05_Documentation_and_Demo/FINAL_VERIFICATION_CHECKLIST.md) and [`AUDIT_REPORT.md`](05_Documentation_and_Demo/AUDIT_REPORT.md).

## Problem and objectives

Fraud is rare (8,213 of 6,362,620 transactions, **0.129 %**), and PaySim's built-in rule flags only **16** frauds. Investigators can review only a few cases, so they need a **ranked, explained** queue, not a yes/no label.

Objectives:
1. Process the full dataset with Spark (quality checks, cleaning, Spark SQL, aggregates).
2. Rank suspicious mobile-money transactions by a risk score.
3. Explain each score, including **amount anomalies** and **destination-sequence anomalies**.
4. Support human review: view, inspect, mark reviewed, escalate, add notes.
5. Quantify **fraud recall and false alarms** (the brief's "Watch" item).

## How it works

![Architecture](03_Integrated_System/Architecture_Diagram.png)

```
PaySim CSV (6.36M rows)
  → Spark: explicit schema, quality report, lossless cleaning, 14 derived columns, Parquet (by type)
  → Spark SQL: 12 queries, 2 joins, window functions · EDA · MLlib baselines
  → Spark exports: Power BI star schema + destination history (Window over EARLIER steps only)
  → shared feature contract (fraud_assistant/features.py, same formulas as Spark)
  → ML: 3 algorithms → CV → tuning → validation selection → test once → tiers → SHAP
  → saved pipeline + model card + investigation queue
  → Streamlit app (individual investigation)  ·  Power BI (aggregated analytics)
```

**Integration status, stated honestly:** the Spark history export (`dest_step_history.parquet`) is the designed hand-over. Until Spark runs, the ML notebook computes the identical-by-definition table from the raw CSV with the shared module (brute-force-tested), and a test compares the Spark file automatically once it exists. The ML project does not consume the full cleaned Parquet: Spark's cleaning removes no rows and changes no values, and the base features use the same formulas.

| Layer | Technology |
|---|---|
| Big Data | Apache Spark / PySpark (DataFrames, Spark SQL, Window functions, Parquet, MLlib), Google Colab + Drive |
| Machine Learning | scikit-learn 1.9.1 (Logistic Regression, Random Forest, HistGradientBoosting), pandas, NumPy |
| Explainability | Exact path-dependent TreeSHAP (built in, verified), plain-language reasons; official `shap` as an optional cross-check |
| App | Streamlit |
| BI | Microsoft Power BI Desktop (DAX, Power Query M, star schema); tested HTML twin dashboard |
| Quality | pytest, notebook execution logs, cross-component consistency checks |

## Results

All metrics are on **553,414 unseen TRANSFER/CASH_OUT test transactions** (account-based split; the test split was used once). They are **not** for all transaction types: PAYMENT, CASH_IN and DEBIT contain no fraud in PaySim and are not scored.

**Model comparison (validation, refit on 1.94M training rows):**

| Algorithm | Default PR-AUC | Tuned PR-AUC | 3-fold CV PR-AUC (tuned) |
|---|---|---|---|
| Logistic Regression | 0.9955 | 0.9955 | 0.9927 ± 0.0038 |
| Random Forest | 0.9966 | 0.9966 | 0.9957 ± 0.0033 |
| **Hist Gradient Boosting** | **0.9977** | 0.9974 | 0.9961 ± 0.0029 |

**Final model (Hist Gradient Boosting, default) on test:** precision **1.0000**, recall **0.9963**, F1 **0.9982**, PR-AUC **0.9974**, ROC-AUC **0.9997**; TP 1,623 · FP 0 · FN 6 · TN 551,785.

**Risk tiers** (rule fixed on validation before the test split was used):

| Tier | Test transactions | Fraud | False alarms | Cumulative recall |
|---|---:|---:|---:|---:|
| 🔴 High (alert) | 1,623 | 1,623 | 0 | 99.63 % |
| 🟢 Low (no alert) | 551,791 | 6 | – | 100 % |

A Medium watch list is used only if a validation band below High is **≥ 5× more likely to be fraud than average and holds ≥ 5 frauds**. Validation had only 3 frauds below High (best band lift 1.7×), so there is **no Medium tier**. An earlier lift > 1 rule produced a 656-transaction "watch list" with 2 frauds (0.3 % precision), which was operationally useless. With spare capacity, investigators work down the ranked queue instead.

**Simulator-specific signal: why these numbers are an upper bound.** Without any balance feature, validation PR-AUC drops from 0.9977 to **0.4728** (recall 0.44). This is not target leakage: balances are known when a transaction is processed, and no label, rule output or account ID is a feature. It is a **PaySim shortcut**: simulated fraud almost always empties the origin account (`newbalanceOrig` = 0, `error_balance_orig`, `orig_emptied`, `amount_to_orig_balance` ≈ 1). The full-feature model is kept because the signal is legitimate within PaySim, but **external validation on real transactions is required** before any claim about real-world performance.

## Explainable AI

* **Global:** mean |SHAP| ranks `newbalanceOrig`, `error_balance_orig`, then the destination-history amount ratio (`amount_to_dest_prior_mean`), `error_balance_dest` and `dest_zero_both`.
* **Local:** every score is decomposed exactly (base value + contributions = model output) and turned into reasons such as *"The destination account had never received money before (first contact)"* or *"The amount equals the whole origin balance (account drained)"*.
* **Limits:** explanations describe the model, not causes; correlated balance features share credit.

## Streamlit investigation app

| Page | What it does |
|---|---|
| Overview | model card, test metrics, false alarms per tier, scope note, disclaimer |
| Investigation Queue | ranked unseen test transactions (5,123: all alerts, the 500 highest non-alerted, a random Low sample); filters; details; destination history; SHAP chart and reasons; review form (Under review / Reviewed – no fraud found / Escalated, investigator, notes) |
| Score New Transactions | single form or CSV upload; validation of required fields, types, ranges, missing values, unknown types, empty / malformed / oversized files; **explicit destination-history source** for uploads (unknown, this file only (flagged as partial), or file + prior-history summary) |
| Model & Explainability | comparison, test metrics, ablation, SHAP figure |
| Review Log | all decisions, downloadable CSV |

Scores are labelled **risk scores (not probabilities)**, and every page states that a flag is not proof of fraud. The app is **not deployed online**.

## Power BI dashboard

A ready-to-open **Power BI Project** is in [`03_Integrated_System/Power_BI/Final_Dashboard/`](03_Integrated_System/Power_BI/Final_Dashboard): `FraudLens_AI_Dashboard.pbip`, with the semantic model in TMDL (16 tables from the exported CSVs, 15 many-to-one relationships, 51 DAX measures) and the report in PBIR (4 pages, 55 visuals, FraudLens AI navy/blue/teal theme).

| Page | Content |
|---|---|
| Executive Overview | total transactions, fraud transactions, fraud rate, fraud amount, rule-flagged frauds; fraud vs legitimate; fraud trend by simulated day; fraud by type; type distribution |
| Fraud Investigation | risk-tier and type slicers; alerts, TP, false alarms, missed frauds, recall; tier table; fraud by tier; fraud amount by size; risk-score distribution; ranked investigation queue with the main SHAP reason |
| Transaction Analysis | type / fraud-status / day slicers; volume by type; amount distribution; daily trend; origin-emptied rate fraud vs legitimate; balance-pattern table |
| Machine Learning Performance | recorded test precision, recall, F1, ROC-AUC, PR-AUC, FP, FN; validation PR-AUC default vs tuned; comparison table of the 3 algorithms; confusion matrix; SHAP top 10; cross-validation |

**How to open it:** extract the project to `C:\FraudLens_AI` and open **`FraudLens_AI_Dashboard.pbix`** (or the `.pbip` project) in Power BI Desktop; click **Refresh** if the data folder is elsewhere (set the `DataFolder` parameter first). Step by step (preview settings, parameter, verification, refresh later): [`POWER_BI_EXECUTION_GUIDE.md`](03_Integrated_System/Power_BI/Final_Dashboard/POWER_BI_EXECUTION_GUIDE.md).

**Status:** validated by script ([`KPI_VALIDATION_REPORT.md`](03_Integrated_System/Power_BI/Final_Dashboard/KPI_VALIDATION_REPORT.md): 130/130 checks; all 44 KPIs equal the recorded project results) **and executed in Power BI Desktop 2.160** (refreshed, 4 pages verified, saved as `.pbix`).

| Executive Overview | Fraud Investigation |
|---|---|
| ![](05_Documentation_and_Demo/Screenshots/powerbi_page1_executive.png) | ![](05_Documentation_and_Demo/Screenshots/powerbi_page2_investigation.png) |
| **Transaction Analysis** | **Machine Learning Performance** |
| ![](05_Documentation_and_Demo/Screenshots/powerbi_page3_transactions.png) | ![](05_Documentation_and_Demo/Screenshots/powerbi_page4_ml.png) |

A tested HTML twin of the Big Data pages is included:

![HTML twin dashboard, page 1](05_Documentation_and_Demo/Screenshots/html_page1_executive_overview.png)

## Project structure

```
FraudLens-AI/
├── 01_Big_Data_Project/          Spark notebook, src/, Spark SQL, tests, Big_Data_Report.pdf, Big_Data_Presentation.pptx
├── 02_Machine_Learning_Project/  ML notebook (executed), Source_Code/fraud_assistant, Outputs, XAI_Results, tests, report, slides
├── 03_Integrated_System/         integrated demo notebook, Streamlit_App/, Power_BI/, Shared_Data_Contracts/, diagram, report, slides
├── 04_Datasets_and_Artifacts/    Dashboard_Data (Power BI tables), Processed_Datasets (queue), Saved_Model_Pipeline, attribution
├── 05_Documentation_and_Demo/    guides, requirements.txt, checklist, audit report, change log, test evidence, screenshots
├── pytest.ini · .gitignore · README.md
```

## Dataset

**PaySim**, *Synthetic Financial Datasets For Fraud Detection* (Kaggle: [ealaxi/paysim1](https://www.kaggle.com/datasets/ealaxi/paysim1)). E. A. Lopez-Rojas, A. Elmir, S. Axelsson, *PaySim: A financial mobile money simulator for fraud detection*, EMSS 2016. 6,362,620 rows × 11 columns, `step` = simulated hour (1–743), target `isFraud`.

The raw CSV (≈ 494 MB) is **not** in this repository. Download it from Kaggle (check the licence on the Kaggle page), then put the ZIP at the top of *My Drive* (Colab) or the CSV in `01_Big_Data_Project/data/raw/` (local). See [`Dataset_Source_and_Attribution.md`](04_Datasets_and_Artifacts/Dataset_Source_and_Attribution.md).

## Installation and setup

Python 3.10–3.13. From the repository folder (Windows shown; on macOS/Linux use `source .venv/bin/activate`):

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r 05_Documentation_and_Demo\requirements.txt
```

`scikit-learn==1.9.1` is pinned because the saved pipeline was trained with it (a test checks the installed version).

## How to run

| Step | Where | Command / action |
|---|---|---|
| 1 · Big Data notebook | Google Colab | Upload `01_Big_Data_Project/01_Big_Data_Analytics.ipynb`, put the project ZIP and the dataset ZIP in My Drive, **Runtime › Run all** (about 1–1.5 h the first time; `DEMO_MODE = True` for demos) |
| 2 · ML notebook | Colab or local Jupyter | `02_Machine_Learning_Project/02_Machine_Learning.ipynb` → Run all (about 25 min). The shipped copy is already executed |
| 3 · Integrated demo | local | `03_Integrated_System/03_Integrated_Pipeline_Demo.ipynb` → Run all (about 1 min) |
| 4 · App | local | `streamlit run 03_Integrated_System/Streamlit_App/app.py` |
| 5 · Power BI | Windows | open `03_Integrated_System/Power_BI/Final_Dashboard/FraudLens_AI_Dashboard.pbip` → Refresh → Save as `.pbix` (`POWER_BI_EXECUTION_GUIDE.md`) |

Step-by-step instructions: [`EXECUTION_GUIDE.md`](05_Documentation_and_Demo/EXECUTION_GUIDE.md). Demo scripts: [Big Data](05_Documentation_and_Demo/BIG_DATA_DEMO_GUIDE.md) · [ML](05_Documentation_and_Demo/ML_DEMO_GUIDE.md) · [Integrated](05_Documentation_and_Demo/INTEGRATED_DEMO_GUIDE.md).

## Tests

```bash
python -m pytest            # all suites, configured in pytest.ini
```

Latest run in the build environment: **56 passed, 14 skipped** (11 Spark consistency tests, 1 Spark smoke test, 1 Spark-history comparison, 1 real-Streamlit UI module). They skip because PySpark/Streamlit are not installed there. Skipped tests are not counted as passed.

## Reproducibility

Fixed seed (42); deterministic account-based split (last digit of `nameOrig`: 0–6 train, 7 validation, 8–9 test); pinned scikit-learn; model card records library versions; notebooks are generated from source scripts (`notebook_builder/`, `colab/`) and executed with real outputs embedded; execution logs in `05_Documentation_and_Demo/Test_Evidence/`.

## Limitations

* Synthetic data with a strong balance signature: results are an upper bound; real-world use needs real data, retraining, calibration, drift monitoring and a fairness review.
* No real timestamps (`step` is a simulated hour); same-hour transactions have no order, so they are never counted as history.
* Only TRANSFER and CASH_OUT are scored (no fraud examples exist for other types).
* Scores are not calibrated probabilities.
* Spark execution and real-runtime Streamlit tests are pending (see status above).

## Future improvements

Run and evidence the Spark pipeline in Colab; build the `.pbix`; validate on real or differently generated transaction data; probability calibration; drift monitoring; optional online deployment once approved.

## Academic disclaimer

University coursework for educational purposes. It is not a production fraud system and must not be used to make decisions about real people or accounts.

## Team

| Name | Student ID |
|---|---|
| Thomas Fekry | 692400168 |
| Judy Melouk | 692400103 |
| Susanah Elkess Dawoud | 692400590 |

`[Course name and code]` · `[Supervisor]` · `[Submission date]`: still to be completed by the team.

*Software licence: not yet chosen (to be confirmed by the team). The PaySim dataset is governed by its own Kaggle licence.*
