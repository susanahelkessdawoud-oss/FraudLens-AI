# 01 · Big Data Project: Financial Fraud Analytics with Apache Spark
### PySpark · Spark SQL · MLlib · Power BI. Part 1 of the *Payment Fraud Investigation Assistant*

End-to-end big-data analytics on **6,362,620 PaySim mobile-money transactions** (493.5 MB, synthetic). Spark ingests, validates and cleans the data, analyses fraud with Spark SQL and joins, and trains four MLlib baseline classifiers. It exports a star schema for the Power BI dashboard and (Section 11c) the destination-history table used by the Machine Learning project (`../02_Machine_Learning_Project`).

## ▶ Run it in Google Colab (primary environment)

1. Upload **`Payment_Fraud_Investigation_Assistant_COMPLETE.zip`** and the **dataset ZIP** (Kaggle `archive (3).zip`, or the CSV) to the top level of **My Drive**.
2. Open <https://colab.research.google.com> › **File › Upload notebook** › **`01_Big_Data_Project/01_Big_Data_Analytics.ipynb`**.
3. **Runtime › Run all** and allow Drive access. The notebook extracts the project to `My Drive/Payment_Fraud_Investigation_Assistant/`, installs Java/PySpark, and writes:
   * Power BI tables → `04_Datasets_and_Artifacts/Dashboard_Data/`
   * `04_Datasets_and_Artifacts/Processed_Datasets/dest_step_history.parquet` (ML input, Section 11c)
   * Parquet, Spark SQL results, figures and models → `01_Big_Data_Project/…`
   The first run takes about 1–1.5 h; finished steps are reused after a disconnect.
4. Power BI on Windows: `../03_Integrated_System/Power_BI/powerbi_guide.md`.
5. Presentation: `../05_Documentation_and_Demo/BIG_DATA_DEMO_GUIDE.md` (`DEMO_MODE = True`, nothing expensive re-run).

> **Verification status.** PySpark (and Java) could not be installed in the environment where this package was built, and Colab can't be opened from it. So:
> * The notebook's non-Spark cells were executed for real on the full dataset (with Spark results substituted from the reference run): `colab/test_notebook_harness.py`.
> * The Spark-only cells (profiling actions, Parquet write, Spark SQL execution, MLlib training, live re-scoring, the Section 11c history export) were statically checked and reviewed. **Their first real execution is your first Colab run.** Each of them ends with ✅/❌ self-checks against the known values (Section 11c compares Spark's history with a brute-force computation).
> * The descriptive numbers in `04_Datasets_and_Artifacts/Dashboard_Data/`, the report and the slides come from `src/reference_pipeline.py` (pandas + scikit-learn, same definitions, full data). `tests/test_consistency.py` (run in Section 11) checks that Spark reproduces them.
> * No `.pbix` is included: Power BI Desktop only runs on Windows. `../03_Integrated_System/Power_BI/` has everything needed to build it, and `dashboard/fraud_dashboard.html` is a working, tested twin of the Big Data pages.

## Headline results (reference run)

| | |
|---|---|
| Transactions / fraud | 6,362,620 / 8,213 (**0.1291 %**) |
| Data quality | 0 missing values · 0 duplicates · 0 rows discarded |
| Where fraud happens | only TRANSFER (4,097; 0.77 %) and CASH_OUT (4,116; 0.18 %) |
| Strongest pattern | amount = whole origin balance → 8,018 rows, 100 % fraud, 97.6 % of all fraud |
| Built-in rule `isFlaggedFraud` | catches 16 frauds (0.19 %) |
| Best model (Random Forest, all features) | precision **1.000**, recall **0.996**, F1 **0.998**, PR-AUC **0.998** on 553,414 test rows (6 missed, 0 false alarms) |
| Same task without balance features | best PR-AUC **0.34** (Decision Tree). The full-feature score relies on a simulator balance artifact, so treat it as an upper bound |

## Course-requirement folders → where they are

| Requested item | Location in this folder |
|---|---|
| Notebook | `01_Big_Data_Analytics.ipynb` (12 sections + 11c; built from `colab/nb_part*.py`) |
| Source code | `src/` (Spark modules), `colab/` (notebook builder + tests), `notebooks/` (local-Jupyter alternative) |
| Spark SQL | `src/spark_sql_analysis.py` (12 queries, 2 joins); results `reports/spark_sql_results/` (written by Spark) and `reports/reference_results/` |
| Outputs | `data/processed/eda/`, `reports/figures/`, `models/reference/`; Power BI tables in `../04_Datasets_and_Artifacts/Dashboard_Data/` |
| Report | `Big_Data_Report.pdf` (builder: `reports/build_report.py`) |
| Presentation | `Big_Data_Presentation.pptx` (builder + notes: `presentation/`) |
| Architecture | `diagrams/system_architecture.png`; integrated view: `../03_Integrated_System/Architecture_Diagram.png` |
| Tests | `tests/` (pytest) |
| Demo guide | `../05_Documentation_and_Demo/BIG_DATA_DEMO_GUIDE.md` |

## Quick start (local machine instead of Colab)

```bash
pip install -r requirements.txt               # needs Java 17 for PySpark, see SETUP.md
# place the CSV in data/raw/
python src/run_pipeline.py                    # Spark: process → sql → ml → plots
python ../03_Integrated_System/Power_BI/build_powerbi_assets.py   # Power Query script, expected values
python dashboard/build_dashboard.py           # rebuild the HTML dashboard from Spark output
python reports/build_report.py                # rebuild the PDF report (needs playwright)
pytest -q                                     # all tests incl. Spark vs reference
```

Then open `dashboard/fraud_dashboard.html`, and build the Power BI report with `../03_Integrated_System/Power_BI/powerbi_guide.md`.

## Pipeline

`CSV → Spark ingestion (explicit schema) → quality report & logged cleaning → derived columns → Parquet (partitioned by type) → Spark SQL / joins / aggregates → EDA → MLlib baselines → evaluation → Dashboard_Data/*.csv → Power BI`, plus `Spark Window → dest_step_history.parquet → ML project`.

See `reports/methodology.md` (Spark concepts: lazy evaluation, partitioning, caching, joins) and `../03_Integrated_System/Shared_Data_Contracts/DATA_CONTRACTS.md`.

## Dataset

PaySim (synthetic), Kaggle `ealaxi/paysim1`; Lopez-Rojas, Elmir & Axelsson, EMSS 2016. Not included in the ZIP: see `../04_Datasets_and_Artifacts/Dataset_Source_and_Attribution.md` and `reports/dataset_documentation.md`.
