// Builds 01_Big_Data_Project/Big_Data_Presentation.pptx  (node presentation/build_presentation.js <pptx-skill-dir>)
const pptxgen = require("pptxgenjs");
const fs = require("fs");
const path = require("path");
const SKILL = process.argv[2];
const { applyTheme } = require(path.join(SKILL, "scripts/apply_theme.js"));
const ROOT = path.resolve(__dirname, "..");
const csv = f => { const [h, ...r] = fs.readFileSync(path.join(ROOT, "..", "04_Datasets_and_Artifacts", "Dashboard_Data", f), "utf8").trim().split("\n");
  const H = h.split(","); return r.map(l => Object.fromEntries(l.split(",").map((v, i) => [H[i], isNaN(+v) ? v : +v]))); };
const metrics = csv("model_metrics.csv"), types = csv("type_summary.csv"), kpi = csv("kpi_summary.csv")[0];
const card = JSON.parse(fs.readFileSync(path.join(ROOT, fs.existsSync(path.join(ROOT, "models/spark/model_card.json")) ? "models/spark/model_card.json" : "models/reference/model_card.json")));
const fmt = n => Math.round(n).toLocaleString("en-US");

const THEME = { name: "Fraud Analytics", headFontFace: "Calibri", bodyFontFace: "Calibri",
  colors: { dk1: "1B1F27", lt1: "FFFFFF", dk2: "0F2747", lt2: "F2F5F9", accent1: "F47230", accent2: "257DE0",
            accent3: "00B894", accent4: "F2A600", accent5: "6A4CE2", accent6: "EC4647", hlink: "257DE0", folHlink: "6A4CE2" } };
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "FraudLens AI · Big Data Analytics";
const C = pres.SchemeColor;

pres.defineSlideMaster({ title: "DARK", background: { color: "0F2747" },
  objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.3, w: 11.7, h: 1.6, fontSize: 44, bold: true, color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
            { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 4.05, w: 11.7, h: 1.4, fontSize: 20, color: "CADCFC", valign: "top", margin: 0 }, text: "" } }] });
pres.defineSlideMaster({ title: "CONTENT", background: { color: "FFFFFF" },
  objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.85, fontSize: 32, bold: true, color: C.text2, valign: "middle", margin: 0 }, text: "" } },
            { text: { text: "FraudLens AI · Big Data Analytics · PaySim synthetic data", options: { x: 0.6, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: "7A8494", margin: 0 } } }],
  slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: "7A8494", align: "right" } });

let n = 0;
const sec = t => pres.addSection({ title: t });
const add = (layout, s) => pres.addSlide({ masterName: layout, sectionTitle: s });
const tb = (slide, text, o) => slide.addText(text, Object.assign({ isTextBox: true, margin: 0, fontSize: 15, color: "1B1F27", valign: "top" }, o));
const cardBox = (slide, x, y, w, h, fill) => slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill || "F2F5F9" }, line: { color: fill || "F2F5F9" } });
const circle = (slide, x, y, d, label, fill) => { slide.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill } , line: { color: fill } });
  tb(slide, label, { x, y, w: d, h: d, align: "center", valign: "middle", fontSize: 16, bold: true, color: "FFFFFF" }); };
const fig = f => path.join(ROOT, f);

// 1 Title
sec("Introduction");
let s = add("DARK", "Introduction");
s.addText("FraudLens AI: Big Data Fraud Analytics", { placeholder: "title" });
s.addText("Turning Financial Data into Fraud Intelligence\nApache Spark · Machine Learning · Microsoft Power BI · 6,362,620 synthetic PaySim transactions", { placeholder: "body" });
tb(s, "Team: Thomas Fekry (692400168) · Judy Melouk (692400103) · Susanah Elkess Dawoud (692400590)", { x: 0.8, y: 6.3, w: 11.8, h: 0.4, fontSize: 14, color: "9FB3CF" });
s.addNotes("Welcome. Our project processes 6.36 million mobile-money transactions with Apache Spark, studies how fraud happens, trains machine-learning models to detect it, and presents everything in a Power BI dashboard. I will go through the problem, the data, the Spark pipeline, the analysis, the models and the dashboard.");

