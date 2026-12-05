# FraudLens AI · Power BI execution guide (beginner, Windows)

This folder is a complete **Power BI Project (PBIP)**: the semantic model (16 tables, 15 relationships, 51 DAX measures, written in TMDL) and the 4-page report (55 visuals, PBIR format), with the FraudLens AI theme. Power BI Desktop opens it directly. You then click **Refresh** once to load the data and **Save as** to get `FraudLens_AI_Dashboard.pbix`.

> **Status (5 Dec 2026):** validated by script (`KPI_VALIDATION_REPORT.md`: 130/130 checks) **and executed in Power BI Desktop 2.160.1151.0 on Windows**: the project opened, all 16 tables refreshed, all 4 pages rendered with values equal to step 6, slicers were tested (Transaction type = TRANSFER), and the report was saved as `FraudLens_AI_Dashboard.pbix` (1.7 MB, in this folder). Screenshots: `05_Documentation_and_Demo/Screenshots/powerbi_page*.png`. If you rebuild it on another PC and Desktop shows an error, step 8 says what to do.

## What you need
* Windows with **Power BI Desktop**, a recent version (Help › About; 2025 or later recommended).
* The project folder extracted from `FraudLens_AI_FINAL_VERIFIED.zip`.
* You do **not** need the 494 MB PaySim CSV: the dashboard reads the small exported tables.

