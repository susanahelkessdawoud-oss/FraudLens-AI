# FraudLens AI · ML DEMO GUIDE: Machine Learning project live demonstration (10–15 minutes)

*FraudLens AI · Field 03 ID 11 (Payment Fraud Investigation Assistant). For the Big Data course see `BIG_DATA_DEMO_GUIDE.md`; for the combined demo see `INTEGRATED_DEMO_GUIDE.md`.*

All numbers below come from the executed notebook and `04_Datasets_and_Artifacts/Saved_Model_Pipeline/model_card.json`. Nothing has to be retrained during the demo.

---

## A. The day before (about 30 minutes, once)

1. **Python on your laptop** (Windows: install Python 3.11 from python.org and tick "Add to PATH"). In a terminal inside the extracted `FraudLens_AI` folder:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
   pip install -r 05_Documentation_and_Demo/requirements.txt
   ```
   `scikit-learn==1.9.1` is pinned because the saved pipeline was fitted with it.
2. **Test the app once:** `streamlit run 03_Integrated_System/Streamlit_App/app.py`. The browser opens at <http://localhost:8501>. Check that the Overview page shows the model card. Close it with Ctrl+C.
3. **Optional self-test:** `python -m pytest -q` from the project folder (all tests should pass; Spark tests are skipped on a PC without PySpark).
4. Have the files ready: `02_Machine_Learning.ipynb` (open it in Jupyter, VS Code or Colab; it is **already executed**, so you only scroll), `Machine_Learning_Presentation.pptx`, and `05_Documentation_and_Demo/Demo_Inputs/` (two prepared CSV files).

## B. Ten minutes before

* Run `streamlit run 03_Integrated_System/Streamlit_App/app.py` and leave the browser tab open.
* Open the notebook and the presentation in two more windows.
* Optional: delete `03_Integrated_System/Streamlit_App/review_log.csv` so that the review log starts empty.

## C. Script

| Time | Open | Show | Say |
|---|---|---|---|
| 0:00 | Slides 1–2 | Problem, users, success criteria | "Investigators can check only a few transactions. We rank all TRANSFER and CASH_OUT transactions by risk and explain each score. Fraud is 0.13 % of the data, and the existing rule catches 16 of 8,213 frauds." |
| 1:00 | Notebook **01** | Shape, dtypes, random rows, unique counts, target distribution, the leakage table | "nameOrig is 99.98 % unique, so it is used only for the split. isFlaggedFraud is the output of a rule, so we exclude it. We also explain why the balance columns are a possible simulator artifact." |
| 2:00 | Notebook **02** | Missing / duplicates table, outlier table (IQR and Z), before/after figure | "There are no missing values or duplicates. We keep the outliers, because fraud is over-represented among them, and use a log transform instead." |
| 3:00 | Notebook **03** (A→D) | Univariate figure, feature-vs-target, correlation and VIF, PCA, then the **findings table 03.D** | "Three of our findings became features: draining the account, first-contact destinations (about 63 % of frauds vs 15 % of legitimate transactions), and night-time activity." |
| 4:30 | Notebook **04** | Split table (account-based 70/10/20), feature documentation, **with vs without new features** | "Every learned step sits inside the pipeline and is fitted on training data only. The new sequence features cut logistic regression's validation errors from 21 FN / 51 FP to 8 FN / 16 FP." |
| 6:00 | Notebook **05** | CV table, tuning log, **default vs tuned** table and chart | "Three different families: a linear model, bagged trees and boosted trees. Defaults first, then 3-fold stratified CV with randomized search. Selection uses the highest validation PR-AUC: Hist Gradient Boosting (default). Tuning gains were within noise." |
| 7:30 | Notebook **06** | Test metrics, confusion matrix / ROC / PR figure, **risk-tier table** | "On 553,414 unseen transactions: 1,623 of 1,629 frauds caught, 0 false alarms, PR-AUC 0.997. Accuracy is not the headline, because it is above 0.99 for every model." Then: "This is the *Watch* item. Reviewing the High tier catches 99.63 % of fraud with 0 false alarms." Then show the **validation band table** above it: "We fixed a rule before looking at test data: a Medium watch list only if a band is at least 5× more likely to be fraud than average with at least 5 frauds. Validation had only 3 frauds below High, so there is no Medium tier. Spare capacity goes down the ranked queue instead." |
| 9:00 | Notebook **06** error analysis + reliability + ablation | FN profile, highest-scoring legitimate case, reliability diagram, time windows | "The 6 missed frauds don't drain the origin account. The scores are not calibrated, so we call them risk scores. Without balance features PR-AUC drops to about 0.47: PaySim's balance signature makes our results an upper bound." |
| 10:00 | Notebook **07** | Global SHAP bar + beeswarm, local plots | "Exact TreeSHAP: base value + contributions = model output for every row. Globally, balances dominate, then destination history and the amount anomaly." |
| 11:00 | **App › Investigation Queue** | Keep the default filter (High). Pick the first transaction | Show details, the **sequence context** line, the SHAP chart and the plain-language reasons. "Orange raises risk, blue lowers it." |
| 12:00 | Same page, **Record your decision** | Status = *Escalated*, investigator = your name, note "Account drained to a first-contact destination" → **Save decision** | "The model never says fraud. It says 'flagged for review'. A human decides, and the decision is logged." Open **Review Log** to show the saved row. |
| 13:00 | **App › Score New Transactions › CSV upload** | Leave **History source = Unknown** and upload `Demo_Inputs/new_transactions_invalid.csv` | Friendly errors for an unknown type (BITCOIN), a negative amount, text in a number field, step 0 and a missing amount; the valid row is still scored. Then upload `new_transactions_valid.csv` and point at the **history_source** column: "An uploaded file rarely contains a destination's full past, so the app never guesses: we choose unknown, this-file-only (marked partial) or file + prior summary." |
| 14:00 | Last slide | Conclusion and limitations | "A ranked, explained queue with a review workflow. It is excellent on synthetic data, and we measured why this is an upper bound." |

## D. Likely questions

* **Why PR-AUC and not accuracy?** With 0.3 % fraud in scope, "always legitimate" already has 99.7 % accuracy. PR-AUC measures the ranking of the rare class.
* **Is the score a probability?** No. The reliability diagram shows that it is not calibrated, so the app and the report say "risk score".
* **How did you avoid leakage?** Account-based split, history from earlier steps only, all learned transforms inside the pipeline, class weights instead of resampling, tiers chosen on validation, and the test split used once.
* **Why is there no Medium tier?** An earlier version had one (lift > 1 rule): 656 test cases with 2 frauds, 0.3 % precision, useless in practice. The rule is now fixed on validation: lift ≥ 5× and ≥ 5 frauds. No band qualifies (only 3 validation frauds below High, best lift 1.7×), so the queue simply stays ranked and the next-highest scores are shown for spare capacity.
* **Leakage or shortcut?** Balances are known when a transaction is processed, so they are not leakage. They are a PaySim-specific shortcut (fraud empties the account); the no-balance ablation (PR-AUC 0.47) shows how much the model depends on it, so the results need external validation on real data.
* **Was the app deployed online?** No. It runs locally with one command, and its logic is covered by automated tests.
* **Can it go to production?** Not as it is. It would need real data, retraining, calibration, drift monitoring and a fairness review.
