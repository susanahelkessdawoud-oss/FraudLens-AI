# FraudLens AI · Execution guide: run everything from beginning to end

Two environments, as planned: **Google Colab** (Spark + ML notebooks) and **your Windows PC** (Streamlit app + Power BI Desktop).
The ZIP already contains the saved model, the investigation queue and the Power BI tables. You can **demo without running anything heavy**
(see the three demo guides); this guide is for reproducing all results yourself.

## 0 · One-time setup

| Where | What |
|---|---|
| Google Drive | Upload **`FraudLens_AI_FINAL_VERIFIED.zip`** and the Kaggle dataset ZIP (**`archive (3).zip`**, contains `PS_20174392719_1491204439457_log.csv`) to the **top level of My Drive** |
| Windows PC | Install **Python 3.11 or 3.12** (python.org, tick "Add to PATH") and **Power BI Desktop** (Microsoft Store). Extract the same COMPLETE ZIP, e.g. to `C:\PFIA\` |
| Windows PC (terminal in the extracted `FraudLens_AI` folder) | `python -m venv .venv` → `.venv\Scripts\activate` → `pip install -r 05_Documentation_and_Demo\requirements.txt` |

Dataset source and attribution: `04_Datasets_and_Artifacts/Dataset_Source_and_Attribution.md`. The dataset is **not** inside the project ZIP.

## 1 · Big Data project (Colab, about 1–1.5 h the first time)

1. <https://colab.research.google.com> › **File › Upload notebook** › `01_Big_Data_Project/01_Big_Data_Analytics.ipynb`.
2. **Runtime › Run all**, then allow Drive access. The notebook extracts the COMPLETE ZIP into `My Drive/FraudLens_AI/`, installs Java/PySpark, processes all 6,362,620 rows, runs Spark SQL, trains the MLlib baselines and writes:
   * Power BI tables → `04_Datasets_and_Artifacts/Dashboard_Data/`
   * **Section 11c:** `04_Datasets_and_Artifacts/Processed_Datasets/dest_step_history.parquet` (input of the ML project)
3. Every section ends with ✅/❌ checks. If Colab disconnects, **Run all** again: finished work is skipped.
4. **File › Save a copy in Drive**, to keep the outputs as evidence.

## 2 · Machine Learning project (Colab or PC, about 30 min)

1. Open `02_Machine_Learning_Project/02_Machine_Learning.ipynb` in Colab (upload it like the first notebook), or locally with Jupyter (`pip install jupyter`, then `jupyter notebook`).
2. **Run all.** It loads the Spark history file if present (and verifies it against the Python definition), otherwise it computes the identical table. It then trains and tunes 3 algorithms, evaluates on the untouched test split, explains with SHAP and saves:
   * `04_Datasets_and_Artifacts/Saved_Model_Pipeline/` (fraud_pipeline.joblib, feature_schema.json, risk_tiers.json, model_card.json)
   * `04_Datasets_and_Artifacts/Processed_Datasets/investigation_queue.csv` (+ destination history for the queue)
   * `04_Datasets_and_Artifacts/Dashboard_Data/ml_*.csv` (Power BI ML page)
   * figures and tables → `02_Machine_Learning_Project/Outputs/`, explanations → `XAI_Results/`
3. If you trained in Colab, copy the updated `04_Datasets_and_Artifacts` folder from Drive to your PC. With *Google Drive for desktop* it is already there (`G:\My Drive\...`).

## 3 · Integrated demo notebook (about 1 min)

`03_Integrated_System/03_Integrated_Pipeline_Demo.ipynb` → Run all. Every integration check must print ✅.

## 4 · Streamlit investigation app (PC)

```bat
cd C:\PFIA\FraudLens_AI
.venv\Scripts\activate
streamlit run 03_Integrated_System\Streamlit_App\app.py
```
The browser opens at <http://localhost:8501>. The app loads the saved model (no training). Decisions are saved to `03_Integrated_System\Streamlit_App\review_log.csv`.
To test it: `python -m pytest 03_Integrated_System\Streamlit_App\tests -v` (real-Streamlit UI tests run here because Streamlit is installed).

**Model-loading note:** the saved pipeline was trained with scikit-learn **1.9.1** (pinned in requirements). If you retrain in Colab with another version, use that same version on the PC (the model card records it).

## 5 · Power BI (PC)

Open `03_Integrated_System/Power_BI/Final_Dashboard/FraudLens_AI_Dashboard.pbip` in Power BI Desktop, set the `DataFolder` parameter if your folder isn't `C:\FraudLens_AI\04_Datasets_and_Artifacts`, click **Refresh**, check the values in `KPI_VALIDATION_REPORT.md` and **Save as** `FraudLens_AI_Dashboard.pbix`. Full steps: `03_Integrated_System/Power_BI/Final_Dashboard/POWER_BI_EXECUTION_GUIDE.md` (the older manual build guide `03_Integrated_System/Power_BI/powerbi_guide.md` remains as a fallback).

**Refreshing:** after re-running notebook 1 or 2, press **Home › Refresh** in Power BI. Run `python 03_Integrated_System/Power_BI/build_powerbi_assets.py` to regenerate `power_query.m` and `expected_values.md`.

## 6 · Tests (optional, PC)

```bat
python -m pytest -v          # all suites (pytest.ini); Spark tests skip without PySpark
```
