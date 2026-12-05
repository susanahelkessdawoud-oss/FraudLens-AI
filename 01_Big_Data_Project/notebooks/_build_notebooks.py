"""Generates the five project notebooks (plain JSON, nbformat 4)."""
import json
from pathlib import Path

HERE = Path(__file__).parent
SETUP = """import sys, os
sys.path.insert(0, os.path.abspath('../src'))
import config as C
from spark_processing import get_spark
spark = get_spark('notebook')
spark"""


def nb(cells):
    out = []
    for kind, src in cells:
        c = {"cell_type": kind, "metadata": {}, "source": src.strip("\n").splitlines(keepends=True)}
        if kind == "code":
            c.update({"execution_count": None, "outputs": []})
        out.append(c)
    return {"cells": out, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}


NOTEBOOKS = {
"01_dataset_profiling.ipynb": [
("markdown", """# 01 · Dataset profiling with PySpark
**Dataset:** PaySim synthetic mobile-money transactions (Kaggle `ealaxi/paysim1`; Lopez-Rojas, Elmir & Axelsson, EMSS 2016).

This notebook loads the full 493.5 MB CSV (6,362,620 rows) with an explicit schema and profiles it with Spark actions."""),
("code", SETUP),
("markdown", "## Load with an explicit schema\nDeclaring the schema avoids a full extra pass over the file that `inferSchema=True` would trigger. `spark.read` is a *transformation*: nothing is read until an *action* runs (lazy evaluation)."),
("code", """from spark_processing import load_raw, RAW_SCHEMA
raw = load_raw(spark)
raw.printSchema()
print('partitions:', raw.rdd.getNumPartitions())"""),
("code", """total = raw.count()      # ACTION: triggers the actual read
print(f'rows = {total:,}   columns = {len(raw.columns)}')
assert total == C.EXPECTED_ROWS"""),
("markdown", "## Missing values, duplicates, class balance"),
("code", """from pyspark.sql import functions as F
raw.select([F.sum(F.col(c).isNull().cast('int')).alias(c) for c in raw.columns]).show()
print('duplicate rows:', total - raw.distinct().count())
raw.groupBy('isFraud').count().withColumn('pct', F.round(100*F.col('count')/total, 4)).show()"""),
("code", """raw.groupBy('type').agg(F.count('*').alias('n'), F.sum('isFraud').alias('fraud')).orderBy(F.desc('n')).show()
raw.select('step','amount','oldbalanceOrg','newbalanceOrig','oldbalanceDest','newbalanceDest').describe().show()"""),
("code", """# Full quality report (same function the pipeline uses)
from spark_processing import quality_report
import json
print(json.dumps(quality_report(raw), indent=2, default=str)[:3000])"""),
],
"02_pyspark_preprocessing.ipynb": [
("markdown", """# 02 · Cleaning and derived columns
Cleaning rules (all logged, nothing silently dropped) and derived analytical columns, then a Parquet write partitioned by `type`."""),
("code", SETUP),
("code", """from spark_processing import load_raw
from data_preprocessing import clean_transactions, add_derived_columns
raw = load_raw(spark)
clean, log = clean_transactions(raw)
log"""),
("code", """enriched = add_derived_columns(clean)   # transformations only -> lazy
enriched.explain()                        # inspect the physical plan Spark built
enriched.select('step','day','hour_of_day','type','amount','orig_balance_diff','error_balance_orig',
                'orig_emptied','dest_zero_both','amount_bucket','isFraud').show(5)"""),
("markdown", "## Persist as Parquet\nParquet is columnar and compressed: later queries read only the columns they need. `repartition('type')` + `partitionBy('type')` lets queries on TRANSFER/CASH_OUT skip the other folders (partition pruning)."),
("code", """(enriched.repartition('type').write.mode('overwrite').partitionBy('type').parquet(str(C.CLEAN_PARQUET)))
check = spark.read.parquet(str(C.CLEAN_PARQUET))
print('rows written:', check.count())"""),
],
"03_spark_sql_analysis.ipynb": [
("markdown", "# 03 · Spark SQL analysis, joins and Power BI exports"),
("code", SETUP),
("code", """df = spark.read.parquet(str(C.CLEAN_PARQUET)).cache()
df.createOrReplaceTempView('transactions')
df.count()"""),
("code", """from spark_sql_analysis import QUERIES
for name in sorted(QUERIES):
    print('=====', name)
    spark.sql(QUERIES[name]).show(truncate=False)"""),
("markdown", "## Join example: destination accounts receiving several frauds\nA per-account aggregate is joined back to the transactions (sort-merge join on `nameDest`)."),
("code", """spark.sql(QUERIES['q11_join_destination_concentration']).explain()"""),
("markdown", "## Export every analytical table (EDA aggregates + Power BI model)"),
("code", """from spark_sql_analysis import run_sql, eda_aggregates, powerbi_exports
res = run_sql(spark)
eda_aggregates(spark, df)
powerbi_exports(spark, df, res)
import os; sorted(os.listdir(C.POWERBI_DIR))"""),
],
"04_exploratory_data_analysis.ipynb": [
("markdown", """# 04 · Exploratory data analysis
Aggregation happens in Spark (notebook 03); here we plot the small aggregated results. Run notebook 03 first.
Every figure is explained in `reports/eda_findings.md`."""),
("code", """import sys, os
sys.path.insert(0, os.path.abspath('../src'))
import eda_plots
eda_plots.eda()"""),
("code", """from IPython.display import Image, display
import config as C
for f in sorted(C.FIG_DIR.glob('fig0*.png')) + [C.FIG_DIR / 'fig10_amount_buckets.png']:
    display(Image(filename=str(f)))"""),
],
"05_machine_learning.ipynb": [
("markdown", """# 05 · Machine learning with Spark MLlib
* Scope: TRANSFER + CASH_OUT (the only types containing fraud): 2,770,409 rows.
* Split: deterministic on the last digit of `nameOrig` — train 70% / validation 10% / test 20%.
* Imbalance: balanced class weights from the training split (`weightCol`).
* Threshold and model chosen on **validation**; test used once for the final report.
* Ablation: every model is trained again **without balance features** (leakage check)."""),
("code", SETUP),
("code", """from feature_engineering import add_ml_features, add_class_weights, build_pipeline
data = add_ml_features(spark.read.parquet(str(C.CLEAN_PARQUET)))
data.groupBy('split','label').count().orderBy('split','label').show()"""),
("code", """train, valid, test = (data.filter(f"split = '{s}'") for s in ['train','validation','test'])
(train, valid, test), w = add_class_weights(train, [valid, test])
w"""),
("code", """from model_training import make_classifier
from evaluation import evaluate, confusion_at_thresholds, best_threshold, with_score
clf, scale = make_classifier('Random Forest')
model = build_pipeline(C.FULL_FEATURES, clf, scale).fit(train)
thr = best_threshold(confusion_at_thresholds(with_score(model.transform(valid))))
print('threshold chosen on validation:', thr)
evaluate(model.transform(test), thr)"""),
("markdown", "## Full training run (4 models × 2 feature sets, saved models, Power BI tables)"),
("code", """import model_training
model_training.main()"""),
],
}

for name, cells in NOTEBOOKS.items():
    (HERE / name).write_text(json.dumps(nb(cells), indent=1))
    print('wrote', name)