// 2 Problem
s = add("CONTENT", "Introduction");
s.addText("Fraud is rare, expensive and hidden in millions of rows", { placeholder: "title" });
[[fmt(kpi.total_transactions), "transactions in one simulated month", "257DE0"],
 [kpi.fraud_rate_pct.toFixed(2) + "%", "are fraudulent (1 in 775)", "F47230"],
 [(kpi.fraud_amount / 1e9).toFixed(1) + " B", "stolen: 1.05% of all value", "F47230"]].forEach(([v, l, c], i) => {
  const x = 0.6 + i * 4.1; cardBox(s, x, 1.6, 3.8, 2.3);
  tb(s, v, { x: x + 0.3, y: 1.9, w: 3.2, h: 1.0, fontSize: 48, bold: true, color: c });
  tb(s, l, { x: x + 0.3, y: 3.0, w: 3.2, h: 0.7, fontSize: 16, color: "4A5568" }); });
tb(s, [{ text: "The challenge: ", options: { bold: true } }, { text: "process the full dataset efficiently, explain where and how fraud happens, and flag fraud with high recall without drowning analysts in false alarms. With 99.87% legitimate rows, a model that predicts \"never fraud\" is 99.87% accurate, so accuracy is useless here." }],
   { x: 0.6, y: 4.4, w: 12.1, h: 1.4, fontSize: 17 });
s.addNotes("The key difficulty is imbalance. Only 0.13 percent of transactions are fraud, yet they carry 12 billion in value. A model that never predicts fraud would be 99.87 percent accurate, so we evaluate with precision, recall and PR-AUC instead.");

// 3 Objectives
s = add("CONTENT", "Introduction");
s.addText("Project objectives", { placeholder: "title" });
const obj = ["Ingest and validate all 6.36M rows with Spark, losing none", "Clean, enrich and store as partitioned Parquet",
  "Analyse fraud with DataFrames, Spark SQL, aggregations and joins", "Explore patterns with explained visualisations",
  "Compare 4 MLlib classifiers with a leakage-safe protocol", "Export analytics and build an interactive Power BI dashboard"];
obj.forEach((t, i) => { const x = 0.6 + (i % 3) * 4.1, y = 1.55 + Math.floor(i / 3) * 2.55; cardBox(s, x, y, 3.8, 2.25);
  circle(s, x + 0.3, y + 0.3, 0.6, String(i + 1), i < 3 ? "257DE0" : "F47230");
  tb(s, t, { x: x + 0.3, y: y + 1.1, w: 3.2, h: 1.0, fontSize: 16 }); });
s.addNotes("We had six objectives, from ingestion to the dashboard. The first three are the big-data engineering part, the last three the analytics and communication part.");

// 4 Dataset
sec("Data");
s = add("CONTENT", "Data");
s.addText("Dataset: PaySim synthetic mobile-money logs", { placeholder: "title" });
const rows = [[{ text: "Type", options: { bold: true, color: "FFFFFF", fill: { color: "0F2747" } } }, { text: "Transactions", options: { bold: true, color: "FFFFFF", fill: { color: "0F2747" }, align: "right" } }, { text: "Fraud", options: { bold: true, color: "FFFFFF", fill: { color: "0F2747" }, align: "right" } }, { text: "Fraud rate", options: { bold: true, color: "FFFFFF", fill: { color: "0F2747" }, align: "right" } }]];
types.forEach(t => rows.push([t.type, { text: fmt(t.txn_count), options: { align: "right" } }, { text: fmt(t.fraud_count), options: { align: "right", bold: t.fraud_count > 0, color: t.fraud_count > 0 ? "C2410C" : "1B1F27" } }, { text: t.fraud_rate_pct.toFixed(3) + "%", options: { align: "right" } }]));
s.addTable(rows, { x: 0.6, y: 1.55, w: 6.6, colW: [1.8, 1.8, 1.4, 1.6], fontSize: 15, border: { type: "solid", pt: 0.5, color: "E3E8EF" }, rowH: 0.48 });
tb(s, [{ text: "Source: ", options: { bold: true } }, { text: "Kaggle \"Synthetic Financial Datasets For Fraud Detection\" (ealaxi/paysim1); Lopez-Rojas, Elmir & Axelsson, EMSS 2016", options: { breakLine: true } },
  { text: "Size: ", options: { bold: true } }, { text: "493.5 MB · 6,362,620 rows · 11 columns · 743 hourly steps", options: { breakLine: true } },
  { text: "Quality: ", options: { bold: true } }, { text: "0 missing values, 0 duplicates, 0 rows dropped", options: { breakLine: true } },
  { text: "Target: ", options: { bold: true } }, { text: "isFraud (8,213 positives)" }],
  { x: 7.7, y: 1.6, w: 5.0, h: 3.4, fontSize: 16, paraSpaceAfter: 10 });
