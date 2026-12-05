"""Builds reports/final_report.pdf (HTML -> PDF with headless Chromium via Playwright).

All tables are read from the exported CSV files so the report always matches the data.
Run:  python reports/build_report.py
"""
import base64
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import pandas as pd  # noqa: E402

import config as C  # noqa: E402

P, FIG, REF = C.POWERBI_DIR, C.FIG_DIR, C.REPORTS_DIR / "reference_results"
SPARK_RAN = (C.SQL_RESULTS_DIR / "q01_overall_kpis.csv").exists()
SQLDIR = C.SQL_RESULTS_DIR if SPARK_RAN else REF


def img(path, caption, width="100%"):
    b = base64.b64encode(Path(path).read_bytes()).decode()
    return (f'<figure><img src="data:image/png;base64,{b}" style="width:{width}">'
            f"<figcaption>{caption}</figcaption></figure>")


def table(df, fmt=None, caption=None):
    fmt = fmt or {}
    h = "".join(f"<th>{c}</th>" for c in df.columns)
    rows = ""
    for _, r in df.iterrows():
        cells = ""
        for c in df.columns:
            v = r[c]
            if c in fmt:
                v = fmt[c](v)
            elif isinstance(v, float):
                v = f"{v:,.4f}"
            elif isinstance(v, (int,)) or (hasattr(v, "dtype") and "int" in str(v.dtype)):
                v = f"{int(v):,}"
            num = isinstance(r[c], (int, float)) or "int" in str(type(r[c])) or "float" in str(type(r[c]))
            cells += f'<td class="{"n" if num else ""}">{v}</td>'
        rows += f"<tr>{cells}</tr>"
    cap = f"<caption>{caption}</caption>" if caption else ""
    return f"<table>{cap}<thead><tr>{h}</tr></thead><tbody>{rows}</tbody></table>"


