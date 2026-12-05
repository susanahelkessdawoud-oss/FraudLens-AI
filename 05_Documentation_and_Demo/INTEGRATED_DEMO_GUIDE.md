# FraudLens AI · INTEGRATED DEMO GUIDE: the whole system in 10–15 minutes

*How Big Data (Spark + Power BI) and Machine Learning (pipeline + SHAP + Streamlit) form one system: FraudLens AI. Nothing expensive is re-run: saved outputs from the verified runs are used.*

## A. Prepare (once, see the other guides for details)

1. The Big Data notebook has been run once in Colab. This produced `04_Datasets_and_Artifacts/Dashboard_Data/*.csv` and `Processed_Datasets/dest_step_history.parquet` on your Drive.
2. The ML notebook has been run (the shipped copy is already executed). This produced `Saved_Model_Pipeline/` and the `ml_*` Power BI tables.
3. Python environment installed (`pip install -r 05_Documentation_and_Demo/requirements.txt`).
4. Power BI: `03_Integrated_System/Power_BI/Final_Dashboard/FraudLens_AI_Dashboard.pbip` opened in Power BI Desktop, refreshed and saved as `03_Integrated_System/Power_BI/Final_Dashboard/FraudLens_AI_Dashboard.pbix` (`POWER_BI_EXECUTION_GUIDE.md`).

## B. Open these windows before you start

| # | Window | How |
|---|---|---|
| 1 | `03_Integrated_System/Final_Integrated_Presentation.pptx` | PowerPoint |
| 2 | `01_Big_Data_Project/01_Big_Data_Analytics.ipynb` in Colab, run with `DEMO_MODE = True` | shows the real Spark run in about 10–15 min; start it **before** the talk |
| 3 | `03_Integrated_System/03_Integrated_Pipeline_Demo.ipynb` | Jupyter / VS Code / Colab. It is already executed; you may Run all (about 1 min) |
| 4 | Streamlit app | `streamlit run 03_Integrated_System/Streamlit_App/app.py` → <http://localhost:8501> |
| 5 | `FraudLens_AI_Dashboard.pbix` | Power BI Desktop (fallback: `01_Big_Data_Project/dashboard/fraud_dashboard.html` for the Big Data pages, and the ML performance slide) |

## C. Script

| Time | Window | Action | What to explain |
|---|---|---|---|
| 0:00 | Slides 1–2 | The idea: rank → explain → review → watch | "One dataset, one feature definition, one saved pipeline, two front-ends." |
| 1:00 | Slide 3 (architecture) | Point at the arrows from left to right | **How the data enters:** the PaySim CSV (6,362,620 rows) is read by Spark with an explicit schema, cleaned and written as Parquet. |
| 2:00 | Colab (window 2) | Scroll to Section 2/3 (row count, quality checks), Section 5 (Spark SQL), Section 11 (Power BI export ✅ checks) and **Section 11c** | **How Spark feeds ML:** Section 11c computes the destination history with a Spark Window over **earlier steps only** and checks it against a brute-force computation. The ML notebook loads it and verifies it again on 2,000 destinations. |
| 4:00 | Slide 4 (data flow and contracts) | Contracts C1–C10 | "Spark and the ML code use the same feature formulas. The app asserts the 20-feature schema when it starts." |
| 5:00 | Integrated notebook, sections 1–3 | Data scale from the Spark outputs → saved pipeline (no retraining) → five example transactions, one of them invalid | **How the saved model is used:** validate → build features (shared module) → `fraud_pipeline.joblib` → risk score → tier. The invalid row gets a friendly error message instead of a crash. |
| 7:00 | Integrated notebook, section 4 | SHAP table for one example | **How XAI explains:** exact TreeSHAP. The contributions add up to the model output, and they are turned into plain-language reasons. |
| 8:00 | Integrated notebook, sections 5–7 | Queue tiers, review demo, consistency checks (all ✅) | **How risk ranking works:** the thresholds come from validation. High = decision threshold (≥ 95 % validation precision) = alert. A Medium watch list would need a validated lift ≥ 5×; no band qualified, so it is not used. Low = no alert, but the queue stays ranked. On test: High 1,623 transactions, 0 false alarms, 99.63 % recall; 6 missed frauds in Low. |
| 9:30 | **Streamlit** | Investigation Queue → top transaction → reasons → set *Escalated* with a note → Review Log | **Streamlit = one transaction at a time:** details, sequence context, explanation, human decision. It says "flagged for review", never "fraud". |
| 11:30 | **Power BI** | Page 1 (KPIs) → Page 2 (fraud by type/hour, click CASH_OUT) → Page 4 (model comparison, confusion matrix, false alarms per tier, SHAP importance) | **Power BI = the aggregated picture for managers.** The totals (6,362,620 / 8,213) are checked against Spark SQL by notebook 1 Section 11 once it has run in Colab, and the ML numbers match the model card (verify_all.py). |
| 13:00 | Slides 6–8 | Final results, verification, limits, conclusion | "Spark scales the data, ML ranks and explains, Streamlit supports investigators, Power BI informs managers. The results are an upper bound because PaySim is synthetic." |

## D. Who does what (say this if asked)

| Question | Answered by |
|---|---|
| How much fraud is there, where, when, and how good is the model overall? | Power BI (aggregates, slicers, drill-down) |
| Is *this* transaction suspicious, why, and what did the investigator decide? | Streamlit (one transaction, SHAP reasons, review log) |
| How are 6.36M rows processed? | Spark (notebook 1) |
| How was the model built and evaluated? | ML notebook 2 |
| Do they agree? | Contracts + automated consistency checks (integrated notebook section 7, `05_Documentation_and_Demo/verification_results.json`) |

## E. If something fails live

* Colab disconnects → show the already-printed outputs of the last run, or Section 12's summary.
* Streamlit won't start → run `python -m pytest 03_Integrated_System/Streamlit_App/tests -q` to show that the logic works, and use the integrated notebook (sections 3–6 call the same functions).
* No Windows PC for Power BI → `01_Big_Data_Project/dashboard/fraud_dashboard.html` plus the ML performance slide.