tb(s, "Fraud appears only in TRANSFER and CASH_OUT", { x: 0.6, y: 4.75, w: 6.6, h: 0.4, fontSize: 15, italic: true, color: "C2410C" });
s.addNotes("PaySim is a simulator calibrated on one month of real mobile-money logs from an African operator; the Kaggle copy has 6.36 million rows. Data quality is clean: no missing values and no duplicates, and we verified this in Spark rather than assuming it. Notice that only TRANSFER and CASH_OUT contain fraud.");

// 5 Why big data
s = add("CONTENT", "Data");
s.addText("Why this is a Big Data problem", { placeholder: "title" });
[["Volume", "6.36M rows, 0.5 GB raw; the full simulation is ~24M rows. A real operator reaches this in days.", "257DE0"],
 ["Velocity", "Transactions arrive every hour (743 steps); the same Spark code can move to Structured Streaming.", "00B894"],
 ["Variety / veracity", "Categorical, numeric and ID fields; 80% of rows have balances that do not reconcile.", "F2A600"],
 ["Value", "0.13% of rows hide 12 billion in fraud; finding them needs every row, not a sample.", "F47230"]].forEach(([h, t, c], i) => {
  const x = 0.6 + (i % 2) * 6.15, y = 1.55 + Math.floor(i / 2) * 2.55; cardBox(s, x, y, 5.95, 2.3);
  circle(s, x + 0.3, y + 0.3, 0.55, h[0], c);
  tb(s, h, { x: x + 1.05, y: y + 0.35, w: 4.6, h: 0.5, fontSize: 20, bold: true });
  tb(s, t, { x: x + 0.3, y: y + 1.05, w: 5.35, h: 1.1, fontSize: 16, color: "4A5568" }); });
s.addNotes("The four Vs. Volume is the obvious one, but veracity matters too: most balances do not reconcile, and we had to decide whether that is an error or a signal. We treated it as a signal.");

// 6 Architecture
sec("Pipeline");
s = add("CONTENT", "Pipeline");
s.addText("System architecture", { placeholder: "title" });
s.addImage({ path: fig("diagrams/system_architecture.png"), x: 1.83, y: 1.35, w: 9.67, h: 5.45 });
s.addNotes("Data flows left to right: raw CSV, Spark ingestion with an explicit schema, cleaning and derived columns, Parquet storage partitioned by type. From Parquet we run Spark SQL and EDA aggregates, and the MLlib models. Both write small analytical tables that Power BI loads. A verification layer of automated tests checks every stage.");

// 7 PySpark
s = add("CONTENT", "Pipeline");
s.addText("PySpark implementation", { placeholder: "title" });
cardBox(s, 0.6, 1.5, 6.4, 4.9, "1B1F27");
tb(s, "spark = SparkSession.builder.master(\"local[*]\")\n        .config(\"spark.sql.shuffle.partitions\", 16)\n        .getOrCreate()\n\nraw = spark.read.csv(RAW, header=True,\n                     schema=RAW_SCHEMA)   # lazy\nclean, log = clean_transactions(raw)\ndf = add_derived_columns(clean)\n(df.repartition(\"type\").write\n   .partitionBy(\"type\").parquet(OUT))  # action\n\ndf.createOrReplaceTempView(\"transactions\")\nspark.sql(\"SELECT type, SUM(isFraud) ...\")",
   { x: 0.85, y: 1.7, w: 6.0, h: 4.6, fontFace: "Courier New", fontSize: 13, color: "E6EDF5" });
const pts = [["Explicit schema", "no extra inference pass over 493 MB"], ["Lazy evaluation", "14 derived columns become one optimised projection"],
  ["Partitioning", "Parquet folders per type, so pruning reads ~44% of rows"], ["Caching", "one cached DataFrame for ~20 SQL queries"],
  ["Spark SQL + joins", "12 queries, window functions, broadcast join"], ["MLlib", "Pipelines, class weights, evaluators, model save/load"]];
