// Builds Machine_Learning_Presentation.pptx and Final_Integrated_Presentation.pptx from tools/facts.json + saved figures.
// Usage: node build_presentations.js <pptx-skill-dir>
const pptxgen = require("pptxgenjs");
const fs = require("fs"), path = require("path");
const { applyTheme } = require(path.join(process.argv[2], "scripts/apply_theme.js"));
const ROOT = path.resolve(__dirname, "..", "..");
const F = JSON.parse(fs.readFileSync(path.join(__dirname, "facts.json")));
const fmt = n => Math.round(n).toLocaleString("en-US");
const THEME = { name: "Fraud Assistant", headFontFace: "Calibri", bodyFontFace: "Calibri",
  colors: { dk1: "1B1F27", lt1: "FFFFFF", dk2: "0F2747", lt2: "F2F5F9", accent1: "F47230", accent2: "257DE0",
            accent3: "00B894", accent4: "F2A600", accent5: "6A4CE2", accent6: "EC4647", hlink: "257DE0", folHlink: "6A4CE2" } };
const P = p => path.join(ROOT, p);
const sizeOf = p => { const b = fs.readFileSync(p); return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) }; };

function makeDeck() {
  const pres = new pptxgen(); pres.layout = "LAYOUT_WIDE";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  const C = pres.SchemeColor;
  pres.defineSlideMaster({ title: "DARK", background: { color: "0F2747" },
    objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.2, w: 11.7, h: 1.7, fontSize: 42, bold: true, color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
              { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 4.05, w: 11.7, h: 1.6, fontSize: 20, color: "CADCFC", valign: "top", margin: 0 }, text: "" } }] });
  pres.defineSlideMaster({ title: "CONTENT", background: { color: "FFFFFF" },
    objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.85, fontSize: 30, bold: true, color: C.text2, valign: "middle", align: "left", margin: 0 }, text: "" } },
              { text: { text: "FraudLens AI · Turning Financial Data into Fraud Intelligence · PaySim synthetic data", options: { x: 0.6, y: 7.0, w: 8, h: 0.3, fontSize: 10, color: "7A8494", margin: 0 } } }],
    slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: "7A8494", align: "right" } });
  const H = {
    pres, C,
    tb: (s, text, o) => s.addText(text, Object.assign({ isTextBox: true, margin: 0, fontSize: 15, color: "1B1F27", valign: "top" }, o)),
    card: (s, x, y, w, h, fill) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill || "F2F5F9" }, line: { color: fill || "F2F5F9" } }),
    circle: (s, x, y, d, label, fill) => { s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill } });
      s.addText(label, { isTextBox: true, x, y, w: d, h: d, align: "center", valign: "middle", fontSize: 15, bold: true, color: "FFFFFF", margin: 0 }); },
    image: (s, rel, x, y, maxW, maxH) => { const p = P(rel); const { w, h } = sizeOf(p); const r = Math.min(maxW / w, maxH / h);
      s.addImage({ path: p, x: x + (maxW - w * r) / 2, y, w: w * r, h: h * r }); },
    stat: (s, x, y, w, value, label, color) => { H.card(s, x, y, w, 1.7);
      H.tb(s, value, { x: x + 0.25, y: y + 0.2, w: w - 0.5, h: 0.8, fontSize: 32, bold: true, color: color || "0F2747" });
      H.tb(s, label, { x: x + 0.25, y: y + 1.05, w: w - 0.5, h: 0.55, fontSize: 13, color: "4A5568" }); },
    bullets: (s, items, o) => s.addText(items.map((t, i, A) => ({ text: t, options: { bullet: true, breakLine: i < A.length - 1 } })),
      Object.assign({ isTextBox: true, margin: 0, fontSize: 16, color: "1B1F27", valign: "top", paraSpaceAfter: 8 }, o)),
    add: (layout, sec) => pres.addSlide({ masterName: layout, sectionTitle: sec }),
  };
  return H;
}
const T = F.test, tiers = Object.fromEntries(F.tiers.map(t => [t.tier, t]));

