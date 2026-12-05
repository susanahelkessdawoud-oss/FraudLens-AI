"""Builds 03_Integrated_System/Integration_Report.pdf from the actual artifacts."""
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from report_utils import cover, img, render_pdf, table  # noqa: E402

ART = ROOT / "04_Datasets_and_Artifacts"
card = json.load(open(ART / "Saved_Model_Pipeline" / "model_card.json")); tm = card["test_metrics"]
kpi = pd.read_csv(ART / "Dashboard_Data" / "kpi_summary.csv").iloc[0]
tiers = pd.read_csv(ART / "Dashboard_Data" / "ml_risk_tiers.csv")
checks_path = ROOT / "05_Documentation_and_Demo" / "verification_results.json"
checks = json.load(open(checks_path)) if checks_path.exists() else {}

S = [cover("Integration Report · Big Data + Machine Learning", "FraudLens AI",
           "How the PySpark Big Data project and the Machine Learning project form one system",
           "This short report explains what was reused, what was added, how data flows between Spark, the ML pipeline, the Streamlit "
           "investigation app and Power BI, and what each course presents independently.")]
S.append(f"""<h1>1 · Why the two projects were combined</h1>
<p>The selected idea (Field 03, ID 11: <i>rank suspicious mobile-money transactions for human investigation; explain amount and sequence
anomalies; transaction review panel</i>) needs both disciplines. <b>Big Data</b> provides scalable processing of all 6,362,620
transactions ({kpi.fraud_transactions:,.0f} frauds), the destination-history windowing and the aggregated BI layer. <b>Machine Learning</b>
provides the ranking model, its evaluation (fraud recall and false alarms), the explanations and the investigation app.</p>
{img(ROOT / "03_Integrated_System" / "Architecture_Diagram.png", "Figure 1. Integrated architecture.")}
<h1>2 · What was reused from the Big Data project (preserved)</h1>
<ul><li>PySpark ingestion with an explicit schema, the data-quality report and logged cleaning (0 rows lost), 14 derived columns, Parquet partitioned by type.</li>
<li>12 Spark SQL queries (incl. two joins and window functions), EDA aggregates and figures.</li>
<li>Spark MLlib baseline models (kept as the Big Data project-specific analysis).</li>
<li>The Power BI star schema (11,720-row fact table, dimensions, DAX), the HTML twin dashboard and the deterministic account-based split.</li></ul>
<p><b>Changed for integration (documented):</b> Power BI tables and docs now live in one shared place
(<code>04_Datasets_and_Artifacts/Dashboard_Data</code>, <code>03_Integrated_System/Power_BI</code>). The Colab notebook gained Section 11c,
which exports the destination history computed with Spark Window functions. SQL divisions were made ANSI-safe and decimal output was normalised.</p>
<h1>3 · What was added for Machine Learning</h1>
<ul><li>A shared feature module (<code>fraud_assistant/features.py</code>): base features identical to the Spark definitions, plus amount-anomaly and
destination-sequence features that use earlier steps only.</li>
<li>Three algorithms with default baselines, 3-fold CV, tuning and validation-based selection: <b>{card["model"]}</b>.</li>
<li>Test evaluation (recall {tm["recall"]:.4f}, precision {tm["precision"]:.4f}, {tm["fp"]} false alarms, {tm["fn"]} missed), risk tiers,
error analysis, reliability, and an ablation exposing the synthetic balance signature.</li>
<li>Exact TreeSHAP explanations with plain-language reasons; the saved pipeline; the Streamlit investigation app with review/escalate/notes.</li></ul>
<h1>4 · How PySpark feeds the ML pipeline</h1>
<p><b>Designed hand-over.</b> Spark computes, per (<code>nameDest</code>, <code>step</code>), the destination's prior transaction count, prior amount and last step,
using a window over <b>strictly earlier steps</b> (same-step rows are excluded because their order within the simulated hour is unknown). It writes
<code>dest_step_history.parquet</code>. When that file exists, the ML notebook loads it and verifies it against the shared Python definition on 2,000 random
destinations, and the feature-contract test suite compares it again.</p>
<p><b>What is actually evidenced in this package.</b> Spark has not been executed yet (PySpark is not installable in the build environment), so the file does not
exist here. The executed ML notebook therefore read the original PaySim CSV and computed the <i>identical-by-definition</i> table with the shared module
(brute-force-tested). The ML project does <b>not</b> consume the full Spark-cleaned Parquet: the cleaning is lossless (0 rows removed, no values changed), so the raw
CSV and the cleaned data are the same rows, and the base features use the same formulas as Spark's <code>data_preprocessing.py</code>. The account-based split is
identical to the Spark MLlib split. After the first Colab run, re-running the ML notebook makes it consume and check the Spark export.</p>
<h1>5 · How model outputs reach Streamlit and Power BI</h1>
{table(pd.DataFrame([
    ("fraud_pipeline.joblib + feature_schema/risk_tiers/model_card", "Streamlit (load once, never retrain)", "scoring, tiers, model card page"),
    ("investigation_queue.csv + queue_destination_history.csv", "Streamlit", "ranked queue of unseen test transactions; exact feature rebuild"),
    ("review_log.csv", "written by Streamlit", "investigator decisions (status, notes, who, when)"),
    ("Spark star schema (fact, dims, patterns, MLlib tables)", "Power BI pages 1–3 (+ MLlib baseline)", "aggregated KPIs, fraud and transaction analysis"),
    ("ml_* tables (comparison, test metrics, confusion, tiers, SHAP, predictions)", "Power BI page 4 + page 2 false alarms", "model performance and false alarms per tier"),
], columns=["artifact", "consumer", "purpose"]), "Table 1. Artifact flow")}
{table(tiers[["tier", "transactions", "actual_fraud", "false_alarms", "cumulative_recall"]], "Table 2. The same risk tiers feed the app's queue and Power BI's false-alarm analysis (test split)")}
<p>The tier policy was fixed on validation before the test split was used: a Medium watch list is created only if a band below the High threshold is at
least 5× more likely to be fraud than average and holds at least 5 validation frauds. Validation had only 3 frauds below High (best band lift 1.7×), so
the Medium tier is not used. An earlier version with a lift &gt; 1 rule produced a 656-transaction watch list with 2 frauds (0.3 % precision).</p>
<h1>6 · Shared schemas and artifacts</h1>
<p>All schemas are defined once in <code>03_Integrated_System/Shared_Data_Contracts/DATA_CONTRACTS.md</code>: C1 raw input, C2 processed Parquet,
C3 destination history, C4 the 20-feature model schema, C5 model I/O, C6 risk score and tiers (uncalibrated, not a probability), C7 transaction
reference, C8 investigation queue, C9 review log, C10 Power BI tables. The app asserts C4 at start-up.</p>
<h1>7 · Independent course presentations vs integrated demo</h1>
{table(pd.DataFrame([
    ("Big Data", "01_Big_Data_Project/01_Big_Data_Analytics.ipynb", "Big_Data_Report.pdf", "Big_Data_Presentation.pptx", "BIG_DATA_DEMO_GUIDE.md"),
    ("Machine Learning", "02_Machine_Learning_Project/02_Machine_Learning.ipynb", "Machine_Learning_Report.pdf", "Machine_Learning_Presentation.pptx", "ML_DEMO_GUIDE.md"),
    ("Integrated", "03_Integrated_System/03_Integrated_Pipeline_Demo.ipynb + Streamlit + Power BI", "Integration_Report.pdf", "Final_Integrated_Presentation.pptx", "INTEGRATED_DEMO_GUIDE.md"),
], columns=["submission", "open", "report", "presentation", "demo guide"]), "Table 3. What to present for each course")}
<h1>8 · Is the integration real and tested?</h1>
<p>Yes for the Python side, pending for Spark (see limitations). The integrated demo notebook and the pytest suite verify that: the Power BI fact total equals
the KPI table (6,362,620) and fraud equals 8,213 (both currently from the pandas reference pipeline that Spark must reproduce); Power BI ML tables equal the model card (TP/FP/FN); the app re-scores queue transactions exactly like the ML notebook
(difference &lt; 1e-9); tiers agree with the validation thresholds; and SHAP local accuracy holds in the app.</p>
{"".join(f"<p>✔ {k}: {v}</p>" for k, v in checks.items())}
<div class="callout"><b>Limitations.</b> (1) PySpark could not run in the environment that produced this package. The Spark code (incl. Section 11c) was
statically checked, its non-Spark cells were executed, and its definitions were reproduced and verified with pandas. The first Colab run is the Spark
execution, and it checks itself against the shipped results. (2) Streamlit was not installable there; the app logic is tested with pytest and the UI was
smoke-tested with a stand-in. Tests for the real Streamlit runtime are included and skip until Streamlit is installed. (3) A <code>.pbix</code> cannot be created outside Power BI Desktop; complete build instructions and expected values are
provided. (4) PaySim is synthetic, so the model results are an upper bound.</div>""")
render_pdf("".join(S), ROOT / "03_Integrated_System" / "Integration_Report.pdf", "Integration Report · FraudLens AI")
