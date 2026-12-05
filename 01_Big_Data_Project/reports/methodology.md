# Methodology and processing documentation

## 1. Execution environments and what ran where

| Component | Implementation | Executed in this delivery? |
|---|---|---|
| Ingestion, cleaning, Parquet | `src/spark_processing.py`, `src/data_preprocessing.py` (PySpark) | **No.** PySpark could not be installed in the build environment (no package access). Run locally per `SETUP.md` |
| Spark SQL, joins, EDA aggregates, Power BI exports | `src/spark_sql_analysis.py` (PySpark) | **No.** Same reason |
| MLlib models | `src/feature_engineering.py`, `src/model_training.py`, `src/evaluation.py` | **No.** Same reason |
| Reference run of the same pipeline | `src/reference_pipeline.py` (pandas + scikit-learn, same `config.py` definitions) | **Yes**, on all 6,362,620 rows. Produced every number, figure and table in this delivery |
| Figures, Power BI assets, HTML dashboard | `src/eda_plots.py`, `03_Integrated_System/Power_BI/build_powerbi_assets.py`, `dashboard/build_dashboard.py` | **Yes** (they consume the exported CSVs, whichever pipeline wrote them) |
| Tests | `tests/` (pytest) | Yes: 7 passed; 12 Spark/consistency tests skip until PySpark is present |