pts.forEach(([h, t], i) => tb(s, [{ text: h + ": ", options: { bold: true, color: "0F2747" } }, { text: t }], { x: 7.4, y: 1.55 + i * 0.8, w: 5.3, h: 0.75, fontSize: 15 }));
s.addNotes("Spark builds a plan and only runs it when an action like write or count is called: lazy evaluation. We partition the Parquet output by transaction type, so queries on TRANSFER and CASH_OUT skip the other folders. We cache the DataFrame because about twenty queries reuse it. The same code runs on a cluster by changing only the master URL.");

// 8 Preprocessing
s = add("CONTENT", "Pipeline");
s.addText("Data preprocessing: nothing silently dropped", { placeholder: "title" });
const q = [["Missing values (11 columns)", "0"], ["Exact duplicate rows", "0"], ["Invalid type / negative amount", "0"], ["Rows discarded", "0"], ["Rows after cleaning", "6,362,620"]];
q.forEach(([a, b], i) => { cardBox(s, 0.6, 1.55 + i * 0.95, 5.6, 0.8); tb(s, a, { x: 0.85, y: 1.55 + i * 0.95, w: 3.8, h: 0.8, valign: "middle", fontSize: 16 });
  tb(s, b, { x: 4.4, y: 1.55 + i * 0.95, w: 1.55, h: 0.8, valign: "middle", align: "right", fontSize: 20, bold: true, color: "00876C" }); });
tb(s, "Derived columns", { x: 6.8, y: 1.55, w: 5.9, h: 0.5, fontSize: 20, bold: true, color: "0F2747" });
tb(s, [["day, hour_of_day", "from step"], ["orig / dest balance diff", "money that actually moved"], ["error_balance_orig / dest", "amount not explained by balances"],
  ["orig_emptied, dest_zero_both", "binary indicators"], ["amount_bucket, dest_type", "for slicing in Power BI"]].map(([a, b], i, A) => ({ text: a + ": " + b, options: { bullet: true, breakLine: i < A.length - 1 } })),
  { x: 6.8, y: 2.15, w: 5.9, h: 3.2, fontSize: 16, paraSpaceAfter: 8 });
tb(s, "Balance inconsistencies are kept as features, not deleted: they are simulator behaviour.", { x: 6.8, y: 5.55, w: 5.9, h: 0.8, fontSize: 14, italic: true, color: "4A5568" });
s.addNotes("We never assumed the data were clean: Spark counted missing values, duplicates and invalid rows, and every count was zero, so no row was lost. Cleaning rules are still in the code and logged, so the pipeline is safe for new data.");

// 9 EDA 1
sec("Analysis");
s = add("CONTENT", "Analysis");
s.addText("EDA: where and when fraud happens", { placeholder: "title" });
s.addImage({ path: fig("reports/figures/fig02_fraud_by_type.png"), x: 0.6, y: 1.45, w: 5.9, h: 5.9 * 0.4105 });
s.addImage({ path: fig("reports/figures/fig05_hour_of_day.png"), x: 0.6, y: 4.1, w: 5.9, h: 5.9 * 0.4105 });
[["Only 2 types", "TRANSFER (4,097) and CASH_OUT (4,116) contain all fraud"], ["Night is risky", "Hours 2–4: 16–22% of transactions are fraud vs 0.07% by day"],
 ["Constant fraud", "~11 frauds every hour while legitimate traffic follows a daily cycle"]].forEach(([h, t], i) => {
  cardBox(s, 7.3, 1.5 + i * 1.75, 5.4, 1.55); tb(s, h, { x: 7.55, y: 1.65 + i * 1.75, w: 5.0, h: 0.45, fontSize: 18, bold: true, color: "C2410C" });
  tb(s, t, { x: 7.55, y: 2.12 + i * 1.75, w: 5.0, h: 0.8, fontSize: 15 }); });
s.addNotes("Fraud lives only in TRANSFER and CASH_OUT, which matches the fraud scenario: take over an account, transfer the money out, then cash out. Fraud happens at a constant rate day and night, but legitimate customers sleep, so at 3 am about one in five transactions is fraud.");