// ============================================================ ML deck
(async () => {
  let H = makeDeck(), pres = H.pres, s;
  pres.addSection({ title: "Problem" });
  s = H.add("DARK", "Problem"); s.addText("FraudLens AI", { placeholder: "title" });
  s.addText("Turning Financial Data into Fraud Intelligence\nMachine Learning project · Explainable Mobile-Money Fraud Investigation Assistant (Field 03 · ID 11)", { placeholder: "body" });
  H.tb(s, "Team: Thomas Fekry (692400168) · Judy Melouk (692400103) · Susanah Elkess Dawoud (692400590)", { x: 0.8, y: 6.3, w: 11.8, h: 0.4, fontSize: 14, color: "9FB3CF" });
  s.addNotes("Our ML project builds an investigation assistant on the PaySim data: it ranks suspicious transactions, explains each score with SHAP, and lets an investigator review, escalate and add notes.");

  s = H.add("CONTENT", "Problem"); s.addText("Problem, users and success criteria", { placeholder: "title" });
  H.stat(s, 0.6, 1.5, 3.9, fmt(F.kpi.rows), "transactions (PaySim, synthetic)"); H.stat(s, 4.7, 1.5, 3.9, F.kpi.fraud_rate_pct.toFixed(3) + "%", "are fraud: 1 in 775", "C2410C");
  H.stat(s, 8.8, 1.5, 3.9, "16 / 8,213", "frauds caught by the existing rule", "C2410C");
  H.bullets(s, ["Users: fraud investigators (Streamlit app) and risk managers (Power BI)",
    "Task: binary classification used for RISK RANKING of TRANSFER / CASH_OUT",
    "Success criteria (test): recall ≥ 0.95 · High-tier precision ≥ 0.90 · PR-AUC ≥ 0.90 · false alarms reported per tier",
    "Every alert explained; app validates input and never treats a score as proof"], { x: 0.6, y: 3.6, w: 12.1, h: 3 });
  s.addNotes("Fraud is rare and costly; investigators can only check a few cases, so we need a ranking. We fixed measurable criteria before modelling: recall, High-tier precision, PR-AUC, and we report false alarms because the project brief says to quantify them.");

  pres.addSection({ title: "Data" });
  s = H.add("CONTENT", "Data"); s.addText("Data understanding and cleaning", { placeholder: "title" });
  H.bullets(s, ["Kaggle ealaxi/paysim1 · PaySim simulator (Lopez-Rojas et al., EMSS 2016) · synthetic",
    "6,362,620 × 11 · 0 missing · 0 duplicates · nothing removed (before = after)",
    "Fraud only in TRANSFER (4,097) and CASH_OUT (4,116) → model scope 2,770,409 rows",
    "IDs: nameOrig 99.98 % unique (split key only) · isFlaggedFraud = rule output → excluded",
    "Outliers (IQR / Z): kept: fraud is over-represented among them → log transform + amount z-score",
    "Balance columns: possible simulator artifact → tested with an ablation"], { x: 0.6, y: 1.45, w: 6.4, h: 5.3, fontSize: 15 });
  H.image(s, "02_Machine_Learning_Project/Outputs/figures/02_outliers_before_after.png", 7.2, 1.6, 5.6, 4.6);
  s.addNotes("Data quality is measured, not assumed: no missing values or duplicates. We kept outliers because they are the fraud signal, and we flagged ID and leakage columns explicitly.");

  s = H.add("CONTENT", "Data"); s.addText("EDA: evidence-based findings (training split)", { placeholder: "title" });
  H.image(s, "02_Machine_Learning_Project/Outputs/figures/03B_feature_vs_target.png", 0.6, 1.4, 12.1, 3.0);
  [["Drain the account", "the whole origin balance is moved in almost all frauds"], ["First-contact destinations", "about 63 % of frauds vs 15 % of legitimate go to a never-seen destination"],
   ["Night-time anomaly", "much higher fraud rate at hours 1–6"]].forEach(([h, t], i) => { const x = 0.6 + i * 4.1; H.card(s, x, 4.75, 3.85, 1.9);
     H.tb(s, h, { x: x + 0.25, y: 4.9, w: 3.4, h: 0.45, fontSize: 17, bold: true, color: "C2410C" }); H.tb(s, t, { x: x + 0.25, y: 5.4, w: 3.4, h: 1.1, fontSize: 14 }); });
  s.addNotes("Three of our EDA findings: draining, first-contact destinations, which is our sequence anomaly, and night-time activity. Each one became a feature.");

  pres.addSection({ title: "Modelling" });
  s = H.add("CONTENT", "Modelling"); s.addText("Preprocessing and new features", { placeholder: "title" });
  H.bullets(s, ["Account-based split 70 / 10 / 20 (same as the Big Data MLlib split); EDA used train only",
    "Pipeline fitted on train only: amount z-score → median imputer → (LR: signed-log + scaler) → model",
    "class_weight = balanced (no resampling → no leakage into validation)",
    "NEW sequence features from earlier steps only: destination new?, prior transactions, steps since last, usual amount",
    "NEW amount anomaly: z-score of log(amount) within type (learned on train)"], { x: 0.6, y: 1.45, w: 7.2, h: 5, fontSize: 15 });
  const ww = F.with_without; H.card(s, 8.1, 1.5, 4.6, 4.6);
  H.tb(s, "Validation: with vs without new features", { x: 8.35, y: 1.65, w: 4.1, h: 0.5, fontSize: 15, bold: true, color: "0F2747" });
  H.tb(s, ww.map(r => `${r.algorithm.replace("Hist Gradient Boosting", "HistGB")} · ${r.features}: PR-AUC ${r.val_PR_AUC.toFixed(4)}, FN ${r.FN}, FP ${r.FP}`).join("\n"),
       { x: 8.35, y: 2.3, w: 4.1, h: 3.6, fontSize: 13, paraSpaceAfter: 6 });
  s.addNotes("All learned steps sit inside the pipeline, so they are fitted on training data only, also inside cross-validation. The new sequence and amount features reduce errors, most visibly for logistic regression.");

  s = H.add("CONTENT", "Modelling"); s.addText("Three algorithms: default vs tuned", { placeholder: "title" });
  const vt = F.val_table;
  s.addChart(pres.charts.BAR, [{ name: "default", labels: ["Log. Regression", "Random Forest", "Hist. Grad. Boosting"], values: vt.filter(r => r.version === "default").map(r => r.val_PR_AUC) },
    { name: "tuned", labels: ["Log. Regression", "Random Forest", "Hist. Grad. Boosting"], values: vt.filter(r => r.version === "tuned").map(r => r.val_PR_AUC) }],
    { x: 0.6, y: 1.4, w: 7.4, h: 5.1, barDir: "col", chartColors: ["257DE0", "F47230"], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0000",
      dataLabelFontSize: 10, showTitle: true, title: "Validation PR-AUC (full training split refit)", titleFontSize: 14, titleFontFace: "+mn-lt", showLegend: true, legendPos: "b",
      legendFontFace: "+mn-lt", catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", valAxisMinVal: 0.98, valAxisMaxVal: 1.0,
      valAxisLabelFormatCode: "0.000", valGridLine: { color: "E6E9EE", size: 0.75 }, catGridLine: { style: "none" }, catAxisLabelColor: "4A5568", valAxisLabelColor: "4A5568" });
  H.bullets(s, ["Defaults first, then 3-fold stratified CV + RandomizedSearch (PR-AUC) on a 20 % development sample",
    "Refit on 1.94M rows; compare on validation; record runtime and complexity",
    `Selected (highest validation PR-AUC): ${F.model}`, "Trees ≈ ceiling; tuning gains within noise; LR weaker (non-linear signal)"],
    { x: 8.3, y: 1.5, w: 4.4, h: 5, fontSize: 14 });
  s.addNotes("Logistic regression, random forest and gradient boosting are three different families. We trained defaults first, tuned with cross-validation, and selected on validation PR-AUC only. A first draft rule used a timing tie-break, and we dropped it because the timing difference was noise. This is documented in the notebook.");

  pres.addSection({ title: "Evaluation" });
  s = H.add("CONTENT", "Evaluation"); s.addText("Final model on the untouched test split", { placeholder: "title" });
  H.stat(s, 0.6, 1.5, 2.9, T.recall.toFixed(4), "fraud recall", "00876C"); H.stat(s, 3.65, 1.5, 2.9, T.precision.toFixed(4), "precision");
  H.stat(s, 6.7, 1.5, 2.9, String(T.fp), "false alarms (FP)", "00876C"); H.stat(s, 9.75, 1.5, 2.95, String(T.fn), "missed frauds (FN)", "C2410C");
  H.image(s, "02_Machine_Learning_Project/Outputs/figures/06_confusion_roc_pr.png", 0.6, 3.45, 12.1, 3.35);
  s.addNotes(`On 553,414 unseen transactions the model catches ${T.tp} of ${T.tp + T.fn} frauds with ${T.fp} false alarms; PR-AUC ${T.pr_auc.toFixed(4)}. Accuracy is not shown on purpose: it is above 0.99 for every model.`);

  s = H.add("CONTENT", "Evaluation"); s.addText("Risk tiers and false alarms (the Watch item)", { placeholder: "title" });
  const rows = [["Tier", "Transactions", "Actual fraud", "False alarms", "Cumulative recall"].map(t => ({ text: t, options: { bold: true, color: "FFFFFF", fill: { color: "0F2747" } } }))];
  F.tiers.forEach(t => rows.push([t.tier, fmt(t.transactions), fmt(t.actual_fraud), fmt(t.false_alarms), (100 * t.cumulative_recall).toFixed(2) + "%"]));
  s.addTable(rows, { x: 0.6, y: 1.5, w: 7.4, colW: [1.4, 1.6, 1.4, 1.4, 1.6], fontSize: 14, rowH: 0.5, border: { type: "solid", pt: 0.5, color: "E3E8EF" } });
  H.bullets(s, ["Thresholds from VALIDATION evidence only", "High: ≥ decision threshold (≥ 95 % precision)",
    (F.medium_used ? "Medium watch list: validated lift ≥ 5×" : `Medium tier NOT used: on validation only ${F.tier_policy.reduce((a, b) => a + b.frauds, 0)} frauds fall below High (best band lift ${Math.max(...F.tier_policy.map(b => b.lift_vs_prevalence)).toFixed(1)}×, rule needs ≥ 5×)`), "Spare capacity → work down the ranked queue", "Scores are risk scores, not calibrated probabilities"], { x: 8.3, y: 1.5, w: 4.4, h: 4.5, fontSize: 15 });
  s.addNotes("This is the investigator's workload: how many cases to review per tier, how many frauds that catches, and how many false alarms it costs, all measured on the test split.");

  s = H.add("CONTENT", "Evaluation"); s.addText("Error analysis, reliability, honesty check", { placeholder: "title" });
  H.image(s, "02_Machine_Learning_Project/Outputs/figures/06_reliability.png", 0.6, 1.4, 7.4, 2.8);
  H.bullets(s, ["Missed frauds lack the draining signature (origin not emptied)", "Near-miss legitimate cases look like draining → human review",
    "Not calibrated: shown as 'risk score'", "Stable over time windows and CV folds"], { x: 0.6, y: 4.45, w: 7.4, h: 2.4, fontSize: 14 });
  H.card(s, 8.3, 1.5, 4.4, 5.0, "FFF1E9");
  H.tb(s, [{ text: "Without balance features", options: { bold: true, color: "C2410C", fontSize: 18, breakLine: true } },
    { text: `PR-AUC drops to ${F.ablation_pr_auc.toFixed(3)} (recall ${F.ablation_recall.toFixed(2)}).`, options: { breakLine: true } },
    { text: "PaySim fraud rows carry a balance signature, so our near-perfect scores are an UPPER BOUND for real data." }],
    { x: 8.55, y: 1.7, w: 3.9, h: 4.6, fontSize: 15, paraSpaceAfter: 8 });
  s.addNotes("We studied every missed fraud and the near-misses, checked calibration and stability, and ran an ablation without balances. It shows the main limitation honestly: synthetic data makes the task easier than reality.");

  pres.addSection({ title: "Explainability" });
  s = H.add("CONTENT", "Explainability"); s.addText("SHAP: global behaviour", { placeholder: "title" });
  H.image(s, "02_Machine_Learning_Project/XAI_Results/07_shap_global.png", 0.6, 1.4, 12.1, 4.7);
  H.tb(s, "Exact TreeSHAP · base + Σ SHAP = model output for every row (error < 1e-8) · cross-checked against brute-force Shapley values", { x: 0.6, y: 6.3, w: 12.1, h: 0.5, fontSize: 13, color: "4A5568" });
  s.addNotes("Globally, the model relies on how the amount relates to the origin balance, balance consistency, and destination history. This matches the documented fraud scenario. The explanations are exact: they add up to the model score.");

  s = H.add("CONTENT", "Explainability"); s.addText("SHAP: why THIS transaction was flagged", { placeholder: "title" });
  H.image(s, "02_Machine_Learning_Project/XAI_Results/07_local_true_positive.png", 0.6, 1.4, 6.9, 4.0);
  H.bullets(s, ["Plain-language reasons are generated from the SHAP values (shown in the app)", "Amount anomaly: size vs type and vs the destination's usual inflow",
    "Sequence anomaly: first contact / time since the destination's last inflow", "Limits: explains the model, not causes; correlated features share credit"],
    { x: 7.8, y: 1.5, w: 4.9, h: 5, fontSize: 14 });
  s.addNotes("Locally, each transaction gets its own reasons. For example: 'the amount equals the whole balance', 'first-ever transfer to this destination'. Orange bars raise the risk, blue bars lower it.");

  pres.addSection({ title: "Application" });
  s = H.add("CONTENT", "Application"); s.addText("Streamlit Investigation Assistant", { placeholder: "title" });
  [["Overview", "model card · test metrics · false alarms per tier · disclaimer"], ["Investigation Queue", `ranked unseen transactions (${fmt(F.queue.rows)}) · filters · details · SHAP reasons`],
   ["Review panel", "Under review / No fraud found / Escalated · investigator · notes → review_log.csv"], ["Score new transactions", "form or CSV · validated inputs · explicit destination-history source (unknown / file only / file + prior)"],
   ["Same pipeline", "loads fraud_pipeline.joblib · same feature code · schema asserted at start-up"], ["Tested (pytest)", "invalid / empty / malformed inputs · app = notebook scores · pages smoke-tested with a stand-in (real-Streamlit tests pending)"]].forEach(([h, t], i) => {
    const x = 0.6 + (i % 3) * 4.1, y = 1.5 + Math.floor(i / 3) * 2.6; H.card(s, x, y, 3.85, 2.3); H.circle(s, x + 0.25, y + 0.25, 0.55, String(i + 1), i < 3 ? "00B894" : "257DE0");
    H.tb(s, h, { x: x + 0.95, y: y + 0.32, w: 2.8, h: 0.45, fontSize: 16, bold: true }); H.tb(s, t, { x: x + 0.25, y: y + 1.0, w: 3.4, h: 1.2, fontSize: 13, color: "4A5568" }); });
  s.addNotes("Live demo: open the queue, pick the top transaction, read its reasons, then escalate with a note. Then upload an invalid CSV to show the friendly validation messages. The app never says 'fraud'; it says 'flagged for review'.");

  s = H.add("DARK", "Application"); s.addText("Conclusion", { placeholder: "title" });
  s.addText(`${F.model}: recall ${T.recall.toFixed(4)}, ${T.fp} false alarms on unseen data, every alert explained.\nHonest limit: synthetic balance signature, so real data, calibration and monitoring come next.`, { placeholder: "body" });
  s.addNotes("To conclude: the assistant ranks, explains and supports review. Results are excellent on PaySim, and we have quantified why they are an upper bound.");
  await pres.writeFile({ fileName: P("02_Machine_Learning_Project/Machine_Learning_Presentation.pptx") });
  await applyTheme(P("02_Machine_Learning_Project/Machine_Learning_Presentation.pptx"), THEME);

  // ============================================================ Integrated deck
  H = makeDeck(); pres = H.pres;
  pres.addSection({ title: "Idea" });
  s = H.add("DARK", "Idea"); s.addText("One integrated system", { placeholder: "title" });
  s.addText("FraudLens AI · Turning Financial Data into Fraud Intelligence\nBig Data (PySpark) + Machine Learning (scikit-learn, SHAP) + Streamlit + Power BI · Field 03 ID 11", { placeholder: "body" });
  H.tb(s, "Team: Thomas Fekry (692400168) · Judy Melouk (692400103) · Susanah Elkess Dawoud (692400590)", { x: 0.8, y: 6.3, w: 11.8, h: 0.4, fontSize: 14, color: "9FB3CF" });
  s.addNotes("This short deck shows how our two course projects form one working fraud-investigation system.");
  s = H.add("CONTENT", "Idea"); s.addText("The idea: rank, explain, review", { placeholder: "title" });
  [["Rank", "score every TRANSFER / CASH_OUT, order the queue by risk"], ["Explain", "amount and sequence anomalies with exact SHAP reasons"], ["Review", "investigators mark reviewed, escalate, add notes"], ["Watch", "quantify false alarms and fraud recall on synthetic data"]].forEach(([h, t], i) => {
    const x = 0.6 + i * 3.08; H.card(s, x, 1.6, 2.9, 3.4); H.circle(s, x + 1.1, 1.85, 0.7, String(i + 1), ["257DE0", "F47230", "00B894", "C2410C"][i]);
    H.tb(s, h, { x: x + 0.2, y: 2.75, w: 2.5, h: 0.5, fontSize: 20, bold: true, align: "center" }); H.tb(s, t, { x: x + 0.2, y: 3.35, w: 2.5, h: 1.5, fontSize: 14, align: "center", color: "4A5568" }); });
  H.tb(s, `${fmt(F.kpi.rows)} PaySim transactions · ${fmt(F.kpi.fraud)} frauds · synthetic data`, { x: 0.6, y: 5.5, w: 12.1, h: 0.5, fontSize: 16, color: "4A5568", align: "center" });
  s.addNotes("The brief: rank suspicious mobile-money transactions for human investigation, explain amount and sequence anomalies, provide a review panel, and quantify false alarms and recall.");
  pres.addSection({ title: "Architecture" });
  s = H.add("CONTENT", "Architecture"); s.addText("Shared architecture", { placeholder: "title" });
  H.image(s, "03_Integrated_System/Architecture_Diagram.png", 0.6, 1.3, 12.1, 5.55);
  s.addNotes("Spark processes all rows and exports both the Power BI star schema and the destination history. The ML project builds features with one shared module, trains, evaluates and explains, then saves one pipeline that the Streamlit app loads.");
  s = H.add("CONTENT", "Architecture"); s.addText("Data flow and shared contracts", { placeholder: "title" });
  ["PaySim CSV (6.36M rows)", "Spark: clean + derive + Parquet", "Spark Window: destination history", "Shared features (same formulas)", "Saved pipeline + risk tiers", "Streamlit queue · Power BI"].forEach((t, i) => {
    const x = 0.6 + i * 2.06; H.card(s, x, 1.7, 1.9, 1.8, i < 3 ? "E8F1FC" : (i < 5 ? "FFF1E9" : "E3F7F2"));
    H.tb(s, t, { x: x + 0.12, y: 1.85, w: 1.66, h: 1.5, fontSize: 13, bold: true, align: "center", valign: "middle" }); });
  H.bullets(s, ["Contracts C1–C10: input, processed, history, 20-feature schema, model I/O, risk score, reference, queue, review log, Power BI tables",
    "History uses strictly earlier steps (same-step rows excluded); the Spark export is checked against Python when it exists (pending first Colab run)",
    "App asserts the feature schema at start-up; app scores = notebook scores (difference < 1e-9)"], { x: 0.6, y: 4.0, w: 12.1, h: 2.8, fontSize: 15 });
  s.addNotes("The integration is enforced by contracts and checks, not just folders: the same formulas everywhere, verified hand-overs, and a schema assertion in the app.");
  pres.addSection({ title: "System" });
  s = H.add("CONTENT", "System"); s.addText("Two front-ends, two responsibilities", { placeholder: "title" });
  [["Power BI: business intelligence", ["aggregated KPIs and trends", "fraud by type, amount, hour", "false alarms per risk tier", "model comparison, confusion, SHAP"], "FFF6E0"],
   ["Streamlit: investigation", ["one transaction at a time", "risk score, tier, SHAP reasons", "review · escalate · notes", "validated new inputs"], "E3F7F2"]].forEach(([h, items, fill], i) => {
    const x = 0.6 + i * 6.15; H.card(s, x, 1.6, 5.95, 4.6, fill); H.tb(s, h, { x: x + 0.3, y: 1.8, w: 5.4, h: 0.6, fontSize: 20, bold: true });
    H.bullets(s, items, { x: x + 0.3, y: 2.6, w: 5.4, h: 3.4, fontSize: 16 }); });
  s.addNotes("Power BI answers how much fraud, where, and how good the model is overall. The app answers whether this transaction is suspicious, why, and what the investigator decided. No functionality is duplicated.");
  s = H.add("CONTENT", "System"); s.addText("Final results (unseen test data)", { placeholder: "title" });
  H.stat(s, 0.6, 1.5, 3.9, T.recall.toFixed(4), "fraud recall", "00876C"); H.stat(s, 4.7, 1.5, 3.9, String(T.fp), "false alarms", "00876C"); H.stat(s, 8.8, 1.5, 3.9, T.pr_auc.toFixed(4), "PR-AUC (ranking quality)");
  H.bullets(s, [`Model: ${F.model}, selected on validation PR-AUC`, `High tier: ${fmt(tiers.High.transactions)} cases → ${(100 * tiers.High.cumulative_recall).toFixed(2)} % of fraud`,
    (F.medium_used ? `Medium watch list: ${fmt(tiers.Medium.transactions)} cases` : `No Medium tier: validation showed no band below High worth a watch list (${tiers.Low.actual_fraud} test frauds left in Low)`), `Without balances: PR-AUC ${F.ablation_pr_auc.toFixed(3)} → results are an upper bound`],
    { x: 0.6, y: 3.6, w: 12.1, h: 3.2, fontSize: 16 });
  s.addNotes("These numbers come straight from the saved model card and are identical in the app and in Power BI. We verified that automatically.");
  s = H.add("CONTENT", "System"); s.addText("What was verified, and the limits", { placeholder: "title" });
  H.bullets(s, ["Power BI totals = KPI table (6,362,620 / 8,213; reference run until Spark runs); ML tables = model card", "App re-scores queue rows exactly like the notebook; SHAP adds up exactly",
    "Invalid, empty and malformed inputs rejected with friendly messages; pages smoke-tested with a Streamlit stand-in"], { x: 0.6, y: 1.5, w: 6.0, h: 4.5, fontSize: 15 });
  H.card(s, 6.9, 1.5, 5.8, 4.8, "FFF1E9");
  H.bullets(s, ["Spark: NOT yet executed (no PySpark here); first run = Colab, self-checking", "Streamlit: logic tested; real-runtime tests written, pending a machine with Streamlit", ".pbix: PENDING, build in Power BI Desktop from the guide", "PaySim is synthetic: results are an upper bound"],
    { x: 7.15, y: 1.75, w: 5.3, h: 4.4, fontSize: 15 });
  s.addNotes("We are transparent about what was executed where. Every claim on the left is backed by an automated check.");
  s = H.add("DARK", "System"); s.addText("Conclusion", { placeholder: "title" });
  s.addText("Spark scales the data · ML ranks and explains · Streamlit supports investigators · Power BI informs managers.\nOne dataset, one feature definition, one saved pipeline.", { placeholder: "body" });
  s.addNotes("One system, two courses: each part can be presented on its own, and together they form a working investigation assistant.");
  await pres.writeFile({ fileName: P("03_Integrated_System/Final_Integrated_Presentation.pptx") });
  await applyTheme(P("03_Integrated_System/Final_Integrated_Presentation.pptx"), THEME);
  console.log("decks written");
})();
