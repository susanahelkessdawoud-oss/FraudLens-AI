# FINAL VERIFICATION CHECKLIST: requirement mapping

Statuses: **COMPLETED AND VERIFIED** (implemented, and the verification evidence named in the row was executed) · **PARTIALLY COMPLETED** · **MISSING** · **NEEDS VERIFICATION** (implemented, but it can only be confirmed in an environment that wasn't available here) · **NOT APPLICABLE** (with justification).

"Existing status" is the state of the original Big Data project at the start of the integration phase. Evidence logs are in `05_Documentation_and_Demo/Test_Evidence/`, and the automated cross-checks are in `verification_results.json`.

**Build environment limits (apply to several rows):** PySpark/Java, Streamlit, SHAP and Power BI Desktop could not be installed or run in the environment where this package was built (no network, Linux). Substitutes used: pandas/scikit-learn reference runs on the full data, an exact TreeSHAP implementation (checked against brute-force Shapley values), and a Streamlit stand-in for UI smoke tests. Nothing in this checklist is marked as verified by a run that did not happen.

---

## A. Big Data requirements (Big Data PDF)

| Requirement | Source | Existing status | Required action | Final status / evidence |
|---|---|---|---|---|
| R1 Data collection: source, link, description, attribution, limitations | BD PDF §Technical 1, Deliverables | Done (`reports/dataset_documentation.md`) | Add a shared attribution file; explain why the dataset is not redistributed | **COMPLETED AND VERIFIED**: `04_Datasets_and_Artifacts/Dataset_Source_and_Attribution.md`; size 493,534,783 B and 6,362,620 rows asserted in notebook 1 §2 (executed by the harness) |
| R2 Data preprocessing: schema, types, missing values, duplicates, invalid values, before/after | BD PDF §2 | Done | Keep | **COMPLETED AND VERIFIED** (logic, on the full data) / **NEEDS VERIFICATION** (Spark execution): notebook §3; reference quality report 0 missing / 0 duplicates; Spark run asserts 6,362,620 rows after cleaning |
| R3 Apache Spark: DataFrames, filtering, aggregations, joins, Spark SQL, transformations | BD PDF §3 | Done: 12 SQL queries, 2 joins, Parquet partitioning, caching | **Added §11c:** Spark Window (destination history, earlier steps only) feeding ML | **NEEDS VERIFICATION**: statically checked, ANSI-safe; first execution is the Colab run, where each section prints ✅/❌ against known values (`tests/test_consistency.py`, 11 tests skipped here: "Spark pipeline not run yet") |
| R4 Data analysis: EDA, visualisations, statistics, patterns | BD PDF §4 | Done | Keep | **COMPLETED AND VERIFIED**: `reports/figures/`, `reports/eda_findings.md`; chart code executed on real aggregates |
| R5 Project-specific analysis: fraud detection + ML evaluation | BD PDF §5 | MLlib baselines (4 models, threshold tuning, ablation) | Integrate the full ML project (section B) | **COMPLETED AND VERIFIED** (reference models + ML project) / **NEEDS VERIFICATION** (MLlib numbers produced in Colab) |
| R6 Interactive dashboard: title, description, KPIs, charts, filters, findings, model results | BD PDF §6 | Power BI kit + tested HTML twin | Add ML tables and the false-alarm / tier visuals to page 4; regenerate the assets | **PARTIALLY COMPLETED**: the `.pbix` must be built on Windows (`Power_BI/powerbi_guide.md`, about 1–2 h); data, model, DAX, M and expected values are generated and checked (`build_powerbi_assets.py`). The HTML twin `01_Big_Data_Project/dashboard/fraud_dashboard.html` was tested with Playwright (totals 6,362,620 / 8,213, filters, no JS errors) |
| Phase 1: team formation and dataset selection | BD PDF Phases | Dataset done; team unknown | Fill in names | **NEEDS VERIFICATION**: team names, IDs and supervisor are placeholders on the report covers and slide 1 (not invented) |
| Phase 2: cleaning and PySpark | BD PDF | Done | – | as R2/R3 |
| Phase 3: EDA and project-specific analysis / ML | BD PDF | Done | Extended by the ML project | as R4/R5 |
| Phase 4: interactive dashboard | BD PDF | Kit | – | as R6 |
| Phase 5: integration, documentation, presentation | BD PDF | BD-only docs | Integration report, deck, guides, this checklist | **COMPLETED AND VERIFIED**: files listed in section D |
| Deliverable: source code / notebook | BD PDF | Done | Rename to `01_Big_Data_Analytics.ipynb`, new paths, §11c | **COMPLETED AND VERIFIED** (36 code cells compile; non-Spark cells executed by `colab/test_notebook_harness.py`, see `Test_Evidence/`) |
| Deliverable: dataset / link with attribution | BD PDF | Done | – | **COMPLETED AND VERIFIED** |
| Deliverable: concise report | BD PDF | Done | Update paths, add integration note | **COMPLETED AND VERIFIED**: `01_Big_Data_Project/Big_Data_Report.pdf` rebuilt and checked |
| Deliverable: presentation / demo / README | BD PDF | Done | Update guide paths | **COMPLETED AND VERIFIED**: `Big_Data_Presentation.pptx`, `BIG_DATA_DEMO_GUIDE.md`, `01_Big_Data_Project/README.md` |

## B. Machine Learning requirements (ML PDF, sections 01–08 + submission)

| Requirement | Source | Existing status | Required action | Final status / evidence (notebook `02_Machine_Learning.ipynb`, executed end-to-end, see `Test_Evidence/ml_notebook_execution.log`) |
|---|---|---|---|---|
| 01 Problem, users, why ML, objectives, outputs, measurable criteria | ML PDF p1 | Missing | Write it | **COMPLETED AND VERIFIED**: §01 markdown; criteria (recall ≥ 0.95, High precision ≥ 0.90, PR-AUC ≥ 0.90) checked in §06 |
| 01 Task type, target, features | ML PDF p1 | Partial | – | **COMPLETED AND VERIFIED**: binary classification for risk ranking; `isFraud`; 20 features (`feature_schema.json`) |
| 01 Source, collection, licence, limitations | ML PDF p1 | Partial | – | **COMPLETED AND VERIFIED**: §01 + attribution file (licence: refer to the Kaggle page; dataset not redistributed) |
| 01 Load, random records, shape, dtypes, statistics, unique counts | ML PDF p1 | Missing in ML form | Implement | **COMPLETED AND VERIFIED**: §01 outputs on all 6,362,620 rows |
| 01 Target balance; IDs, personal identifiers, leakage | ML PDF p1 | Partial | Leakage table | **COMPLETED AND VERIFIED**: 0.129 % fraud; `nameOrig`/`nameDest` = IDs (split key / history key only); `isFlaggedFraud` excluded; balance-signature risk flagged and tested (ablation) |
| 01 Who benefits, how the app is used | ML PDF p1 | Missing | – | **COMPLETED AND VERIFIED**: §01 + app Overview page |
| 02 Missing values, duplicates, invalid values, types, labels | ML PDF p1 | Done in Spark | Redo in ML with evidence | **COMPLETED AND VERIFIED**: §02 tables (0 missing, 0 duplicates, no negatives, labels in {0,1}) |
| 02 Outliers with IQR / Z; justify; before/after | ML PDF p1 | Missing | – | **COMPLETED AND VERIFIED**: `Outputs/tables/02_outliers_amount.csv`, `02_outliers_before_after.png`; kept + log-transform (fraud is over-represented among outliers) |
| 03.A Univariate: histograms, boxplots, count plots, skew | ML PDF p2 | Partial | – | **COMPLETED AND VERIFIED**: `03A_univariate.png` |
| 03.B Correlation/heatmap, scatter, feature vs target, GroupBy | ML PDF p2 | Partial | – | **COMPLETED AND VERIFIED**: `03B_correlation_scatter.png`, `03B_feature_vs_target.png` |
| 03.C VIF, unusual patterns, invalid combinations, rare categories, PCA | ML PDF p2 | Missing | – | **COMPLETED AND VERIFIED**: VIF table, balance-inconsistency checks, rare-type check, `03C_pca.png` |
| 03.D ≥ 3 evidence-based findings, linked to features and risks | ML PDF p2 | 5 BD findings | Re-derive on the training split | **COMPLETED AND VERIFIED**: `Outputs/tables/03D_findings.csv` (5 findings) |
| 04 X/y; split (group-aware) | ML PDF p3 | BD split | Same account-based split, documented | **COMPLETED AND VERIFIED**: 70/10/20 by the last digit of `nameOrig` (no account in two splits) |
| 04 Learned transforms fitted on training data only | ML PDF p3 | – | Pipeline | **COMPLETED AND VERIFIED**: amount z-score, imputer, signed-log, scaler inside the sklearn Pipeline (also inside CV folds) |
| 04 New features + documentation of created / modified / removed | ML PDF p3 | 14 BD features | +5 sequence features (Spark Window / shared module) + amount anomaly | **COMPLETED AND VERIFIED**: `04_feature_documentation.csv`; history checked by brute force |
| 04 With vs without new features | ML PDF p3 | Missing | – | **COMPLETED AND VERIFIED**: `04_with_without_new_features.csv` (LR PR-AUC 0.9877 → 0.9955; FN 21 → 8; FP 51 → 16) |
| 04 Class imbalance without leakage | ML PDF p3 | class weights | – | **COMPLETED AND VERIFIED**: `class_weight="balanced"`, no resampling |
| 05 Three justified, different algorithms | ML PDF p3 | MLlib 4 models | LR, RF, HistGB in sklearn | **COMPLETED AND VERIFIED**: §05 justification |
| 05 Defaults first; validation scores; runtime; complexity | ML PDF p3 | Partial | – | **COMPLETED AND VERIFIED**: `05_default_vs_tuned_validation.csv` (fit seconds, ms per 1k, nodes / coefficients) |
| 05 Cross-validation | ML PDF p3 | Missing | – | **COMPLETED AND VERIFIED**: 3-fold stratified CV, `05_cross_validation.csv` |
| 05 Tuning (documented) and default vs tuned; selection justified | ML PDF p3 | Missing | – | **COMPLETED AND VERIFIED**: RandomizedSearchCV log; selected **Hist Gradient Boosting (default)** on the highest validation PR-AUC (0.9977) |
| 06 Accuracy, precision, recall, F1, ROC-AUC, confusion matrix | ML PDF p4 | BD metrics | Test once | **COMPLETED AND VERIFIED**: `06_test_metrics.csv`. Test: precision 1.000, recall 0.9963, FP 0, FN 6, PR-AUC 0.9974, ROC-AUC 0.9997 |
| 06 Error analysis | ML PDF p4 | Missing | – | **COMPLETED AND VERIFIED**: `06_error_profiles.csv`; local explanations of a missed fraud and of the highest-scoring legitimate transaction (the test split has no FP) |
| 06 Reliability; no calibration claim | ML PDF p4 | Missing | – | **COMPLETED AND VERIFIED**: reliability diagram, bootstrap CIs, time windows; labelled "risk score" in the app and docs |
| 06 Select by validation, test used once | ML PDF p4 | – | – | **COMPLETED AND VERIFIED**: thresholds and tiers from validation (`risk_tiers.json`) |
| 07 SHAP global + local, clear charts, plain language | ML PDF p4 | Missing | – | **COMPLETED AND VERIFIED**: `XAI_Results/`; exact TreeSHAP, additivity error < 1e-8, brute-force check; plain-language reasons |
| 07 Domain comparison, bias and limitations | ML PDF p4 | – | – | **COMPLETED AND VERIFIED**: §07 text + reports |
| 07 Official `shap` package | ML PDF p4 (method choice) | – | – | **NEEDS VERIFICATION**: `shap` was not installable here. The notebook compares with it automatically when present (Colab has it) |
| 08 Save/reload the complete fitted pipeline | ML PDF p5 | – | – | **COMPLETED AND VERIFIED**: `fraud_pipeline.joblib` reload gives identical scores (§08, app tests) |
| 08 Streamlit UI matching the use case | ML PDF p5 | – | Build | **COMPLETED AND VERIFIED** (logic + every page smoke-tested with a stand-in) / **NEEDS VERIFICATION** (look and feel in a real browser: run `streamlit run …` once) |
| 08 Validate required fields, types, ranges, missing values, unknown categories; friendly errors | ML PDF p5 | – | – | **COMPLETED AND VERIFIED**: 8 invalid-input classes in `tests/test_app.py`; demo files in `Demo_Inputs/` |
| 08 Same feature schema as training | ML PDF p5 | – | – | **COMPLETED AND VERIFIED**: schema asserted at start-up; app scores = notebook scores (max difference < 1e-9) |
| 08 Prediction + XAI output; scores labelled, not probabilities | ML PDF p5 | – | – | **COMPLETED AND VERIFIED** |
| 08 Deploy online OR local launch guide | ML PDF p5 | – | – | **COMPLETED AND VERIFIED** (local launch guide). There is no online deployment, and none is claimed |
| Submission: code, provenance, environment file, workflow, comparison, error analysis, reliability, XAI, saved model, app, demo | ML PDF p5 | – | – | **COMPLETED AND VERIFIED**: `Source_Code/`, attribution, `requirements.txt`, notebook, report, `ML_DEMO_GUIDE.md` |

## C. Selected idea: Field 03 / ID 11, Payment Fraud Investigation Assistant

| Requirement | Source | Existing status | Required action | Final status / evidence |
|---|---|---|---|---|
| Rank suspicious mobile-money transactions for human investigation | ID 11 BUILD | Missing | Risk score + ranked queue | **COMPLETED AND VERIFIED**: `investigation_queue.csv` (unseen test transactions, ranked), app queue page |
| High / Medium / Low tiers from validation evidence | prompt §5 | Missing | – | **COMPLETED AND VERIFIED**: High ≥ 0.9990 (≥ 95 % validation precision); Medium ≥ 0.0056 (band lift > 1; a 2× rule left the band empty, as documented); Low otherwise |
| Explain amount anomalies | ID 11 XAI | Missing | Amount z-score, amount vs destination's usual inflow, amount vs balance | **COMPLETED AND VERIFIED**: features + SHAP reasons |
| Explain sequence anomalies | ID 11 XAI | Missing | Destination history from earlier steps (no invented timestamps) | **COMPLETED AND VERIFIED**: `dest_is_new`, prior count, steps since last, usual amount; limits documented (`step` = simulated hour) |
| Transaction review panel: view, inspect, why, mark reviewed, escalate, notes | ID 11 APP | Missing | – | **COMPLETED AND VERIFIED**: queue page + review form → `review_log.csv` (tested) |
| Never claim confirmed fraud | prompt | – | – | **COMPLETED AND VERIFIED**: disclaimer on every page; "Flagged for review" |
| Watch: synthetic data | ID 11 WATCH | Partial | – | **COMPLETED AND VERIFIED**: stated in every report, deck and the app; ablation without balances (validation PR-AUC 0.47) |
| Watch: quantify false alarms and fraud recall | ID 11 WATCH | Missing | Per tier | **COMPLETED AND VERIFIED**: `06_risk_tiers_test.csv`, Power BI page 4, app Overview: High 1,623 cases with 0 false alarms and 99.63 % recall; Medium 656 cases with 2 frauds and 654 false alarms → 99.75 % |

## D. Integration and delivery requirements (master prompts)

| Requirement | Final status / evidence |
|---|---|
| Spark → ML hand-over (shared pipeline) | **COMPLETED AND VERIFIED** for the Python side (the ML notebook verifies the Spark history file when present; otherwise it computes the identical table) / **NEEDS VERIFICATION** for the Spark export itself (first Colab run, self-checked) |
| Shared data contracts (input, processed, features, model I/O, score, reference, review) | **COMPLETED AND VERIFIED**: `Shared_Data_Contracts/DATA_CONTRACTS.md` (C1–C10); enforced by the checks in the integrated notebook §7 |
| Power BI = aggregates; Streamlit = individual review; no duplication | **COMPLETED AND VERIFIED** (design + guides) |
| Power BI ML tables match the model card | **COMPLETED AND VERIFIED**: `verification_results.json`, integrated notebook §7 |
| Architecture diagram | **COMPLETED AND VERIFIED**: `03_Integrated_System/Architecture_Diagram.png` |
| Integrated demo notebook | **COMPLETED AND VERIFIED**: `03_Integrated_Pipeline_Demo.ipynb`, executed (`Test_Evidence/integrated_notebook_execution.log`) |
| 3 reports (BD, ML, Integration) | **COMPLETED AND VERIFIED**: PDFs built and checked visually |
| 3 presentations | **COMPLETED AND VERIFIED**: decks built, validated and rendered |
| 3 demo guides, README, requirements, execution guide | **COMPLETED AND VERIFIED** |
| Screenshots | **PARTIALLY COMPLETED**: HTML-dashboard screenshots in `Screenshots/`. Power BI and Streamlit screenshots must be taken on your PC (no screenshots were faked) |
| `.pbix` file | **PARTIALLY COMPLETED**: Power BI Desktop is not available here; build it from the guide |
| Final ZIP without dataset, caches, secrets | **COMPLETED AND VERIFIED**: `Payment_Fraud_Investigation_Assistant_COMPLETE.zip` integrity test, contents listed |

## E. What only you can do (short list)

1. Fill in the team names, IDs, course and supervisor on the report covers and the first slides.
2. Run notebook 1 once in Colab with `DEMO_MODE = False` and check that every ✅ appears. Keep a copy of the run.
3. Build `Payment_Fraud_Dashboard.pbix` on Windows, compare it with `expected_values.md`, and take one screenshot per page into `Screenshots/`.
4. Launch the Streamlit app once and take screenshots of the queue, an explanation and the review log.

## F. Possible bonus opportunities (NOT implemented, no marks promised)

None of the provided PDFs defines bonus criteria. The items below would only be worth doing if your instructors confirm them in an official rubric:

* **Online deployment** (Streamlit Community Cloud): the ML PDF allows a "deployment link" instead of local instructions. It needs a GitHub repository and a smaller queue file. Ask whether a link earns more than local launch.
* **Probability calibration** (isotonic on validation) so the app could show calibrated probabilities. The ML PDF only requires that scores are not *mis*-labelled.
* **Automated EDA report** (listed as *optional* in ML §03.D) or **cluster views** (optional in §03.C).
* **LIME as a second XAI method**, for comparison with SHAP.
* **Power BI Service publishing / row-level security**: not mentioned in the Big Data PDF.