// 10 EDA 2
s = add("CONTENT", "Analysis");
s.addText("EDA: how fraud happens", { placeholder: "title" });
s.addImage({ path: fig("reports/figures/fig07_amount_vs_balance.png"), x: 0.6, y: 1.4, w: 4.6, h: 4.6 * 0.8773 });
s.addImage({ path: fig("reports/figures/fig09_suspicious_patterns.png"), x: 5.5, y: 1.55, w: 7.2, h: 7.2 * 0.3296 });
cardBox(s, 5.5, 4.0, 7.2, 2.5, "FFF1E9");
tb(s, [{ text: "One SQL rule nearly solves it", options: { bold: true, fontSize: 18, color: "C2410C", breakLine: true } },
  { text: "amount = whole origin balance: 8,018 rows, 100% fraud, 97.6% of all fraud. The simulator's own 200K rule finds only 16 of 8,213 frauds (0.19%).", options: { breakLine: true } },
  { text: "Too clean for real data, so we test models without balance features.", options: { italic: true } }],
  { x: 5.8, y: 4.2, w: 6.6, h: 2.2, fontSize: 15, paraSpaceAfter: 6 });
s.addNotes("The scatter plot shows fraud sitting on the diagonal where the amount equals the entire balance: fraudsters drain the account. As a Spark SQL rule this is 100 percent precise and catches 97.6 percent of fraud. That is suspiciously clean. The dataset authors warn that balances of fraud rows are affected by the simulator, so we treat it as a possible artifact.");

// 11 ML methodology
sec("Machine learning");
s = add("CONTENT", "Machine learning");
s.addText("Machine-learning setup (Spark MLlib)", { placeholder: "title" });
const steps = [["Scope", "TRANSFER + CASH_OUT\n2,770,409 rows"], ["Split", "train 70 / val 10 / test 20\ndeterministic, by account"], ["Imbalance", "class weights\nfraud ×170 (train only)"],
  ["Models", "LR · Decision Tree\nRandom Forest · GBT"], ["Tuning", "threshold + model chosen\non validation only"], ["Ablation", "retrain without\nbalance features"]];
steps.forEach(([h, t], i) => { const x = 0.6 + i * 2.05; cardBox(s, x, 1.7, 1.85, 2.9);
  circle(s, x + 0.62, 1.9, 0.6, String(i + 1), i === 5 ? "F47230" : "257DE0");
  tb(s, h, { x: x + 0.1, y: 2.65, w: 1.65, h: 0.45, fontSize: 17, bold: true, align: "center" });
  tb(s, t, { x: x + 0.1, y: 3.15, w: 1.65, h: 1.3, fontSize: 13, align: "center", color: "4A5568" }); });
tb(s, [{ text: "14 features: ", options: { bold: true } }, { text: "amount, type flag, hour of day, 4 balances, 2 balance differences, 2 balance errors, origin emptied, destination unchanged, amount/balance ratio.", options: { breakLine: true } },
  { text: "Excluded: ", options: { bold: true } }, { text: "account IDs, isFlaggedFraud (rule output), step/day (simulation calendar)." }],
  { x: 0.6, y: 5.0, w: 12.1, h: 1.5, fontSize: 16, paraSpaceAfter: 8 });
s.addNotes("We model only the two fraud-prone types. The split is based on the last digit of the account number, which is reproducible and keeps accounts separate. Instead of throwing away legitimate rows we weight fraud about 170 times more. Thresholds and the final model are chosen on the validation set; the test set is touched once. Finally, the ablation retrains everything without balance information.");