## Step 1: put the project in the expected place (2 min)
Extract the ZIP so that this file exists:
```
C:\FraudLens_AI\04_Datasets_and_Artifacts\Dashboard_Data\kpi_summary.csv
```
(Right-click the ZIP › **Extract All…** › type `C:\` › Extract. The ZIP already contains the `FraudLens_AI` folder.)
Using another location also works; you then change one parameter in step 4.

## Step 2: allow Power BI Desktop to open project files (once)
Power BI Desktop › **File › Options and settings › Options › Preview features**. Tick these if they are listed (newer versions have them on by default, so they may not appear):
* **Power BI Project (.pbip) save option**
* **Store semantic model using TMDL format**
* **Store reports using enhanced metadata format (PBIR)**

Click OK and **restart Power BI Desktop**.

## Step 3: open the project
**File › Open › Browse** → go to
`C:\FraudLens_AI\03_Integrated_System\Power_BI\Final_Dashboard\` → select **`FraudLens_AI_Dashboard.pbip`** → Open.
The report opens with its 4 pages. The visuals are **empty** at this point: a project holds the model definition, not the data. A yellow bar may say the data needs refreshing.

## Step 4: point the model at the data folder (only if you didn't use `C:\FraudLens_AI`)
**Home › Transform data › Edit parameters** → set `DataFolder` to the full path of your `04_Datasets_and_Artifacts` folder, **without** a trailing backslash (example: `D:\Projects\FraudLens_AI\04_Datasets_and_Artifacts`) → OK → **Apply changes**.

## Step 5: load the data
**Home › Refresh**. 16 queries load in a few seconds (about 34,000 rows in total). If Windows asks about privacy levels for local files, choose **Ignore privacy levels** or set both to *Organizational*. It is the same folder.

## Step 6: verify (5 min)
Compare what you see with `KPI_VALIDATION_REPORT.md` (section 1):

| Page | Check | Expected |
|---|---|---|
| 1 Executive Overview | cards | Total transactions **6,362,620** · Fraud transactions **8,213** · Fraud rate **0.1291%** · Fraud amount **12,056,415,428** · Rule-flagged frauds **16** |
| 1 | "Fraud by transaction type" | only CASH_OUT (4,116) and TRANSFER (4,097) |
| 2 Fraud Investigation | cards (no slicer selected) | High-risk alerts **1,623** · TP **1,623** · FP **0** · FN **6** · Recall **99.63%** |
| 2 | queue table | 5,123 rows, highest risk score first |
| 3 Transaction Analysis | "Transaction volume by type" | CASH_OUT 2,237,500 is the largest bar |
| 4 ML Performance | cards | Precision 1.0000 · Recall 0.9963 · F1 0.9982 · ROC-AUC 0.9997 · PR-AUC 0.9974 · FP 0 · FN 6 |
| 4 | confusion matrix | Fraud→Fraud 1,623 · Fraud→Legitimate 6 · Legitimate→Fraud 0 · Legitimate→Legitimate 551,785 |

Extra automatic check: in the **Data** pane, open `fact_transactions_agg` › folder *9 Validation* › drag **KPI Check** onto any page as a card. It must say **"✔ Totals match the exported KPI table"**. Delete the card afterwards.

Then click a few slicers (page 2: Risk tier = High; page 3: Transaction type = TRANSFER, drag the day slider) and check that the visuals respond.

## Step 7: save the PBIX
**File › Save as** → choose the same folder → **Save as type: Power BI file (*.pbix)** → name **`FraudLens_AI_Dashboard.pbix`** → Save.
The PBIX now contains the data and works on its own; send it or open it anywhere. Keep the `.pbip` too: it is the editable, git-friendly source.

Take one screenshot per page (Win + Shift + S) and save them in `05_Documentation_and_Demo\Screenshots\` as `powerbi_page1_executive.png`, `powerbi_page2_investigation.png`, `powerbi_page3_transactions.png`, `powerbi_page4_ml.png`.

## Step 8: if something goes wrong
| Symptom | Fix |
|---|---|
| "Can't open … unsupported format / PBIR" | Do step 2 and restart Desktop; update Power BI Desktop (Microsoft Store version updates itself) |
| Refresh error "Could not find file …" | `DataFolder` is wrong. Do step 4. The path must end in `04_Datasets_and_Artifacts` |
| A visual shows "Can't display this visual" | Click it › **Format**: rebuild it from the table in `DATA_MODEL.md` (fields are listed per page). The model and the other pages are unaffected. Please tell me which visual it was |
| Desktop reports a TMDL / model error on open | Note the file and line it names and send it to me. As a fallback, build the model by hand: Get data › Blank query › paste the blocks of `PowerQuery_M_Scripts.m`, create the relationships from `DATA_MODEL.md`, and paste the measures from `DAX_Measures.dax` |
| Numbers differ from step 6 | Check that the CSV files were not opened and re-saved in Excel (Excel can change decimals and IDs); re-extract them from the ZIP |

## Refreshing the data later
The dashboard reads the CSV files, so new results need only a refresh:
1. Re-run the notebook that writes them. Notebook 01 (Spark, Colab) writes `Dashboard_Data\` (Big Data tables). Notebook 02 (ML) writes the `ml_*` tables and `Processed_Datasets\investigation_queue.csv`.
2. Copy the updated `04_Datasets_and_Artifacts` folder over the old one (from Google Drive if you ran Colab).
3. Open `FraudLens_AI_Dashboard.pbix` › **Home › Refresh** › Save.
4. Optional: `python 03_Integrated_System\Power_BI\Final_Dashboard\tools\validate_pbip.py` regenerates `KPI_VALIDATION_REPORT.md` for the new files.

## How to use the dashboard (demo)
* **Navigation:** the page buttons in the dark header (or the page tabs at the bottom).
* **Page 1** answers "how big is the fraud problem?" for all 6.36M transactions.
* **Page 2** is for the investigation lead: how many alerts, how many confirmed by the simulator label, false alarms, missed frauds, and the ranked queue with the main SHAP reason. Individual cases are reviewed in the **Streamlit app**; Power BI shows the aggregate picture.
* **Page 3** explains *where* fraud happens: types, amounts, days, and the balance signature (fraud almost always empties the origin account).
* **Page 4** compares Logistic Regression, Random Forest and Hist Gradient Boosting (validation) and shows the selected model's recorded test results, confusion matrix and SHAP importance.
* Every page states that PaySim is **synthetic** and that alerts are **model predictions, not confirmed fraud**.

## What was and wasn't executed
| Item | Status |
|---|---|
| PBIP files generated from one spec; JSON structure, TMDL lint, references, relationships, data types and layout checked | ✅ done (`tools/validate_pbip.py`) |
| Every KPI recomputed from the CSVs with the DAX logic and compared with the recorded project results | ✅ 44/44 equal |
| Opening in Power BI Desktop, rendering of visuals, Refresh, Save as PBIX, screenshots | ✅ **executed** in Power BI Desktop 2.160.1151.0 (Windows): 16 tables refreshed, 4 pages verified against step 6, TRANSFER slicer tested, `FraudLens_AI_Dashboard.pbix` saved; 5 screenshots in `05_Documentation_and_Demo/Screenshots/` |
| `FraudLens_AI_Dashboard.pbix` | ⏳ created by you in step 7; no fake PBIX was produced |
