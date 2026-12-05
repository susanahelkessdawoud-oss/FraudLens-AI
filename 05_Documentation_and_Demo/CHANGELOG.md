# Change log

## Power BI dashboard (2026-12-05)
* New `03_Integrated_System/Power_BI/Final_Dashboard/`: **FraudLens_AI_Dashboard.pbip**, a Power BI Project with a TMDL semantic model (16 tables imported from the existing CSV exports through one `DataFolder` parameter; 15 many-to-one single-direction relationships; 51 DAX measures, incl. a `KPI Check`) and a PBIR report (4 pages, 55 visuals, page navigator, slicers, navy/blue/teal theme, synthetic-data disclaimer on every page).
* Generated from one spec (`tools/pbip_spec.py`, `tools/build_pbip.py`) and validated by `tools/validate_pbip.py`: 130/130 checks; 44 KPIs equal the recorded project results (`KPI_VALIDATION_REPORT.md`).
* Readable copies: `PowerQuery_M_Scripts.m`, `DAX_Measures.dax`, `DATA_MODEL.md`, `FraudLens_AI_Theme.json`; beginner guide `POWER_BI_EXECUTION_GUIDE.md`.
* Account identifiers are removed from the investigation queue in Power Query. No data, metric or model result was changed.
* Not executed here: opening in Power BI Desktop, `.pbix`, Power BI screenshots (Desktop unavailable in the build environment).

### Power BI: executed in Desktop (5 Dec 2026)
- Opened `FraudLens_AI_Dashboard.pbip` in Power BI Desktop 2.160.1151.0 (Windows); all 16 tables refreshed; the 4 pages render with the values in `KPI_VALIDATION_REPORT.md`.
- Visual fixes after the first render: full numbers on cards (no 6M / 12bn), red fraud bars, risk score with 4 decimals, header/footer/navigator/card sizes.
- Slicer test: Transaction type = TRANSFER filters every page-3 visual (528,812 legitimate + 4,097 fraud; 96.02 % of frauds empty the origin).
- Saved `FraudLens_AI_Dashboard.pbix` (1.7 MB) and 5 screenshots `05_Documentation_and_Demo/Screenshots/powerbi_*.png`.

### Power BI: repair, rebuild and full Desktop test (5 Dec 2026, afternoon)
- **Data fix:** `time_summary.csv` and `reference_results/q03_by_step.csv` had wrong `fraud_rate_pct` values in 741 of 743 rows, 343 of them negative. The cause was an `int8` overflow in `src/reference_pipeline.py`. Fixed with an `int64` cast, and the column was recalculated from the files' own counts. A new test in `tests/test_outputs.py` checks every rate against its counts.
- **Report rebuilt as `Payment_Fraud_Dashboard`**, with the 4 required pages: Executive Overview, Fraud Analysis, Transaction Investigation and Machine Learning Performance. New content:
    - Legitimate Transactions card and volume trend;
    - fraud rate by type and a suspicious-pattern table (`suspicious_patterns` added to the model);
    - "can and cannot establish" notes;
    - risk tiers and prediction analysis on the ML page;
    - **Reset filters** buttons (Clear all slicers).
- **Metrics:** precision, recall, F1 and accuracy are now recalculated in DAX from the confusion matrix. A Metrics Check measure compares them with the notebook. The "High-risk alerts" card no longer shows (Blank) under a Low-tier filter.
- **Tested in Power BI Desktop 2.160:** 26/26 checks (`POWER_BI_TEST_REPORT.md`). Saved as `03_Integrated_System/Power_BI/Payment_Fraud_Dashboard.pbix`. 8 screenshots: 4 pages and 4 interaction tests.
- **Model size:** 17 tables, 15 relationships, 61 measures, 64 visuals. Script validation: 149/149 checks, 60 KPIs.
- **New and updated docs:** `DASHBOARD_DESIGN.md` (generated from the builder) and a rewritten `POWER_BI_EXECUTION_GUIDE.md` (open, refresh, present). The legacy hand-build files are marked as superseded.
- **Removed:** the earlier `Final_Dashboard/FraudLens_AI_Dashboard.pbix`/`.pbip` (superseded; still in git history and in the backup) and 3 screenshots of its old layout.