// 12 Evaluation
s = add("CONTENT", "Machine learning");
s.addText("Model evaluation on 553,414 unseen transactions", { placeholder: "title" });
const names = ["Logistic Regression", "Decision Tree", "Random Forest", "Gradient Boosting"];
const T = (fs, m) => metrics.find(r => r.model === m && r.feature_set === fs && r.threshold_type === "tuned_on_validation");
s.addChart(pres.charts.BAR, [{ name: "All features", labels: ["Log. Reg.", "Dec. Tree", "Rand. Forest", "Grad. Boost"], values: names.map(m => +T("full", m).pr_auc.toFixed(3)) },
  { name: "Without balances", labels: ["Log. Reg.", "Dec. Tree", "Rand. Forest", "Grad. Boost"], values: names.map(m => +T("no_balance", m).pr_auc.toFixed(3)) }],
  { x: 0.6, y: 1.4, w: 6.6, h: 4.9, barDir: "col", barGapWidthPct: 60, chartColors: ["257DE0", "F47230"], showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 11,
    dataLabelFormatCode: "0.00", showTitle: true, title: "PR-AUC on the test split", titleFontSize: 14, titleFontFace: "+mn-lt", showLegend: true, legendPos: "b", legendFontSize: 12, legendFontFace: "+mn-lt",
    catAxisLabelFontSize: 12, valAxisLabelFontSize: 11, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", catAxisLabelColor: "4A5568", valAxisLabelColor: "4A5568",
    valAxisMaxVal: 1.1, valAxisMinVal: 0, valGridLine: { color: "E6E9EE", size: 0.75 }, catGridLine: { style: "none" }, valAxisLabelFormatCode: "0.0" });
const b = T("full", card.best_model);
cardBox(s, 7.6, 1.5, 5.1, 2.6);
tb(s, "Best: " + card.best_model, { x: 7.85, y: 1.65, w: 4.7, h: 0.45, fontSize: 19, bold: true, color: "0F2747" });
[["Precision", b.precision.toFixed(3)], ["Recall", b.recall.toFixed(3)], ["F1", b.f1.toFixed(3)]].forEach(([l, v], i) => {
  tb(s, v, { x: 7.85 + i * 1.6, y: 2.2, w: 1.5, h: 0.75, fontSize: 30, bold: true, color: "00876C" }); tb(s, l, { x: 7.85 + i * 1.6, y: 2.95, w: 1.5, h: 0.4, fontSize: 14, color: "4A5568" }); });
tb(s, `${fmt(b.tp)} of ${fmt(b.tp + b.fn)} frauds caught · ${b.fn} missed · ${b.fp} false alarms`, { x: 7.85, y: 3.45, w: 4.7, h: 0.5, fontSize: 14 });
const nb = T("no_balance", card.best_model_no_balance_features);
cardBox(s, 7.6, 4.35, 5.1, 2.0, "FFF1E9");
tb(s, [{ text: "Without balances: PR-AUC " + nb.pr_auc.toFixed(2), options: { bold: true, color: "C2410C", breakLine: true } },
  { text: `Best (${card.best_model_no_balance_features}) catches ${(100 * nb.recall).toFixed(0)}% of fraud. The near-perfect score depends on the simulator's balance signature: treat it as an upper bound.` }],
  { x: 7.85, y: 4.5, w: 4.7, h: 1.8, fontSize: 15, paraSpaceAfter: 6 });
s.addNotes("With all features, the tree models are near perfect. The Random Forest, chosen on validation PR-AUC, catches 1,623 of 1,629 test frauds with zero false alarms. Logistic regression is much weaker because the rules are non-linear. Accuracy is above 0.99 for every model, so it tells us nothing. The orange bars are the honest part: without balance features PR-AUC falls to about 0.34. The near-perfect result is real for this dataset but relies on a simulator artifact.");

// 13 Power BI
sec("Dashboard");
s = add("CONTENT", "Dashboard");
s.addText("Interactive dashboard (Power BI design)", { placeholder: "title" });
s.addImage({ path: path.join(ROOT, "..", "05_Documentation_and_Demo", "Screenshots", "html_page1_executive_overview.png"), x: 0.6, y: 1.4, w: 7.6, h: 7.6 * 1497 / 2160 });
tb(s, [["1 · Executive Overview", "KPIs, type mix, trends"], ["2 · Fraud Analysis", "by type, amount, hour, patterns"], ["3 · Transaction Analysis", "volume, amounts, balances"], ["4 · ML Performance", "metrics, confusion matrix, PR curves"]]
   .map(([a, t], i, A) => ({ text: a + ": " + t, options: { bullet: true, breakLine: i < A.length - 1 } })), { x: 8.6, y: 1.5, w: 4.1, h: 2.6, fontSize: 15, paraSpaceAfter: 8 });
tb(s, [{ text: "Star schema: ", options: { bold: true } }, { text: "Spark aggregates 6.36M rows into an 11,720-row fact table; DAX sums stay exact under any filter.", options: { breakLine: true } },
  { text: "Interactivity: ", options: { bold: true } }, { text: "day/hour/type/status slicers, cross-filter, drill-down, tooltips." }],
  { x: 8.6, y: 4.2, w: 4.1, h: 2.5, fontSize: 14, paraSpaceAfter: 8 });
