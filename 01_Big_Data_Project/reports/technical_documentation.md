# Technical documentation

## Module reference (`src/`)

| Module | Key functions | Input → output |
|---|---|---|
| `config.py` | constants only | Paths, expected row count, types, amount buckets, split digits, feature lists, suspicious-pattern SQL rules, model names. **Every script imports from here** so that definitions stay consistent |
| `spark_processing.py` | `get_spark()`, `RAW_SCHEMA`, `load_raw()`, `quality_report()`, `write_single_csv()`, `main()` | raw CSV → `data/processed/transactions_clean.parquet` (partitioned by type) + `reports/spark_quality_report.json` |
| `data_preprocessing.py` | `clean_transactions()` → (df, log); `add_derived_columns()`; `amount_bucket_expr()` | Spark DataFrame → cleaned and enriched DataFrame (lazy) |
| `spark_sql_analysis.py` | `QUERIES` (12 SQL statements), `run_sql()`, `eda_aggregates()`, `powerbi_exports()` | Parquet → `reports/spark_sql_results/*.csv`, `data/processed/eda/*.csv`, `04_Datasets_and_Artifacts/Dashboard_Data/*.csv` |
| `feature_engineering.py` | `add_ml_features()`, `add_class_weights()`, `build_pipeline()` | Parquet → model frame with `label`, `split`, `class_weight`; MLlib `Pipeline` |
| `evaluation.py` | `with_score()`, `confusion_at_thresholds()` (99 thresholds in one aggregation), `best_threshold()`, `auc_metrics()`, `evaluate()` | predictions → metric dicts |
| `model_training.py` | `make_classifier()`, `feature_importance()`, `main()` | trains 4 models × 2 feature sets → `models/spark/*`, `model_card.json`, five model tables in `04_Datasets_and_Artifacts/Dashboard_Data/` |
| `eda_plots.py` | `eda()`, `ml()` | exported CSVs → `reports/figures/fig01–fig14.png` |
| `run_pipeline.py` | CLI `--stage process|sql|ml|plots|all` | runs the stages above in order |
| `reference_pipeline.py` | `derive()`, `sql_equivalents()`, `eda_aggregates()`, `powerbi_exports()`, `run_ml()` | pandas/scikit-learn validation run; identical output files; reference copies in `reports/reference_results/` |
| `reference_profile.py` | script | raw CSV → `reports/profile.json` |

Other builders: `03_Integrated_System/Power_BI/build_powerbi_assets.py` (Power Query M, theme, expected DAX values), `dashboard/build_dashboard.py` (HTML dashboard), `dashboard/screenshot.py` (screenshots and interaction test), `reports/build_report.py` (PDF), `presentation/build_presentation.js` (PPTX), `diagrams/make_architecture.py` (PNG), `notebooks/_build_notebooks.py` (the five notebooks).

## Output contract (`04_Datasets_and_Artifacts/Dashboard_Data/`)

Both pipelines write the same 17 files with the same columns (checked by `tests/`): `fact_transactions_agg`, `dim_time`, `dim_type`, `dim_amount_bucket`, `dim_fraud_status`, `fraud_transactions`, `kpi_summary`, `type_summary`, `time_summary`, `suspicious_patterns`, `dest_fraud_concentration`, `balance_patterns`, `model_metrics`, `confusion_matrix`, `feature_importance`, `model_curves`, `predictions_by_type`. Numbers are written without scientific notation (Spark casts doubles to DECIMAL(24,6)), with UTF-8 encoding and a header row.

## Design decisions

| Decision | Reason |
|---|---|
| Explicit schema instead of `inferSchema` | Saves a full pass over 493 MB and guarantees types |
| Parquet partitioned by `type` | Columnar compression; partition pruning for the fraud-prone types used by ML |
| `spark.sql.shuffle.partitions = 16` + AQE | 200 default partitions are overhead on one machine |
| Pre-aggregated, additive fact table for Power BI | Exact DAX totals at any filter; 11,720 rows instead of 6.36M |
| Deterministic split on `nameOrig` digit | Reproducible across Spark and pandas; disjoint accounts; ≈ stratified |
| Class weights instead of undersampling | Keeps all 2.77M rows; weights from train only |
| Threshold and model chosen on validation | The test set stays untouched until the final evaluation |
| Ablation without balance features | Quantifies the simulator artifact documented by the dataset authors |
| `NULLIF` in SQL divisions | Safe under ANSI SQL mode (default in Spark 4) |

## Tests (`tests/`)

| File | What it verifies | Status in this delivery |
|---|---|---|
| `test_outputs.py` | Row counts (6,362,620 / 8,213); fraud-rate denominator; fact table reconciles with KPIs (no rows lost); dimensions cover the fact table; no identifiers exported; model tables are internally consistent (precision/recall from counts, same test set for every model, confusion sums); split covers 2,770,409 rows | **7/7 pass** |
| `test_consistency.py` | Spark SQL results equal the reference results (11 queries) | skipped until Spark has run |
| `test_spark_smoke.py` | Cleaning log, derived columns, ML features, split and every SQL query on a tiny in-memory DataFrame | skipped until PySpark is installed |

Model save/load is checked inside both training scripts (the reloaded best model must give identical predictions). The HTML dashboard's filters are checked by `dashboard/screenshot.py`.