## FraudLens AI audit (2026-12-05), branch `fraudlens-ai-audit`

Baseline: `Payment_Fraud_Investigation_Assistant_COMPLETE.zip`, kept unchanged on branch `main`. Reasons and evidence for each change: `AUDIT_REPORT.md`.

### Changed: modelling outputs (model itself unchanged)
* **Risk-tier policy** (`ml_part_c.py`, `modeling.threshold_for_band_lift(min_frauds=…)`, `assign_tier`): the Medium tier now needs validation lift ≥ 5× and ≥ 5 frauds. It is not used for the current model. A new validation evidence table, `06_tier_policy_validation.csv`, is added.
* `risk_tiers.json` gains `medium_used`, `tiers`, a `null` `medium_threshold` and the rule text. The model card, `06_risk_tiers_test.csv` and `ml_risk_tiers.csv` were regenerated.
* **Investigation queue**: all High alerts + the 500 highest-scoring non-alerted transactions + 3,000 random Low (5,123 rows; previously 5,279).
* **ML notebook re-executed end to end** (`Test_Evidence/ml_notebook_execution.log`). Test metrics are identical to the baseline.
* Plain-language reasons are clearer for `error_balance_orig` and `amount_to_orig_balance` (zero balance / account drained).

### Changed: Streamlit app
* Explicit destination-history source for CSV uploads (unknown / this file only / file + prior summary), with a warning for partial history and a `history_source` column.
* Batch history is built from all rows (all types). Explanations use the same features as scoring (a consistency bug is fixed).
* `read_uploaded_csv` (empty, non-UTF-8, malformed, too many rows) and `validate_prior_history`.
* Tier handling reads `risk_tiers.json`. The model-input column order is asserted before scoring.
* `FRAUDLENS_REVIEW_LOG` environment override. FraudLens AI branding, scope note, review-log download.

### Added: tests
* `pytest.ini` at the root; `03_Integrated_System/Streamlit_App/tests/{conftest.py, test_app_logic.py, test_app_ui_stub.py, test_app_ui_real.py}` replace the script `test_app.py`.
* `02_Machine_Learning_Project/tests/test_features.py` (history brute force, same-step exclusion, label independence, split, Spark ↔ Python comparison when the Spark file exists).
* The BD notebook harness skips under pytest and validates its arguments.
* Result: 56 passed, 14 skipped (`Test_Evidence/pytest_all.log`).

### Changed: Big Data project
* §11c Spark check strengthened (count, amount, last step; 5 multi-step destinations).
* Drive folder and ZIP names changed to `FraudLens_AI` / `FraudLens_AI_FINAL_VERIFIED.zip` (notebooks 1–3 find them automatically). Notebook regenerated and statically re-checked.
* Deck builder paths fixed; report and slides rebranded. The execution note is kept: Spark not executed, numbers from the pandas reference pipeline.
* HTML twin dashboard rebuilt and re-screenshotted (Playwright checks: totals, filters, no JS errors).

### Changed: integration and documentation
* Integration claims corrected (Spark export = designed hand-over, pending a Spark run; values from the reference pipeline).
* Reports (3), presentations (3), architecture diagram, demo guides (3), execution guide, contracts (C6, C8), Power BI docs, the verification checklist (new verification matrix) and READMEs updated.
* New: root `README.md` (GitHub landing page), `.gitignore`, `AUDIT_REPORT.md`, this change log, `Demo_Inputs/` tests.
* `verify_all.py` now re-checks all queue rows and the ZIP.
* Removed superseded evidence logs (`streamlit_app_tests.log`, `big_data_pytest.log`; replaced by `pytest_all.log`) and the old `test_app.py` script (replaced by the pytest modules).

### Not changed
Model, features, split, hyperparameters, test-set results, the balance-feature sensitivity analysis, Spark code logic (apart from the §11c check), Power BI data model and DAX.
