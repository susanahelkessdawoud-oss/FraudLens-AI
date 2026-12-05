# FraudLens AI · BIG DATA DEMO GUIDE: live demonstration of the Big Data project (10–15 minutes)

*Part of **FraudLens AI** (Field 03 · ID 11, Payment Fraud Investigation Assistant). The ML project has its own `ML_DEMO_GUIDE.md`, and the combined demo is in `INTEGRATED_DEMO_GUIDE.md`.*

You show three things: **(1) Spark processing 6.36M rows in Google Colab, (2) the machine-learning evaluation, (3) the interactive Power BI dashboard on Windows.** Nothing expensive is recomputed live. The full processing and model training run once, *before* the demo, and their results are saved on Google Drive.

---

## A. One or more days before the demo: the full run (about 1–1.5 h, unattended)

1. Upload to the top level of **My Drive**: `FraudLens_AI_FINAL_VERIFIED.zip` and the dataset ZIP (for example `archive (3).zip`).
2. Open <https://colab.research.google.com> › **File › Upload notebook** › choose `01_Big_Data_Project/01_Big_Data_Analytics.ipynb` from the extracted ZIP. Colab saves it to `My Drive/Colab Notebooks/`, and from then on you open it from there.
3. Keep `DEMO_MODE = False`, then choose **Runtime › Run all**. Allow Drive access.
4. Wait until Section 12 shows the results table (Section 11c also exports `dest_step_history.parquet` for the ML project). Every check must show ✅. If Colab disconnects, run all again: finished steps are skipped automatically.
5. **File › Save a copy in Drive.** This keeps the notebook *with all outputs* as evidence and as your backup. Rename the copy `DEMO_backup_with_outputs.ipynb`.
6. Run the ML notebook once (see `ML_DEMO_GUIDE.md`), so that the `ml_*` Power BI tables exist. On Windows, open `03_Integrated_System/Power_BI/Final_Dashboard/FraudLens_AI_Dashboard.pbip` in Power BI Desktop, click Refresh and save it as `FraudLens_AI_Dashboard.pbix` (`03_Integrated_System/Power_BI/Final_Dashboard/POWER_BI_EXECUTION_GUIDE.md`).md` in the same folder, and save it as `03_Integrated_System/Power_BI/FraudLens_AI_Dashboard.pbix`. Then take one screenshot per page into `05_Documentation_and_Demo/Screenshots/`.
7. Rehearse sections C and D below once with a timer.

## B. 30 minutes before the demo

| Step | Action | Time |
|---|---|---|
| 1 | Open the Colab notebook, set `DEMO_MODE = True`, then **Runtime › Run all** | 10–15 min (runs while you set up) |
| 2 | While it runs: open `FraudLens_AI_Dashboard.pbix` in Power BI Desktop and click **Refresh**. Clear all slicers and go to page 1 | 2 min |
| 3 | Open the backup notebook (`DEMO_backup_with_outputs.ipynb`) in a second browser tab | 1 min |
| 4 | Open `01_Big_Data_Project/dashboard/fraud_dashboard.html` in a third tab (backup dashboard, works offline) | 1 min |
| 5 | When Colab finishes: scroll to the top, collapse the sections (the table-of-contents panel on the left helps), and **do not restart the runtime** | – |

In `DEMO_MODE` the notebook still loads and profiles all 6.36M rows and runs Spark SQL for real. It only **loads** the saved Parquet, models and Power BI files instead of rebuilding them.

---

## C. The demonstration sequence (≈ 13 minutes)

| Time | Where | What to show | What to say |
|---|---|---|---|
| 0:00–1:00 | `Big_Data_Presentation.pptx` slides 1–2 | Title, problem | "Fraud is 0.13 % of 6.36 million transactions but 12 billion in value. We built a Spark pipeline, ML models and a Power BI dashboard." |
| 1:00–2:30 | **Colab Section 2–3** | Output of `✅ CSV ready … 493,534,783 bytes` and `✅ Rows = 6,362,620` | **Dataset size:** "This is the complete Kaggle PaySim file: 493.5 MB, 6.36 million rows, 11 columns, about 12× the course minimum of 500,000. Spark counted every row; there are no missing values and no duplicates. We measured that, we didn't assume it. Fraud is one transaction in 775." |
| 2:30–4:00 | **Colab Section 4** | **Re-run the Section 4 code cell live** (about 20–40 s) | **Spark:** "Defining the filter took milliseconds, because Spark is lazy: it only records the plan. `count()` is an action, so Spark scans all 6.36M rows in parallel partitions. Here is the physical plan: the filter is pushed into the file scan. These are the 4 partitions and their row counts; on a cluster each could run on a different machine." |
| 4:00–5:30 | **Colab Section 6** | Scroll the q02 and q07 outputs, then **run the 🎤 Live demo cell** | "Spark SQL over all rows: fraud exists only in TRANSFER and CASH_OUT. Rule P1, where the whole balance is transferred, is 100 % fraud and covers 97.6 % of fraud. Live question: which hours are riskiest? Spark answers in seconds: at 3–4 am, about 1 in 5 transactions is fraud." |
| 5:30–6:30 | **Colab Section 7** | Figures 1, 5 (balance) and 6 (scatter) | "Fraudsters empty the account. In the scatter, fraud sits on the diagonal where amount = balance." |
| 6:30–9:00 | **Colab Section 10** | Comparison tables → confusion matrices → **run the live re-scoring cell** | **ML:** "Four Spark MLlib models, trained with class weights because fraud is 0.3 %. The threshold and the best model were chosen on a validation set; the test set of 553,414 transactions was used once. Accuracy is ≥ 0.99 for *every* model, so it is useless here; we use recall, precision and PR-AUC. The Random Forest catches about 99.6 % of fraud with almost no false alarms. Now I reload the saved model from Google Drive and re-score all test transactions live, with no retraining: same result. **Critically**, without balance features recall drops to about a third. The simulator's balance signature makes this dataset easier than reality, so we report the full-feature result as an upper bound." |
| 9:00–9:30 | **Colab Section 11** | The ✅ list of the Power BI verification | "Spark exported a star schema to Drive: 11,720 fact rows instead of 6.36M, verified: all keys match, totals equal 6,362,620." |
| 9:30–13:00 | **Power BI Desktop** | Pages 1–4 with the filters below | see section D |
| 13:00–14:00 | Last slides of `Big_Data_Presentation.pptx` | Key findings, conclusion | "Spark makes the pipeline scale; Power BI makes it usable by analysts." |

### If something goes wrong
* **Colab is slow or disconnected:** switch to the tab `DEMO_backup_with_outputs.ipynb` and walk through the saved outputs. Say: "this is the saved run from <date>".
* **Power BI won't open:** use `01_Big_Data_Project/dashboard/fraud_dashboard.html`, which has the same Big Data pages, filters and data.

---

## D. Power BI: what to click and what to say

Start with **all slicers cleared** on page 1.

### Page 1: Executive Overview (≈ 1 min)
* **Say:** "Six KPIs computed with DAX on the Spark export: 6,362,620 transactions, 8,213 fraudulent, fraud rate 0.13 %, total value 1.14 trillion."
* **Demo 1, cross-filter:** click the **TRANSFER** bar in *Transactions by type*. "Every visual filters: TRANSFER has 532,909 transactions and 4,097 frauds, a rate of 0.77 %." Click again to clear.
* **Demo 2, drill-down:** on the transaction trend, use the drill-down arrow (week › day). "Legitimate volume collapses after day ~17; fraud stays flat."

### Page 2: Fraud Analysis (≈ 1 min)
* **Say:** "Fraud only appears in two types. The fraud rate grows with the amount, to 5 % above 10 million."
* **Demo 3, hour slicer:** set *Hour of day* to **2–4**. "At night the fraud rate jumps to about 20 %, because legitimate customers sleep and fraudsters don't." Reset.
* Point at the **suspicious-patterns table**: "Rules from Spark SQL. The simulator's own 200K rule catches only 0.19 % of fraud."

### Page 3: Transaction Analysis (≈ 45 s)
* **Demo 4, fraud-status slicer:** select **Fraud**. "Compare the balance bars: fraud empties the origin account." Switch back to **All**.
* **Say:** "Average TRANSFER is about 910K vs about 13K for PAYMENT; the type matrix compares all five types."

### Page 4: Machine Learning Performance (≈ 1 min)
* **Say:** "This page shows the final model of our ML project, trained on features computed with the same formulas as Spark. The confusion matrix shows actual labels in rows and predictions in columns. The risk-tier table is the investigator workload and its false alarms."
* **Demo 5:** point at the *default vs tuned* chart: "three algorithms, default and tuned, compared on validation."
* **Big Data baseline (optional visual 13):** the Spark MLlib table with the feature-set slicer. Switch to **Without balance features**: "This is our honesty check: PR-AUC drops to about 0.34."

---

## E. Likely professor questions: short answers

| Question | Answer |
|---|---|
| Why Spark and not pandas? | The data doesn't fit comfortably in one process and will grow (the full simulation is about 4× bigger). Spark processes partitions in parallel, spills to disk instead of crashing, and the same code runs on a cluster. pandas is used only to plot small aggregates. |
| What is lazy evaluation? | Transformations build a plan; actions execute it. Spark optimises the whole plan first (predicate pushdown, column pruning). Shown live in Section 4. |
| Why not accuracy? | 99.87 % of rows are legitimate; "never fraud" is 99.87 % accurate. We use recall, precision, F1 and PR-AUC. |
| How did you handle imbalance? | Class weights computed on the training split (fraud × ~170), so no data is thrown away; and a decision threshold tuned on validation. |
| How do you prevent leakage? | Account IDs, `isFlaggedFraud` and time-of-simulation are excluded; the split is by account; the threshold and model are chosen on validation; the test set is used once. |
| Isn't 99.8 % F1 suspicious? | Yes, and we tested it: without balance features PR-AUC falls to about 0.34 (0.47 in the ML project). PaySim's fraud rows have a balance signature (the authors note fraud balances are affected), so we report the full result as an upper bound. |
| Why is Power BI fast? | Spark pre-aggregates 6.36M rows into an 11,720-row fact table with additive columns; DAX sums stay exact under any filter. |
| Where are the results stored? | On Google Drive in `FraudLens_AI/` (Power BI tables in `04_Datasets_and_Artifacts/Dashboard_Data/`). Section 12 prints the inventory. |