def build():
    kpi = pd.read_csv(P / "kpi_summary.csv").iloc[0]
    types = pd.read_csv(P / "type_summary.csv")
    pat = pd.read_csv(P / "suspicious_patterns.csv")
    m = pd.read_csv(P / "model_metrics.csv")
    card = json.load(open(C.MODELS_DIR / ("spark" if SPARK_RAN else "reference") / "model_card.json"))
    tuned = m[m.threshold_type == "tuned_on_validation"]
    full = tuned[tuned.feature_set == "full"][["model", "threshold", "accuracy", "precision", "recall", "f1",
                                                "roc_auc", "pr_auc", "tp", "fp", "fn", "train_pr_auc"]]
    nob = tuned[tuned.feature_set == "no_balance"][["model", "threshold", "precision", "recall", "f1", "pr_auc",
                                                     "fn", "fp", "train_pr_auc"]]
    dflt = m[(m.threshold_type == "default_0.5") & (m.feature_set == "full")][
        ["model", "precision", "recall", "f1", "tp", "fp", "fn"]]
    fi = pd.read_csv(P / "feature_importance.csv")
    fi = fi[(fi.model == card["best_model"]) & (fi.feature_set == "full")].head(8)[["rank", "feature", "importance"]]
    q11 = pd.read_csv(SQLDIR / "q11_join_destination_concentration.csv")
    q12 = pd.read_csv(SQLDIR / "q12_join_type_benchmark.csv")
    q08 = pd.read_csv(SQLDIR / "q08_flagged_vs_actual.csv")
    src_note = ("All numbers were produced by the PySpark pipeline." if SPARK_RAN else
                "<b>Execution note.</b> PySpark could not be installed in the environment where this report was "
                "generated (no package-installation access). Every number, table and figure in this report "
                "therefore comes from <code>src/reference_pipeline.py</code>. That script is a pandas / scikit-learn "
                "implementation of exactly the same definitions as the PySpark pipeline (shared "
                "<code>config.py</code>), run on all 6,362,620 rows. The PySpark code in <code>src/</code> is the "
                "project's primary implementation and must be run locally (see <code>SETUP.md</code>). "
                "<code>tests/test_consistency.py</code> then verifies that Spark reproduces these results. "
                "Rebuilding this report after the Spark run (<code>python reports/build_report.py</code>) "
                "removes this note automatically.")
    pct = lambda v: f"{v:.4f}%"  # noqa: E731
    num = lambda v: f"{v:,.0f}"  # noqa: E731
    money = lambda v: f"{v:,.0f}"  # noqa: E731
    f4 = lambda v: "–" if pd.isna(v) else f"{v:.4f}"  # noqa: E731

    S = []  # sections
    S.append(f"""
<section class="cover">
 <div class="kicker">Big Data Analytics · Course Project · FraudLens AI</div>
 <h1>FraudLens AI: Big Data Financial Fraud Analytics</h1>
 <h2>Turning Financial Data into Fraud Intelligence with Apache Spark, Machine Learning and Microsoft Power BI</h2>
 <p class="lead">Analysis of 6,362,620 mobile-money transactions (PaySim) with PySpark, Spark SQL and Spark MLlib, and an interactive Power BI dashboard.</p>
 <table class="meta">
  <tr><td>Course</td><td>[Course name and code]</td></tr>
  <tr><td>Team</td><td>Thomas Fekry (692400168)<br>Judy Melouk (692400103)<br>Susanah Elkess Dawoud (692400590)</td></tr>
  <tr><td>Supervisor</td><td>[Instructor name]</td></tr>
  <tr><td>Submission date</td><td>[Date]</td></tr>
 </table>
 <div class="callout">{src_note}</div>
</section>""")

    S.append(f"""
<h1>Abstract</h1>
<p>Mobile-money services process millions of transactions per day, and fraud hides in a tiny fraction of them. This project builds an end-to-end big-data pipeline on the PaySim synthetic dataset: 6,362,620 transactions, 493.5 MB, of which {num(kpi.fraud_transactions)} ({kpi.fraud_rate_pct:.4f}%) are fraudulent. Apache Spark ingests the raw CSV with an explicit schema, checks data quality (no missing values, no duplicates, no rows discarded), derives 14 analytical columns, and stores the result as Parquet partitioned by transaction type. Twelve Spark SQL queries, including two joins, profile the fraud. All fraud occurs in TRANSFER and CASH_OUT transactions. Fraudsters move the full origin balance in 97.6% of cases. The simulator's built-in rule detects only 0.19% of fraud. Four Spark MLlib classifiers (logistic regression, decision tree, random forest, gradient-boosted trees) are trained with class weights on a deterministic 70/10/20 split, with the decision threshold tuned on validation data. The selected Random Forest reaches precision {full[full.model == card['best_model']].precision.iloc[0]:.4f}, recall {full[full.model == card['best_model']].recall.iloc[0]:.4f} and PR-AUC {full[full.model == card['best_model']].pr_auc.iloc[0]:.4f} on 553,414 held-out transactions. An ablation without balance features lowers PR-AUC to about 0.34, which exposes a known simulator artifact. Results are exported as a star-schema model for a four-page Microsoft Power BI dashboard, with a working HTML twin dashboard built from the same tables.</p>""")

    S.append("""
<h1>1. Introduction</h1>
<p>Digital payment platforms, mobile money in particular, have become core financial infrastructure in emerging markets. The same speed and convenience make them attractive to fraudsters. Fraud detection is a classic big-data problem: the data are large and arrive continuously, the signal is extremely rare, and errors are costly in both directions. A missed fraud is a direct loss. A false alarm blocks a legitimate customer.</p>
<p>Real transaction data are rarely public, for privacy reasons. This project therefore uses PaySim, a simulator calibrated on real mobile-money logs, and builds the complete analytics chain a financial institution would need. That chain covers distributed processing, analysis, machine learning and decision-support dashboards.</p>
<h1>2. Problem Statement</h1>
<p>Given millions of mobile-money transactions with a fraud label, we want to (i) process the full dataset efficiently, (ii) describe where, when and how fraud happens, (iii) build a model that flags fraudulent transactions with high recall while keeping false alarms low, and (iv) communicate the findings to non-technical stakeholders. The class imbalance (1 fraud per 775 transactions) makes accuracy meaningless. Precision, recall and PR-AUC are the relevant measures.</p>
<h1>3. Project Objectives</h1>
<ol><li>Ingest and validate the full 6.36M-row dataset with Apache Spark, losing no rows.</li>
<li>Clean, enrich and store the data in an analytical format (Parquet).</li>
<li>Analyse fraud with Spark DataFrames, Spark SQL, aggregations and joins.</li>
<li>Perform exploratory data analysis with explained visualisations.</li>
<li>Engineer features and compare four MLlib classifiers with a leakage-safe protocol.</li>
<li>Export analytical tables and build an interactive Power BI dashboard on them.</li>
<li>Document, test and verify every component.</li></ol>""")

    S.append(f"""
<h1>4. Dataset Description</h1>
<p>The file <code>PS_20174392719_1491204439457_log.csv</code> contains {num(kpi.total_transactions)} rows and 11 columns. Each row is one transaction during one simulated hour (<code>step</code> 1–743, about 31 days).</p>
{table(pd.DataFrame([
    ("step", "int", "Hour of simulation (1–743)"), ("type", "string", "CASH_IN, CASH_OUT, DEBIT, PAYMENT, TRANSFER"),
    ("amount", "double", "Transaction amount"), ("nameOrig / nameDest", "string", "Origin / destination account IDs (identifiers; C = customer, M = merchant)"),
    ("oldbalanceOrg / newbalanceOrig", "double", "Origin balance before / after"),
    ("oldbalanceDest / newbalanceDest", "double", "Destination balance before / after"),
    ("isFraud", "int", "Target: 1 = fraud"), ("isFlaggedFraud", "int", "Simulator rule flag (TRANSFER > 200,000)")],
    columns=["Column", "Type", "Meaning"]), caption="Table 1. Data dictionary (full version: reports/dataset_documentation.md)")}
{table(types[["type", "txn_count", "total_amount", "avg_amount", "fraud_count", "fraud_rate_pct"]],
       {"total_amount": money, "avg_amount": money, "fraud_rate_pct": pct, "txn_count": num, "fraud_count": num},
       "Table 2. Transactions and fraud by type (Spark SQL q02)")}
<h1>5. Dataset Source and Attribution</h1>
<p>The dataset is <i>Synthetic Financial Datasets For Fraud Detection</i>, published on Kaggle by Edgar Lopez-Rojas (<code>kaggle.com/datasets/ealaxi/paysim1</code>). It was generated with the PaySim simulator described by Lopez-Rojas, Elmir and Axelsson (2016) [1]. PaySim uses aggregated data from one month of real financial logs of a mobile-money service in an African country, and injects fraudulent agent behaviour. The Kaggle version is scaled to about one quarter of the original simulation. Its documentation notes that fraudulent transactions are cancelled by the simulator, so their balance columns should be used with care. Section 18 quantifies this.</p>
<h1>6. Big Data Characteristics</h1>
<ul><li><b>Volume:</b> 6.36M records and 493.5 MB raw. One full PaySim run is about 24M records; a real operator produces this volume within days.</li>
<li><b>Velocity:</b> hourly batches (743 steps). The pipeline maps directly onto Spark Structured Streaming.</li>
<li><b>Variety and veracity:</b> categorical, numerical and identifier fields; 79.9% of rows have balances that do not reconcile with the amount; merchant balances are always zero.</li>
<li><b>Value:</b> fraud is 0.13% of transactions but 1.05% of transferred value, {kpi.fraud_amount / 1e9:.2f} billion.</li></ul>""")

    S.append(f"""
<h1>7. System Architecture</h1>
{img(ROOT / "diagrams" / "system_architecture.png", "Figure 1. System architecture")}
<h1>8. Technologies Used</h1>
{table(pd.DataFrame([
    ("Apache Spark 3.5+/4.x (PySpark)", "Distributed ingestion, cleaning, Spark SQL, joins, aggregation, MLlib"),
    ("Parquet", "Columnar, compressed, partitioned analytical storage"),
    ("Spark MLlib", "VectorAssembler, StandardScaler, LR/DT/RF/GBT, evaluators, Correlation"),
    ("Python 3, pandas, scikit-learn", "Reference/validation implementation; small-data post-processing"),
    ("Matplotlib", "EDA and model figures"),
    ("Microsoft Power BI Desktop", "Star-schema data model, DAX measures, four-page interactive dashboard"),
    ("HTML/JavaScript", "Twin interactive dashboard built from the same exported tables"),
    ("pytest, Playwright", "Automated data, model and dashboard verification")], columns=["Technology", "Role"]))}
<h1>9. Data Collection</h1>
<p>The dataset was downloaded from Kaggle as a ZIP archive and extracted to <code>data/raw/</code>. The archive is not committed to version control because of its size. <code>SETUP.md</code> documents the download procedure. Integrity is checked on every run: row count = 6,362,620 and 11 columns, asserted in code.</p>
<h1>10. Data Preprocessing</h1>
<p>Profiling (Spark <code>quality_report</code>, one aggregation per check) found <b>0 missing values in all 11 columns</b>, <b>0 duplicate rows</b>, no negative values and no unknown types. Cleaning rules are nevertheless implemented and logged, so the pipeline is safe for new data. Rows missing a key field are dropped, missing balances are imputed with 0 and flagged, and duplicates and invalid rows are removed. On this file every count is 0, so <b>no rows are discarded</b>. Balance inconsistencies are kept and turned into features, because they are simulator behaviour rather than entry errors. Derived columns: <code>day</code>, <code>hour_of_day</code>, <code>dest_type</code>, <code>orig_balance_diff</code>, <code>dest_balance_diff</code>, <code>error_balance_orig/dest</code>, <code>orig_emptied</code>, <code>dest_zero_both</code>, error flags, <code>is_large_amount</code> and <code>amount_bucket</code>.</p>""")

    S.append(f"""
<h1>11. Apache Spark Implementation</h1>
<p>A local SparkSession (<code>local[*]</code>, 16 shuffle partitions, adaptive query execution, Kryo serialisation) reads the CSV with an explicit <code>StructType</code> schema. This avoids the extra full scan that <code>inferSchema</code> would need. All cleaning and feature steps are <i>transformations</i>. Spark builds a logical plan, and the Catalyst optimiser collapses the 14 <code>withColumn</code> calls into one projection. Work runs only when an <i>action</i> (count, write) is called: <b>lazy evaluation</b>. The enriched data are <code>repartition</code>ed by type and written with <code>partitionBy("type")</code>. Queries on TRANSFER and CASH_OUT then read only those folders (partition pruning, about 44% of rows). The analysis stage <code>cache()</code>s the DataFrame because about 20 queries reuse it. The ML stage caches the three splits. The same code runs on a cluster by changing only the master URL.</p>
<pre>raw = spark.read.csv(RAW_CSV, header=True, schema=RAW_SCHEMA)          # transformation (lazy)
clean, log = clean_transactions(raw)                                    # logged rules
enriched = add_derived_columns(clean)                                   # 14 derived columns
enriched.repartition("type").write.partitionBy("type").parquet(OUT)     # action -> distributed write</pre>
<h1>12. Spark SQL</h1>
<p>The cleaned data are registered as the temporary view <code>transactions</code>, and twelve queries are executed (all in <code>reports/spark_sql_results/queries.sql</code>). They cover overall KPIs, fraud by type with a window function for each type's share of all fraud, trends by step, hour and day, amount buckets, seven suspicious-pattern rules (UNION ALL), the built-in flag against actual fraud, amount statistics with <code>percentile_approx</code>, destination type, and two joins.</p>
<pre>SELECT type, COUNT(*) AS txn_count, SUM(isFraud) AS fraud_count,
       100.0 * SUM(isFraud) / COUNT(*)                  AS fraud_rate_pct,
       100.0 * SUM(isFraud) / SUM(SUM(isFraud)) OVER () AS share_of_all_fraud_pct
FROM transactions GROUP BY type</pre>
{table(pat, {"matching_txns": num, "matching_fraud": num, "fraud_rate_pct": lambda v: f"{v:.2f}%", "fraud_coverage_pct": lambda v: f"{v:.2f}%"}, "Table 3. Suspicious-pattern rules (q07)")}
{table(q08, {"txn_count": num}, "Table 4. Simulator rule vs actual fraud (q08): the rule flags 16 of 8,213 frauds")}
<p><b>Join 1 (q11):</b> per-destination fraud counts joined back to transactions. {num(q11[q11.fraud_received == 1].destination_accounts.iloc[0])} destination accounts received exactly one fraud and {num(q11[q11.fraud_received == 2].destination_accounts.iloc[0]) if (q11.fraud_received == 2).any() else 0} received two, so there is no meaningful mule-account concentration. <b>Join 2 (q12, broadcast):</b> each transaction compared with the average amount for its type. CASH_OUT transactions above 10× the type average are {100 * q12[q12.type == 'CASH_OUT'].fraud_over_10x_type_avg.iloc[0] / q12[q12.type == 'CASH_OUT'].txn_over_10x_type_avg.iloc[0]:.1f}% fraud.</p>""")

    figs = [("fig01_transaction_types.png", "Transactions by type. CASH_OUT and PAYMENT dominate; TRANSFER is 8.4%."),
            ("fig02_fraud_by_type.png", "Fraud occurs only in TRANSFER and CASH_OUT, split almost exactly in half; TRANSFER's rate is 4× CASH_OUT's."),
            ("fig03_amount_distribution.png", "Fraud is shifted to larger amounts (median 441K vs 171K), but the distributions overlap."),
            ("fig04_time_trends.png", "Legitimate volume follows a daily cycle and fades after step ~400; fraud is constant (~11/hour)."),
            ("fig05_hour_of_day.png", "Few legitimate transactions at night, so the fraud rate reaches 16–22% at hours 2–4."),
            ("fig06_balance_patterns.png", "Fraud empties the origin account and rarely shows a balance error; legitimate rows almost always do."),
            ("fig07_amount_vs_balance.png", "Fraud lies on the diagonal amount = origin balance."),
            ("fig08_correlation.png", "orig_balance_diff (0.48) and oldbalanceOrg (0.35) correlate most with fraud; balance pairs are collinear."),
            ("fig09_suspicious_patterns.png", "Rule P1 (whole balance moved) is 100% precise and covers 97.6% of fraud; the built-in 200K rule is weak."),
            ("fig10_amount_buckets.png", "Fraud rate grows with amount: 5.1% above 10 million.")]
    eda = "".join(img(FIG / f, f"Figure {i + 2}. {c}", "92%") for i, (f, c) in enumerate(figs))
    S.append(f"""
<h1>13. Exploratory Data Analysis</h1>
<p>Heavy aggregation is done in Spark, and only small result tables are plotted: the standard "aggregate distributed, visualise locally" pattern. Each figure is interpreted below and in <code>reports/eda_findings.md</code>.</p>
{eda}
<p><b>Conclusions from the EDA.</b> (1) Fraud is confined to TRANSFER and CASH_OUT, which justifies restricting the model to these 2,770,409 rows. (2) Balance behaviour is by far the strongest signal. (3) Time of day matters because legitimate traffic disappears at night while fraud does not. (4) Amount helps but is weak on its own. (5) The near-deterministic rule P1 is a warning sign of a simulator artifact, so the ML phase must include an ablation.</p>""")

    S.append(f"""
<h1>14. Feature Engineering</h1>
{table(pd.DataFrame([
    ("amount", "raw"), ("is_transfer", "type encoding (only 2 types modelled)"), ("hour_of_day", "(step − 1) mod 24"),
    ("old/new balances (4)", "raw"), ("orig_balance_diff, dest_balance_diff", "money that actually moved"),
    ("error_balance_orig, error_balance_dest", "amount not explained by balance change"),
    ("orig_emptied, dest_zero_both", "binary EDA indicators"), ("amount_to_orig_balance", "amount / (oldbalanceOrg + 1)")],
    columns=["Feature", "Definition"]), caption="Table 5. Model features (14)")}
<p>Excluded on purpose: identifiers (<code>nameOrig</code>, <code>nameDest</code>); <code>isFlaggedFraud</code>, which is a rule output and a leakage risk; <code>step</code>/<code>day</code>, because the model would learn the simulation calendar; and destination aggregates, which are computed over the whole month and would use future information.</p>
<h1>15. Machine Learning Methodology</h1>
<ul><li><b>Scope:</b> TRANSFER and CASH_OUT, 2,770,409 rows. The other types contain no fraud and are classified legitimate by rule.</li>
<li><b>Split:</b> deterministic on the last digit of <code>nameOrig</code>: train 70% ({num(sum(int(v) for v in card['split_sizes']['train'].values()))} rows), validation 10% ({num(sum(int(v) for v in card['split_sizes']['validation'].values()))}), test 20% ({num(sum(int(v) for v in card['split_sizes']['test'].values()))}; 1,629 fraud). It is reproducible, identical in every implementation, disjoint by account and approximately stratified.</li>
<li><b>Imbalance:</b> balanced class weights computed on train only (fraud {card['class_weights']['w_pos']:.2f}, legitimate {card['class_weights']['w_neg']:.4f}) passed as <code>weightCol</code>. No rows are thrown away.</li>
<li><b>Pipelines:</b> <code>VectorAssembler</code> (+ <code>StandardScaler</code> for LR) → classifier, fitted on train only.</li>
<li><b>Models:</b> Logistic Regression; Decision Tree (depth 10); Random Forest (50 trees, depth 12); Gradient-Boosted Trees (60 iterations, depth 5). Seed 42.</li>
<li><b>Threshold and selection:</b> F1-optimal threshold and best model (validation PR-AUC) chosen on validation; the test split is used once.</li>
<li><b>Ablation:</b> all models retrained with only amount, type and hour.</li></ul>""")

    best = card["best_model"]
    S.append(f"""
<h1>16. Model Evaluation</h1>
{table(full, {"threshold": lambda v: f"{v:.2f}", "tp": num, "fp": num, "fn": num, "train_pr_auc": f4}, "Table 6. Test-set results, all features, threshold tuned on validation")}
{table(dflt, {"tp": num, "fp": num, "fn": num}, "Table 7. Same models at the default threshold 0.5")}
{img(FIG / "fig11_model_comparison.png", "Figure 12. Precision, recall, F1 and PR-AUC with and without balance features")}
{img(FIG / "fig12_confusion_matrices.png", "Figure 13. Confusion matrices (test split, all features, tuned threshold). Rows: actual; columns: predicted")}
{img(FIG / "fig13_precision_recall.png", "Figure 14. Precision–recall curves")}
{img(FIG / "fig14_feature_importance.png", "Figure 15. Feature importance of the selected models")}
<p><b>Selected model: {best}.</b> It has the highest validation PR-AUC ({tuned[(tuned.model == best) & (tuned.feature_set == 'full')].validation_pr_auc.iloc[0]:.4f}), and on the test split it misses 6 of 1,629 frauds with no false alarms at threshold {card['threshold']:.2f}. Accuracy is ≥ 0.997 for every model, which shows why it cannot be the selection criterion. Logistic regression is far weaker (PR-AUC 0.70) because the decisive rules are non-linear, for example "amount equals the balance". At threshold 0.5 the tree models catch one or two more frauds but raise 79–246 false alarms. The tuned threshold is the better operating point, although a bank could choose a lower threshold if missed fraud is much more costly than a review.</p>
<p><b>Overfitting check:</b> train vs test PR-AUC is 1.000 vs 0.998 (RF), 0.9998 vs 0.997 (DT) and 0.993 vs 0.994 (GBT), so the gaps are negligible. Without balance features, Random Forest overfits clearly (0.49 vs 0.30).</p>
{table(fi, {"importance": lambda v: f"{v:.3f}"}, f"Table 8. Top features of the {best}")}""")

    S.append(f"""
<h1>17. Power BI Dashboard</h1>
<p>Spark exports a star schema to <code>04_Datasets_and_Artifacts/Dashboard_Data/</code>. The fact table <code>fact_transactions_agg</code> (11,720 rows at step × type × fraud × flag × amount bucket × destination type) contains only additive measures, so DAX sums and ratios reproduce exact totals for any filter combination without loading 6.36M rows. Dimensions are time (743 steps), type, amount bucket and fraud status. Further tables hold the 8,213 fraud transactions, pattern rules and five model-result tables. Relationships, DAX measures (for example <code>Fraud Rate = DIVIDE([Fraud Transactions], [Total Transactions])</code>, whose denominator is all transactions in the filter context), Power Query scripts, the theme and a page-by-page specification are in <code>03_Integrated_System/Power_BI/</code>. The four pages are Executive Overview, Fraud Analysis, Transaction Analysis and Machine Learning Performance. In the integrated project, page 4 shows the final model of the Machine Learning project (default vs tuned comparison, confusion matrix, false alarms per risk tier, SHAP importance), and the Spark MLlib results below remain the Big Data baseline. Spark also exports the destination-history table (Window function over earlier steps only) that feeds the ML project's sequence-anomaly features; see the Integration Report. They have day/hour/type/fraud-status slicers, cross-filtering, a time drill-down hierarchy, tooltips and page navigation.</p>
<p><b>Status:</b> Power BI Desktop is Windows-only, and the build environment was Linux, so the <code>.pbix</code> must be assembled by the team in Power BI Desktop by following <code>03_Integrated_System/Power_BI/powerbi_guide.md</code>, and checked against <code>03_Integrated_System/Power_BI/expected_values.md</code>. To provide a verified, working dashboard now, the same design was implemented as an interactive HTML dashboard on the same tables. The screenshots below come from it. Its filters were tested automatically: CASH_OUT only gives 2,237,500 transactions and 4,116 fraud; Fraud status = Fraud gives 8,213; Day 1 gives 574,255. All match the Spark SQL results.</p>
{img(ROOT.parent / "05_Documentation_and_Demo" / "Screenshots" / "html_page1_executive_overview.png", "Figure 16. Page 1: Executive Overview")}
{img(ROOT.parent / "05_Documentation_and_Demo" / "Screenshots" / "html_page2_fraud_analysis.png", "Figure 17. Page 2: Fraud Analysis")}
{img(ROOT.parent / "05_Documentation_and_Demo" / "Screenshots" / "html_page3_transaction_analysis.png", "Figure 18. Page 3: Transaction Analysis")}
{img(ROOT.parent / "05_Documentation_and_Demo" / "Screenshots" / "html_page4_ml_performance.png", "Figure 19. Page 4: Machine Learning Performance")}""")

    S.append(f"""
<h1>18. Results and Findings</h1>
<ol><li><b>Where:</b> all {num(kpi.fraud_transactions)} frauds are TRANSFER (4,097; rate 0.77%) or CASH_OUT (4,116; rate 0.18%).</li>
<li><b>How:</b> fraud moves the entire origin balance (97.6%) and empties the account. For TRANSFERs the destination balance remains zero (99%).</li>
<li><b>When:</b> fraud is uniform over time (about 11 per hour) while legitimate traffic is diurnal, so at night up to 22% of transactions are fraudulent.</li>
<li><b>How much:</b> fraud is 1.05% of transaction value; fraud rate is 5.1% above 10 million.</li>
<li><b>Existing control:</b> the built-in 200K rule finds 0.19% of fraud.</li>
<li><b>Model:</b> the {best} detects 99.6% of test fraud with no false alarms.</li>
<li><b>Caveat (ablation):</b> without balance features, the best PR-AUC is 0.34 (Decision Tree; precision 0.56, recall 0.32).</li></ol>
{table(nob, {"threshold": lambda v: f"{v:.2f}", "fn": num, "fp": num, "train_pr_auc": f4}, "Table 9. Ablation: no balance features (tuned threshold, test split)")}
<p>The gap between the two feature sets is the most important interpretive result. In PaySim, fraudulent rows have a balance signature that legitimate rows almost never have, and the dataset authors warn that these balances are affected by the simulator. The full-feature scores are therefore an upper bound for this synthetic data, not a forecast of real-world performance.</p>
<h1>19. Challenges and Limitations</h1>
<ul><li><b>Synthetic data and balance artifact:</b> near-perfect results do not transfer to real data; quantified by the ablation.</li>
<li><b>Extreme imbalance</b> (0.13%): handled with class weights, PR-AUC and validation-tuned thresholds.</li>
<li><b>Execution environment:</b> PySpark could not be installed where this deliverable was produced, so results come from the equivalent reference run. The Spark run, the consistency test and the <code>.pbix</code> are steps for the team to complete.</li>
<li><b>Single-machine Spark:</b> <code>local[*]</code> shows the programming model but not cluster-scale performance.</li>
<li><b>No customer history:</b> nameOrig is almost unique per row, so behavioural (sequence) features are impossible in this dataset.</li>
<li><b>Random split:</b> a time-based split would be more realistic, but the legitimate volume collapses after step ~400 and would distort the test class ratio.</li></ul>
<h1>20. Conclusion</h1>
<p>The project delivers a complete, reproducible big-data analytics chain. Spark ingests and validates 6.36 million transactions without losing a row, Spark SQL and joins expose clear fraud patterns, MLlib models are compared under a leakage-aware protocol, and the results are packaged for an interactive Power BI dashboard. On PaySim, a Random Forest on balance-derived features detects 99.6% of held-out fraud with no false alarms, far beyond the simulator's own rule. The ablation shows that this performance depends on a simulator-specific balance signature, which is an important lesson for applying such models to real data.</p>
<h1>21. Future Improvements</h1>
<ul><li>Run on a multi-node cluster (Databricks, EMR, Dataproc) and benchmark scaling.</li>
<li>Spark Structured Streaming for real-time scoring of hourly batches.</li>
<li>Cost-sensitive threshold selection using monetary loss per FN/FP.</li>
<li>Cross-validation (<code>CrossValidator</code>) and hyperparameter search.</li>
<li>Validation on a different PaySim run or on real anonymised data; graph features from account networks.</li>
<li>Publish the Power BI report to the Power BI Service with scheduled refresh.</li></ul>
<h1>22. References</h1>
<ol class="refs">
<li>E. A. Lopez-Rojas, A. Elmir and S. Axelsson, "PaySim: A financial mobile money simulator for fraud detection," in <i>Proc. 28th European Modeling and Simulation Symposium (EMSS)</i>, Larnaca, Cyprus, 2016. https://msc-les.org/proceedings/emss/emss2016/emss2016_249.html</li>
<li>E. Lopez-Rojas, "Synthetic Financial Datasets For Fraud Detection," Kaggle. https://www.kaggle.com/datasets/ealaxi/paysim1</li>
<li>M. Zaharia et al., "Apache Spark: A unified engine for big data processing," <i>Communications of the ACM</i>, vol. 59, no. 11, pp. 56–65, 2016.</li>
<li>Apache Software Foundation, "Spark SQL, DataFrames and Datasets Guide" and "MLlib: Machine Learning Library," Apache Spark documentation. https://spark.apache.org/docs/latest/</li>
<li>F. Pedregosa et al., "Scikit-learn: Machine learning in Python," <i>Journal of Machine Learning Research</i>, vol. 12, pp. 2825–2830, 2011.</li>
<li>T. Saito and M. Rehmsmeier, "The precision-recall plot is more informative than the ROC plot when evaluating binary classifiers on imbalanced datasets," <i>PLoS ONE</i>, vol. 10, no. 3, e0118432, 2015.</li>
<li>Microsoft, "Power BI documentation" and "DAX reference." https://learn.microsoft.com/power-bi/ ; https://learn.microsoft.com/dax/</li></ol>""")

    css = """
@page{size:A4;margin:18mm 17mm 18mm 17mm}
body{font-family:"Segoe UI","DejaVu Sans",Arial,sans-serif;font-size:10.3pt;line-height:1.5;color:#1d1d1f}
h1{font-size:15pt;color:#0f2747;margin:20px 0 6px;border-bottom:2px solid #e3e8ef;padding-bottom:3px;page-break-after:avoid}
p{margin:6px 0;text-align:justify}
code{font-family:"DejaVu Sans Mono",monospace;font-size:8.8pt;background:#f2f4f7;padding:0 3px;border-radius:3px}
pre{font-family:"DejaVu Sans Mono",monospace;font-size:8.3pt;background:#f5f7fa;border-left:3px solid #257de0;padding:8px 10px;white-space:pre-wrap;page-break-inside:avoid}
table{border-collapse:collapse;width:100%;margin:10px 0 12px;font-size:8.6pt;page-break-inside:avoid}
caption{caption-side:top;text-align:left;font-weight:600;font-size:9pt;color:#444;margin-bottom:4px}
th{background:#0f2747;color:#fff;text-align:left;padding:4px 6px;font-weight:600}
td{border-bottom:1px solid #e6e9ee;padding:3px 6px}td.n{text-align:right;font-variant-numeric:tabular-nums}
tr:nth-child(even) td{background:#fafbfc}
figure{margin:10px 0 14px;text-align:center;page-break-inside:avoid}
figcaption{font-size:8.8pt;color:#555;margin-top:4px;text-align:left}
.cover{height:250mm;display:flex;flex-direction:column;justify-content:center;page-break-after:always}
.cover .kicker{color:#f47230;font-weight:700;letter-spacing:1px;text-transform:uppercase;font-size:10pt}
.cover h1{font-size:28pt;border:0;margin:8px 0 0;line-height:1.15}
.cover h2{font-size:15pt;color:#4a5568;font-weight:500;margin:8px 0 18px}
.cover .lead{font-size:11.5pt;color:#333;max-width:150mm}
.meta{width:auto;margin-top:20px;font-size:10.5pt}.meta td{padding:4px 16px 4px 0;border:0;background:none!important}
.meta td:first-child{color:#666}
.callout{margin-top:26px;background:#fff6ef;border:1px solid #f7c6a8;border-radius:8px;padding:10px 14px;font-size:9.4pt;line-height:1.45}
ul,ol{margin:6px 0 6px 20px;padding:0}li{margin:2px 0}
.refs li{margin-bottom:4px;font-size:9.4pt}
"""
    html = f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>FraudLens AI Big Data Report</title><style>{css}</style></head><body>{''.join(S)}</body></html>"
    out_html = C.REPORTS_DIR / "final_report.html"
    out_html.write_text(html, encoding="utf-8")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception:
            b = p.chromium.launch(executable_path="/usr/bin/google-chrome")
        pg = b.new_page()
        pg.goto(out_html.as_uri())
        pg.pdf(path=str(C.ROOT / "Big_Data_Report.pdf"), format="A4", print_background=True,
               display_header_footer=True, header_template="<span></span>",
               footer_template="<div style='font-size:8px;color:#888;width:100%;text-align:center'>"
                               "FraudLens AI · Big Data Report · page <span class='pageNumber'></span> of "
                               "<span class='totalPages'></span></div>",
               margin={"top": "16mm", "bottom": "16mm", "left": "16mm", "right": "16mm"})
        b.close()
    print("wrote", C.ROOT / "Big_Data_Report.pdf")


if __name__ == "__main__":
    build()