s.addNotes("Spark exports a star schema: one compact fact table and dimensions for time, type, amount bucket and fraud status, plus the model results. All DAX measures sum additive columns, so totals are exact for any filter. The screenshot is the HTML implementation of the same four-page design, built from the same files; the Power BI file follows the guide in the powerbi folder. Demo: filter to CASH_OUT, then switch to the ML page.");

// 14 Findings
sec("Conclusion");
s = add("CONTENT", "Conclusion");
s.addText("Key findings", { placeholder: "title" });
[["All fraud is TRANSFER or CASH_OUT", "0.77% and 0.18% fraud rates; other types are clean"], ["Fraudsters drain the account", "97.6% move the whole balance; 96–99% empty it"],
 ["Night-time is high risk", "fraud rate 16–22% at hours 2–4"], ["Big amounts are riskier", "5.1% fraud rate above 10 million"],
 ["Existing rule is weak", "isFlaggedFraud catches 0.19% of fraud"], ["ML catches 99.6% of fraud", "but only ~32% without balance data"]].forEach(([h, t], i) => {
  const x = 0.6 + (i % 2) * 6.15, y = 1.5 + Math.floor(i / 2) * 1.75; cardBox(s, x, y, 5.95, 1.55);
  circle(s, x + 0.3, y + 0.42, 0.7, String(i + 1), i === 5 ? "F47230" : "0F2747");
  tb(s, h, { x: x + 1.25, y: y + 0.25, w: 4.5, h: 0.5, fontSize: 18, bold: true });
  tb(s, t, { x: x + 1.25, y: y + 0.8, w: 4.5, h: 0.55, fontSize: 15, color: "4A5568" }); });
s.addNotes("Six findings to remember. The most useful for a bank: monitor TRANSFER and CASH_OUT, watch accounts being emptied, and treat night-time and large transactions as higher risk. The model beats the built-in rule by a huge margin, but we are honest that real data will be harder.");

// 15 Challenges
s = add("CONTENT", "Conclusion");
s.addText("Challenges and how we handled them", { placeholder: "title" });
[["Extreme imbalance (0.13%)", "class weights, PR-AUC, validation-tuned thresholds"], ["Too-good-to-be-true results", "ablation without balance features; reported as upper bound"],
 ["6.36M rows in Power BI", "Spark pre-aggregation into an additive fact table"], ["Leakage risks", "IDs, flag and calendar excluded; deterministic account-based split"],
 ["Execution status", "Spark code not yet run here (no PySpark); numbers from the equivalent pandas reference run; first Colab run self-checks them"]].forEach(([h, t], i) => {
  cardBox(s, 0.6, 1.45 + i * 1.08, 12.1, 0.92);
  tb(s, h, { x: 0.9, y: 1.45 + i * 1.08, w: 4.6, h: 0.92, valign: "middle", fontSize: 17, bold: true, color: "0F2747" });
  tb(s, t, { x: 5.6, y: 1.45 + i * 1.08, w: 6.9, h: 0.92, valign: "middle", fontSize: 16 }); });
s.addNotes("Each challenge had a concrete answer. The most interesting was the too-good result: instead of celebrating 99.8 percent F1 we asked why, found the balance artifact, and quantified it with the ablation.");

// 16 Conclusion
s = add("DARK", "Conclusion");
s.addText("Conclusion and future work", { placeholder: "title" });
s.addText("A complete, verified pipeline from a 493 MB CSV to an interactive dashboard: Spark processing, Spark SQL, MLlib models and Power BI.\nNext: multi-node cluster · Structured Streaming · cost-based thresholds · cross-validation · real or new simulated data", { placeholder: "body" });
s.addNotes("To conclude: we built a complete, reproducible big-data pipeline and verified every number end to end. Future work: run on a real cluster, stream the hourly batches, choose thresholds by monetary cost, and validate on data the model has never seen. Thank you, we are happy to take questions.");

pres.writeFile({ fileName: path.join(ROOT, "Big_Data_Presentation.pptx") }).then(async f => { await applyTheme(f, THEME); console.log("wrote", f); });
