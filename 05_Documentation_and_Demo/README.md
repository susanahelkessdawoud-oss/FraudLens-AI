# FraudLens AI: documentation hub
*Turning Financial Data into Fraud Intelligence* · Explainable Mobile-Money Fraud Investigation Assistant
### Big Data (PySpark, Spark SQL, Power BI) + Machine Learning (scikit-learn, SHAP, Streamlit): one integrated project
**Field 03 · ID 11.** Rank suspicious mobile-money transactions for human investigation, explain amount and sequence anomalies with XAI, and support review in an investigation app. *Watch: synthetic data; quantify false alarms and fraud recall.*

Dataset: **PaySim** (Kaggle `ealaxi/paysim1`), 6,362,620 **synthetic** transactions. It is not included in the ZIP; see `04_Datasets_and_Artifacts/Dataset_Source_and_Attribution.md`.

---

## OPEN THIS → RUN THIS → SHOW THIS

| Goal | OPEN THIS | RUN THIS | SHOW THIS |
|---|---|---|---|
| Big Data course | `01_Big_Data_Project/01_Big_Data_Analytics.ipynb` in Google Colab | Runtime › Run all (first time `DEMO_MODE = False`, about 1–1.5 h; on demo day `True`, about 10–15 min) | Spark profiling of 6.36M rows, lazy plan, Spark SQL, MLlib baselines, Power BI export checks → `BIG_DATA_DEMO_GUIDE.md` |
| Machine Learning course | `02_Machine_Learning_Project/02_Machine_Learning.ipynb` (Colab or Jupyter) | Run all (about 25 min; already executed, outputs saved inside) | EDA, 3 algorithms default vs tuned, test evaluation, risk tiers, SHAP, then the Streamlit app → `ML_DEMO_GUIDE.md` |
| Integrated demo | `03_Integrated_System/03_Integrated_Pipeline_Demo.ipynb` | Run all (about 1 min) | Spark → features → saved pipeline → ranking → SHAP → review, plus the app and Power BI → `INTEGRATED_DEMO_GUIDE.md` |
| Investigation app | terminal in the project folder | `streamlit run 03_Integrated_System/Streamlit_App/app.py` | Queue → transaction → reasons → escalate with a note |
| Power BI | Power BI Desktop (Windows) | open `03_Integrated_System/Power_BI/Payment_Fraud_Dashboard.pbix` (Refresh after new data) | 4 pages: executive overview, fraud analysis, transaction investigation, ML performance |

Full reproduction from scratch: **`EXECUTION_GUIDE.md`**. Every requirement with its evidence: **`FINAL_VERIFICATION_CHECKLIST.md`**.

## What is where

| Folder | Purpose | Main files |
|---|---|---|
| `01_Big_Data_Project/` | Big Data course: PySpark ingestion, cleaning, Spark SQL (12 queries, 2 joins), EDA, MLlib baselines, Power BI star-schema export, Spark export of destination history for ML | `01_Big_Data_Analytics.ipynb`, `src/`, `Big_Data_Report.pdf`, `Big_Data_Presentation.pptx`, `README.md` (folder map) |
| `02_Machine_Learning_Project/` | ML course, sections 01–08: problem, cleaning, EDA, preprocessing and new features, 3 algorithms (default vs tuned, CV), evaluation, error analysis, reliability, SHAP, deployment artifacts | `02_Machine_Learning.ipynb` (executed), `Source_Code/fraud_assistant/` (features, modelling, XAI), `Models/`, `Outputs/`, `XAI_Results/`, `Machine_Learning_Report.pdf`, `Machine_Learning_Presentation.pptx` |
| `03_Integrated_System/` | How the two projects form one system | `03_Integrated_Pipeline_Demo.ipynb`, `Streamlit_App/` (app + tests), `Power_BI/` (guide, DAX, M, model, design), `Shared_Data_Contracts/DATA_CONTRACTS.md`, `Architecture_Diagram.png`, `Integration_Report.pdf`, `Final_Integrated_Presentation.pptx` |
| `04_Datasets_and_Artifacts/` | Shared hand-over files between the parts | `Dashboard_Data/` (Power BI tables), `Processed_Datasets/` (investigation queue), `Saved_Model_Pipeline/` (fitted pipeline, schema, tiers, model card), `Dataset_Source_and_Attribution.md` |
| `05_Documentation_and_Demo/` | Instructions and evidence | this README, `requirements.txt`, `EXECUTION_GUIDE.md`, 3 demo guides, `FINAL_VERIFICATION_CHECKLIST.md`, `verification_results.json`, `Screenshots/` |
| `05_Documentation_and_Demo/Submission_Audit/` | Submission audit for the professor | audit PDF (requirement matrices, submission checklist, GitHub review); `README.md` with later changes and the GitHub details |

## How the system works (one paragraph)

Spark reads all 6,362,620 rows with an explicit schema, checks quality, derives columns and writes Parquet. Spark SQL and joins produce the analysis, and an aggregated star schema feeds Power BI. A Spark **Window** computes, for every destination account, how often and how much it received **in earlier steps only**. It is the designed sequence-anomaly input of the ML project: once Spark has written it, the ML notebook and a test verify it against the Python definition; until then (as in this package) the ML notebook computes the same table in Python. The ML notebook builds the 19 shared features (20 model inputs with the learned amount z-score) with **one shared module** (`fraud_assistant/features.py`, the same formulas as Spark). It compares Logistic Regression, Random Forest and Histogram Gradient Boosting (default, then tuned with cross-validation), selects on validation PR-AUC, and evaluates once on the untouched test split. It sets risk tiers from validation evidence (High = alert, Low = no alert; a Medium watch list was tested against a pre-registered rule and is not used), explains every score with exact TreeSHAP and saves **one fitted pipeline**. The **Streamlit app** loads that pipeline (no retraining), validates new inputs, ranks unseen transactions, shows plain-language reasons and records investigator decisions (review, escalate, notes). **Power BI** shows the aggregated picture: fraud patterns, model comparison, confusion matrix, and false alarms and recall per risk tier.

## Honest scope notes

* **PaySim is synthetic.** Its fraud rows carry a balance signature. Without balance features, validation PR-AUC falls to about 0.47 (about 0.34 for the Spark MLlib baseline), so the near-perfect full-feature results are an **upper bound**, not a real-world expectation.
* Scores are **risk scores, not calibrated probabilities**. A flag means "worth a human look", **never confirmed fraud**.
* **Spark code** was statically checked and its non-Spark logic was executed with a stand-in. PySpark and Java could not be installed where this package was built, so the **first real Spark execution is your Colab run**. Every Spark step prints ✅/❌ self-checks.
* The **Streamlit app's logic** is fully tested. The UI was smoke-tested with a Streamlit stand-in, because the Streamlit package could not be installed here. Launch it locally to see it. There is **no online deployment**.
* The **`.pbix` file** has to be built in Power BI Desktop on Windows, from the provided guide, DAX, M script, data model and expected values.