The reference run uses identical definitions: same derived columns, same SQL logic, same split and the same threshold grid. Running the Spark pipeline therefore gives the same descriptive numbers. `tests/test_consistency.py` compares the two automatically. ML metrics can differ slightly, because Spark MLlib and scikit-learn implement the algorithms differently (for example, MLlib's GBT is classic gradient boosting while the reference uses histogram gradient boosting).

## 2. Big Data concepts as used in the code

| Concept | Where / how |
|---|---|
| **Distributed processing** | `SparkSession.builder.master("local[*]")`: the driver splits the 493.5 MB file into partitions (about 128 MB each by default, so 4 input partitions). One task per partition runs on every core. The same code runs unchanged on a YARN/Kubernetes cluster by changing the master URL |
| **DataFrames** | Typed, schema-aware distributed tables. The schema is declared explicitly (`RAW_SCHEMA`), which avoids an inference pass over the whole file |
| **Transformations vs actions** | `filter`, `withColumn`, `groupBy`, `join` only build a logical plan (*transformations*). `count`, `collect`, `write`, `show` execute it (*actions*). `quality_report()` deliberately batches all null counts into one `select` so the file is scanned once, not 11 times |
| **Lazy evaluation and Catalyst** | `add_derived_columns()` chains 14 `withColumn` calls without touching data. Catalyst merges them into a single projection (see `.explain()` in notebook 02) |
| **Partitioning** | `repartition("type")` + `write.partitionBy("type")` creates one Parquet folder per type, so `WHERE type IN ('TRANSFER','CASH_OUT')` reads only about 44 % of the data (partition pruning). `spark.sql.shuffle.partitions` is lowered from 200 to 16 for a single machine; AQE coalesces further |
| **Caching** | `df.cache()` in `spark_sql_analysis.py`, because about 20 queries reuse the same DataFrame. The train/validation/test splits are cached in `model_training.py` because each model reads them several times. `unpersist()` frees memory |
| **Serialization** | Kryo serializer configured (faster and more compact than Java serialization for shuffled data). Parquet provides columnar, compressed on-disk storage (snappy) |
| **Joins** | q11: per-destination aggregate joined back to transactions (sort-merge join on a high-cardinality key). q12: per-type benchmark with a `BROADCAST` hint, so the 5-row table is copied to every executor and the large side is not shuffled |
| **Spark SQL** | Temp view `transactions`; 12 queries including window functions (`SUM(SUM(isFraud)) OVER ()`), CTEs, `percentile_approx`, `UNION ALL` |
| **MLlib** | `VectorAssembler`, `StandardScaler`, `Pipeline`, four classifiers with `weightCol`, `BinaryClassificationEvaluator`, `pyspark.ml.stat.Correlation`, model persistence (`PipelineModel.save/load`) |

**Why Spark for this dataset:** a single pandas process needs about 2–3 GB of RAM for this file once string identifiers are loaded, and it runs on one core. The data will only grow (the full simulation is about 4× larger). Spark processes partitions in parallel, spills to disk instead of failing, and scales out with no code change. Power BI receives only an 11,720-row aggregate instead of 6.36M rows.

## 3. Preprocessing decisions

1. Explicit schema; `PERMISSIVE` read mode.
2. Cleaning rules (`clean_transactions`) are each counted and logged. All counts are 0 on this file, so **no rows are discarded**.
3. Balance inconsistencies are **kept** and turned into features (`error_balance_orig/dest`). They are part of PaySim's behaviour, not entry errors.
4. Identifiers are never used as features and never exported to Power BI. `nameOrig` is used only to derive the split digit. `nameDest` is used only for the destination-concentration join.
5. `isFlaggedFraud` is excluded from the models: it is the output of a rule, not an observed attribute.

## 4. Feature engineering

| Feature | Rationale |
|---|---|
| `amount` | Fraud amounts are larger |
| `is_transfer` | Type encoding: one binary indicator is enough, because only TRANSFER and CASH_OUT are modelled |
| `hour_of_day` | Fraud rate is 16–22 % at night |
| 4 raw balances | Account state |
| `orig_balance_diff`, `dest_balance_diff` | Money that actually moved |
| `error_balance_orig`, `error_balance_dest` | Inconsistency between amount and balance change |
| `orig_emptied`, `dest_zero_both` | Binary indicators found in EDA |
| `amount_to_orig_balance` | `amount / (oldbalanceOrg + 1)`: about 1 when the whole balance is moved |

Deliberately **not** used: identifiers; `isFlaggedFraud`; `step`/`day` (fraud is uniform in time while legitimate volume is not, so the model would learn the simulation calendar); destination-account aggregates (they are computed over the full period, which would use future information).

## 5. Machine-learning protocol

* **Scope:** TRANSFER + CASH_OUT = 2,770,409 rows, 8,213 frauds. The other 3.59M rows contain no fraud and are classified legitimate by rule.
* **Split (leakage-safe, reproducible):** last digit of the numeric part of `nameOrig`: 0–6 train (1,940,219 rows, 5,707 fraud), 7 validation (276,776, 877), 8–9 test (553,414, 1,629). The split is deterministic, so it is identical in Spark and pandas. It is also disjoint by origin account and approximately stratified (verified: fraud share per digit 0.28–0.32 %).
* **Imbalance:** balanced class weights from the training split only: fraud weight 169.99, legitimate weight 0.5015. Passed as `weightCol` / `sample_weight`. Undersampling was rejected because it would discard about 99 % of the legitimate data.
* **Scaling:** `StandardScaler` (fitted on train only) for logistic regression; trees are scale-invariant.
* **Models:** Logistic Regression; Decision Tree (depth 10, min 20 per leaf); Random Forest (50 trees, depth 12, 50 % subsampling, sqrt features); Gradient-Boosted Trees (60 iterations, depth 5, learning rate 0.1). Seed 42.
* **Threshold:** for each model, the probability threshold maximising F1 on the **validation** split (grid 0.01–0.99). Metrics are reported at 0.5 and at the tuned threshold.
* **Model selection:** highest validation PR-AUC. The test split is used once, only for the final numbers.
* **Ablation (leakage check):** every model is retrained with `amount`, `is_transfer` and `hour_of_day` only (no balance information).
* **Overfitting check:** training vs test PR-AUC.
* **Metrics:** accuracy, precision, recall, F1, confusion matrix, ROC-AUC, PR-AUC (scikit-learn: average precision; Spark: `areaUnderPR`).
