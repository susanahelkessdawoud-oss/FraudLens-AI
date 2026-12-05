"""Cells for sections 9-12."""
from nb_part1 import CELLS, M, P  # noqa: F401

# ------------------------------------------------------------------ SECTION 9
M(r"""---
# 9. Machine Learning
**What this section does:** trains **4 Spark MLlib classifiers**: Logistic Regression, Decision Tree, Random Forest and Gradient-Boosted Trees. Each is trained on **two feature sets**:
* **full**: all 14 features;
* **no_balance**: only `amount`, `is_transfer`, `hour_of_day`. This is a *leakage check*, because the dataset authors warn that balances of fraud rows are affected by the simulator.

For every model, the probability **threshold that maximises F1 is chosen on the validation split**, and the test split is used only for the final numbers.

**Why it is necessary:** comparing several algorithms under the same protocol shows which one fits the problem. The ablation shows how much of the performance depends on the balance artifact.

**Resilience:** each model is saved to Drive **immediately after training**, together with its results (`models/spark/training_results.json`). If Colab disconnects, run the notebook again: finished models are skipped. In `DEMO_MODE`, nothing is trained.

**Expected time on standard Colab (2 cores):** about 30–60 minutes for all 8 models (GBT and Random Forest take the longest). **Expected results** (from the validation run of the same protocol): tree models with full features reach PR-AUC ≥ 0.99; Logistic Regression is around 0.7; without balance features the best PR-AUC is around 0.3–0.35. Spark's numbers may differ slightly because its algorithms are implemented differently.""")
P(r"""from pyspark.ml import Pipeline, PipelineModel
from pyspark.ml.feature import StandardScaler
from pyspark.ml.classification import (LogisticRegression, DecisionTreeClassifier, RandomForestClassifier, GBTClassifier)
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from pyspark.ml.functions import vector_to_array

MODEL_NAMES = ["Logistic Regression", "Decision Tree", "Random Forest", "Gradient Boosting"]
FEATURE_SETS = {"full": FULL_FEATURES, "no_balance": NO_BALANCE_FEATURES}
THRESHOLDS = [round(0.01 * i, 2) for i in range(1, 100)]          # includes 0.50
slug = lambda name, fs: name.lower().replace(" ", "_") + ("" if fs == "full" else "_no_balance")

def make_classifier(name):
    common = dict(labelCol="label", featuresCol="features", weightCol="class_weight")
    tree = dict(maxMemoryInMB=512, cacheNodeIds=True, seed=SEED)
    if name == "Logistic Regression":
        return LogisticRegression(maxIter=100, regParam=1e-4, elasticNetParam=0.0, **common), True
    if name == "Decision Tree":
        return DecisionTreeClassifier(maxDepth=10, minInstancesPerNode=20, **tree, **common), False
    if name == "Random Forest":
        return RandomForestClassifier(numTrees=50, maxDepth=12, subsamplingRate=0.5,
                                      featureSubsetStrategy="sqrt", **tree, **common), False
    return GBTClassifier(maxIter=60, maxDepth=5, stepSize=0.1, **tree, **common), False

def build_pipeline(features, clf, scale):
    # VectorAssembler (+ StandardScaler for the linear model) -> classifier; fitted on TRAIN only
    if scale:
        return Pipeline(stages=[VectorAssembler(inputCols=features, outputCol="raw_features", handleInvalid="keep"),
                                StandardScaler(inputCol="raw_features", outputCol="features", withMean=True, withStd=True), clf])
    return Pipeline(stages=[VectorAssembler(inputCols=features, outputCol="features", handleInvalid="keep"), clf])

def with_score(pred):
    return pred.withColumn("score", vector_to_array("probability").getItem(1))

def counts_to_metrics(tp, fp, tn, fn, thr):
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    return {"threshold": thr, "tp": tp, "fp": fp, "tn": tn, "fn": fn, "accuracy": (tp + tn) / (tp + fp + tn + fn),
            "precision": prec, "recall": rec, "f1": 2 * prec * rec / (prec + rec) if prec + rec else 0.0,
            "fpr": fp / (fp + tn) if fp + tn else 0.0}

def curve(pred):
    # TP/FP at 99 thresholds computed in ONE distributed aggregation
    s = with_score(pred); pos = F.col("label") == 1.0
    aggs = [F.sum(((F.col("score") >= t) & pos).cast("long")).alias(f"tp{i}") for i, t in enumerate(THRESHOLDS)]
    aggs += [F.sum(((F.col("score") >= t) & ~pos).cast("long")).alias(f"fp{i}") for i, t in enumerate(THRESHOLDS)]
    aggs += [F.sum(pos.cast("long")).alias("P"), F.count("*").alias("N")]
    r = s.agg(*aggs).first(); P_pos, N_neg = r["P"], r["N"] - r["P"]
    return [counts_to_metrics(r[f"tp{i}"], r[f"fp{i}"], N_neg - r[f"fp{i}"], P_pos - r[f"tp{i}"], t)
            for i, t in enumerate(THRESHOLDS)]

def aucs(pred):
    ev = lambda m: BinaryClassificationEvaluator(labelCol="label", rawPredictionCol="rawPrediction", metricName=m).evaluate(pred)
    return {"roc_auc": ev("areaUnderROC"), "pr_auc": ev("areaUnderPR")}

def importances(model, name, features):
    last = model.stages[-1]
    vals = [abs(v) for v in last.coefficients.toArray()] if name == "Logistic Regression" else list(last.featureImportances.toArray())
    tot = sum(vals) or 1.0
    ranked = sorted(zip(features, [v / tot for v in vals]), key=lambda x: -x[1])
    return [{"feature": f_, "importance": float(v), "rank": i + 1} for i, (f_, v) in enumerate(ranked)]

RESULTS_PATH = P_("models", "spark", "training_results.json")
RESULTS = json.load(open(RESULTS_PATH)) if os.path.exists(RESULTS_PATH) and not FORCE_RERUN else {}
print("Models already trained and saved on Drive:", list(RESULTS) or "none")""")
P(r"""with timed("9 Machine Learning"):
    for fs, feats in FEATURE_SETS.items():
        for name in MODEL_NAMES:
            key, sl = f"{fs}|{name}", slug(name, fs)
            drive_dir, local_dir = P_("models", "spark", sl), L_("models", sl)
            if key in RESULTS and os.path.isdir(drive_dir):
                print(f"⏭  {key}: already trained ({RESULTS[key]['seconds']:.0f}s originally); skipping")
                continue
            if DEMO_MODE:
                print(f"⚠️  {key}: not trained yet and DEMO_MODE=True, so skipped"); continue
            t0 = time.time(); print(f"🏋️  training {key} on {SPLIT_SIZES['train']['0'] + SPLIT_SIZES['train']['1']:,} rows ...")
            clf, scale = make_classifier(name)
            model = build_pipeline(feats, clf, scale).fit(train)
            model.write().overwrite().save(local_dir); copy_to_drive(local_dir, drive_dir)
            p_val, p_test, p_train = model.transform(valid), model.transform(test), model.transform(train)
            val_curve = curve(p_val)
            thr = max(val_curve, key=lambda m: m["f1"])["threshold"]          # chosen on VALIDATION
            test_curve = curve(p_test)                                        # contains 0.50 and thr
            RESULTS[key] = {"model": name, "feature_set": fs, "features": feats, "threshold": thr,
                            "validation": aucs(p_val), "test_auc": aucs(p_test), "train_auc": aucs(p_train),
                            "test_curve": test_curve, "importance": importances(model, name, feats),
                            "seconds": round(time.time() - t0, 1)}
            json.dump(RESULTS, open(RESULTS_PATH, "w"), indent=1)               # checkpoint after EVERY model
            m = next(c for c in test_curve if c["threshold"] == thr)
            print(f"   ✅ {key}: threshold {thr} | test precision {m['precision']:.4f} recall {m['recall']:.4f} "
                  f"F1 {m['f1']:.4f} PR-AUC {RESULTS[key]['test_auc']['pr_auc']:.4f} | {time.time()-t0:.0f}s")
    check(len(RESULTS) == 8, f"{len(RESULTS)}/8 models trained and saved on Drive")""")
M(r"""**Explaining the actual output:** each line shows the model, the threshold chosen on validation, and its **test** precision, recall, F1 and PR-AUC. With full features, the tree models should be near perfect, and Logistic Regression clearly weaker because the decisive rule (amount = balance) is non-linear. The `no_balance` models are much weaker; that gap is the size of the balance effect. The training time per model is stored as evidence in `training_results.json`.""")

# ------------------------------------------------------------------ SECTION 10
M(r"""---
# 10. Model Evaluation
**What this section does:** compares all models on the untouched test split (accuracy, precision, recall, F1, ROC-AUC, PR-AUC, TP/FP/FN), **selects the best model by validation PR-AUC** (never by test results), plots confusion matrices, precision–recall curves and feature importance, checks for overfitting (train vs test PR-AUC), **reloads the saved best model from Drive and re-scores the test set live**, and compares predictions with actual labels per type.

**Why it is necessary:** with 0.3 % fraud, accuracy is misleading: predicting "never fraud" scores 99.7 %. Recall (fraud caught), precision (alerts that are real) and PR-AUC show the real quality. Reloading the model proves it was saved correctly and can be reused without retraining.

**Expected output:** a comparison table where every model has accuracy ≥ 0.99; the selected model with recall around 0.99 or more and very few false positives; the live re-scoring matching the stored result exactly.""")
P(r"""with timed("10 Model Evaluation"):
    rows = []
    for key, r in RESULTS.items():
        for ttype, thr in [("default_0.5", 0.5), ("tuned_on_validation", r["threshold"])]:
            m = next(c for c in r["test_curve"] if c["threshold"] == thr)
            rows.append({"model": r["model"], "feature_set": r["feature_set"], "split": "test", "threshold_type": ttype,
                         "threshold": thr, "accuracy": m["accuracy"], "precision": m["precision"], "recall": m["recall"],
                         "f1": m["f1"], "roc_auc": r["test_auc"]["roc_auc"], "pr_auc": r["test_auc"]["pr_auc"],
                         "tp": m["tp"], "fp": m["fp"], "tn": m["tn"], "fn": m["fn"],
                         "train_pr_auc": r["train_auc"]["pr_auc"], "validation_pr_auc": r["validation"]["pr_auc"]})
    METRICS = pd.DataFrame(rows)
    tuned = METRICS[METRICS.threshold_type == "tuned_on_validation"]
    BEST = tuned[tuned.feature_set == "full"].sort_values("validation_pr_auc", ascending=False).model.iloc[0]
    BEST_NB = tuned[tuned.feature_set == "no_balance"].sort_values("validation_pr_auc", ascending=False).model.iloc[0]
    cols = ["model", "threshold", "accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc", "tp", "fp", "fn",
            "train_pr_auc", "validation_pr_auc"]
    print("TEST results, ALL features, threshold tuned on validation:")
    display(tuned[tuned.feature_set == "full"][cols].round(4).reset_index(drop=True))
    print("TEST results, WITHOUT balance features:")
    display(tuned[tuned.feature_set == "no_balance"][cols].round(4).reset_index(drop=True))
    print("Same full-feature models at the default threshold 0.5:")
    display(METRICS[(METRICS.threshold_type == "default_0.5") & (METRICS.feature_set == "full")][["model", "precision", "recall", "f1", "tp", "fp", "fn"]].round(4))
    b = tuned[(tuned.feature_set == "full") & (tuned.model == BEST)].iloc[0]
    fact("best_model", BEST); fact("best_model_no_balance", BEST_NB)
    fact("best_test_metrics", {k: float(b[k]) for k in ["threshold", "precision", "recall", "f1", "pr_auc", "roc_auc", "tp", "fp", "fn"]})
    print(f"\n🏆 Selected model (highest VALIDATION PR-AUC): {BEST}: test precision {b.precision:.4f}, recall {b.recall:.4f}, "
          f"F1 {b.f1:.4f}, PR-AUC {b.pr_auc:.4f}; caught {int(b.tp):,} of {int(b.tp + b.fn):,} frauds, {int(b.fp):,} false alarms")""")
P(r"""# Overfitting check and figures
ov = tuned[["model", "feature_set", "train_pr_auc", "pr_auc"]].copy()
ov["gap (train - test)"] = ov.train_pr_auc - ov.pr_auc
print("Overfitting check (PR-AUC):"); display(ov.round(4))
MC = {"Logistic Regression": LEGIT, "Decision Tree": FRAUD, "Random Forest": AQUA, "Gradient Boosting": YELLOW}

fig, axes = plt.subplots(1, 4, figsize=(17, 3.8))
for a, name in zip(axes, MODEL_NAMES):
    r = tuned[(tuned.model == name) & (tuned.feature_set == "full")].iloc[0]
    mat = np.array([[r.tn, r.fp], [r.fn, r.tp]])
    a.imshow([[0, 1], [1, 0]], cmap=plt.matplotlib.colors.ListedColormap(["#cce3fd", "#fde0d2"]))
    for i in range(2):
        for j in range(2): a.text(j, i, f"{int(mat[i, j]):,}", ha="center", va="center", fontsize=12, fontweight="bold")
    a.set_xticks([0, 1]); a.set_xticklabels(["Pred. legit", "Pred. fraud"]); a.set_yticks([0, 1])
    a.set_yticklabels(["Actual legit", "Actual fraud"]); a.set_title(name, fontsize=11); a.grid(False)
savefig(fig, "fig12_confusion_matrices.png")

fig, axes = plt.subplots(1, 3, figsize=(18, 4.6))
for a, fs in zip(axes[:2], ["full", "no_balance"]):
    for name in MODEL_NAMES:
        c = pd.DataFrame(RESULTS[f"{fs}|{name}"]["test_curve"])
        a.plot(c.recall, c.precision, color=MC[name], lw=2, label=name)
    a.set_xlabel("Recall"); a.set_ylabel("Precision"); a.set_xlim(0, 1.02); a.set_ylim(0, 1.02)
    a.set_title(f"Precision-recall: {'all features' if fs == 'full' else 'no balance features'}")
axes[0].legend(fontsize=8)
fi = pd.DataFrame(RESULTS[f"full|{BEST}"]["importance"]).sort_values("importance")
axes[2].barh(fi.feature, fi.importance, color=LEGIT); axes[2].set_title(f"Feature importance: {BEST}")
savefig(fig, "fig13_14_pr_curves_importance.png")""")
P(r"""# Reload the SAVED best model from Google Drive and re-score the test set live (no retraining)
with timed("10b Live re-scoring of saved model"):
    best_drive = P_("models", "spark", slug(BEST, "full"))
    copy_to_drive(best_drive, P_("models", "spark", "best_model"))
    local_copy = L_("models", "reloaded_best")
    shutil.rmtree(local_copy, ignore_errors=True); shutil.copytree(best_drive, local_copy)
    reloaded = PipelineModel.load(local_copy)
    thr = RESULTS[f"full|{BEST}"]["threshold"]
    t0 = time.time()
    scored = with_score(reloaded.transform(test)).withColumn("predicted", (F.col("score") >= thr).cast("int"))
    live = scored.groupBy(F.col("isFraud").alias("actual"), "predicted").count().toPandas()
    g = lambda a, p: int(live[(live.actual == a) & (live.predicted == p)]["count"].sum())
    live_m = counts_to_metrics(g(1, 1), g(0, 1), g(0, 0), g(1, 0), thr)
    print(f"Re-scored {SPLIT_SIZES['test']['0'] + SPLIT_SIZES['test']['1']:,} test transactions in {time.time()-t0:.1f}s")
    print(f"Live confusion: TP={live_m['tp']:,}  FP={live_m['fp']:,}  FN={live_m['fn']:,}  TN={live_m['tn']:,}")
    check(live_m["tp"] == int(b.tp) and live_m["fp"] == int(b.fp), "Reloaded model reproduces the stored test results exactly")
    PRED_BY_TYPE = (scored.groupBy("type", F.col("isFraud").alias("actual"), "predicted").count()
                          .withColumn("model", F.lit(BEST)).orderBy("type", "actual", "predicted"))
    print("Model predictions vs ACTUAL fraud labels, by type (test split):")
    PRED_BY_TYPE.show()
    card = {"best_model": BEST, "selection_metric": "validation PR-AUC", "threshold": thr, "features": FULL_FEATURES,
            "best_model_no_balance_features": BEST_NB, "threshold_no_balance": RESULTS[f"no_balance|{BEST_NB}"]["threshold"],
            "no_balance_features": NO_BALANCE_FEATURES, "class_weights": {"w_pos": W_POS, "w_neg": W_NEG},
            "split_sizes": SPLIT_SIZES, "implementation": "PySpark MLlib (Google Colab)", "spark_version": spark.version}
    json.dump(card, open(P_("models", "spark", "model_card.json"), "w"), indent=2)
    print("Model card saved:", P_("models", "spark", "model_card.json"))""")
M(r"""**Explaining the actual output:**
* **Accuracy is ≥ 0.99 for every model**, even the weakest, which is why it is not used to choose. The **best model is chosen on validation PR-AUC**, so the test set never influences the choice.
* **Confusion matrices:** rows are the *actual* labels, columns the *model's predictions*. Bottom-left = **missed frauds (FN)**, top-right = **false alarms (FP)**.
* **Threshold 0.5 vs tuned:** with class weights, scores are pushed upwards, so at 0.5 the models raise many more false alarms. The validation-tuned threshold is a much better operating point.
* **Overfitting check:** a small train–test PR-AUC gap means the model generalises; a large gap (typical for Random Forest *without* balance features) means it memorises noise.
* **Live re-scoring:** the model was loaded from Google Drive and scored all 553,414 test rows in seconds with identical results, which proves the saved model works.
* **Ablation:** without balance features, recall drops to about one third. The near-perfect full-feature result relies on PaySim's balance signature and is an **upper bound** for this synthetic data, not a real-world promise.""")

# ------------------------------------------------------------------ SECTION 11
M(r"""---
# 11. Power BI Data Export
**What this section does:** writes the **Power BI data model** produced by Spark to `My Drive/FraudLens_AI/04_Datasets_and_Artifacts/Dashboard_Data/`. Every table is written as one clean CSV, plus a Parquet copy in `Dashboard_Data/parquet/`. The section then **verifies that the files will import correctly** (types, keys, relationships, totals), writes `03_Integrated_System/Power_BI/power_query.m` and `expected_values.md`, rebuilds the HTML twin dashboard, and runs the project's automated tests.

**Why it is necessary:** Power BI Desktop runs on your Windows computer, not in Colab. Spark condenses 6.36M rows into a compact **star schema** (an 11,720-row fact table with additive measures plus dimensions), so every DAX total stays exact and the report stays fast.

**Expected output:** 17 tables written; ✅ for column schemas, unique dimension keys, fact keys found in every dimension (so relationships will work), fact total = 6,362,620, fraud = 8,213, and no scientific notation.""")
P(r"""PBI = DASHBOARD_DATA; PBQ = os.path.join(DASHBOARD_DATA, "parquet")
def export(sdf, name):
    write_single_csv(sdf, os.path.join(PBI, f"{name}.csv"), os.path.join(PBQ, f"{name}.parquet"))
    print(f"  ✔ {name}")

with timed("11 Power BI Data Export"):
    marker = os.path.join(PBI, "_exported_by_spark.json")
    if done(marker) and DEMO_MODE:
        print("Power BI files already exported by Spark (DEMO_MODE): skipping export, running verification only.")
    else:
        print("Exporting tables:")
        export(df.groupBy("step", "type", "isFraud", "isFlaggedFraud", "amount_bucket", "dest_type")
                 .agg(F.count("*").alias("txn_count"), F.sum("amount").alias("total_amount"),
                      F.sum("oldbalanceOrg").alias("sum_oldbalanceOrg"), F.sum("newbalanceOrig").alias("sum_newbalanceOrig"),
                      F.sum("oldbalanceDest").alias("sum_oldbalanceDest"), F.sum("newbalanceDest").alias("sum_newbalanceDest"),
                      F.sum("orig_emptied").alias("orig_emptied_count"), F.sum("orig_error_flag").alias("orig_error_count"),
                      F.sum("dest_zero_both").alias("dest_zero_both_count"))
                 .orderBy("step", "type", "isFraud"), "fact_transactions_agg")
        export(df.select("step", "day", "hour_of_day").distinct()
                 .withColumn("week", (F.floor((F.col("day") - 1) / 7) + 1).cast("int")).orderBy("step"), "dim_time")
        export(spark.createDataFrame([(t, i + 1, int(t in FRAUD_PRONE_TYPES)) for i, t in enumerate(TRANSACTION_TYPES)],
                                     "type string, type_order int, is_fraud_prone int"), "dim_type")
        export(spark.createDataFrame([(l, i + 1, float(lo), None if hi is None else float(hi)) for i, (l, lo, hi) in enumerate(AMOUNT_BUCKETS)],
                                     "amount_bucket string, bucket_order int, lower_bound double, upper_bound double"), "dim_amount_bucket")
        export(spark.createDataFrame([(0, "Legitimate"), (1, "Fraud")], "isFraud int, fraud_status string"), "dim_fraud_status")
        export(df.filter("isFraud = 1").withColumn("fraud_id", F.row_number().over(Window.orderBy("step", F.desc("amount"), "type")))
                 .select("fraud_id", "step", "day", "hour_of_day", "type", "amount", "amount_bucket", "oldbalanceOrg",
                         "newbalanceOrig", "oldbalanceDest", "newbalanceDest", "orig_balance_diff", "dest_balance_diff",
                         "error_balance_orig", "error_balance_dest", "orig_emptied", "dest_zero_both", "isFlaggedFraud"),
               "fraud_transactions")
        for q, name in [("q01_overall_kpis", "kpi_summary"), ("q02_by_type", "type_summary"), ("q03_by_step", "time_summary"),
                        ("q07_suspicious_patterns", "suspicious_patterns"), ("q11_join_destination_concentration", "dest_fraud_concentration")]:
            export(SQL[q], name)
        export(spark.createDataFrame(EDA["balance"]), "balance_patterns")
        mm = METRICS[["model", "feature_set", "split", "threshold_type", "threshold", "accuracy", "precision", "recall", "f1",
                      "roc_auc", "pr_auc", "tp", "fp", "tn", "fn", "train_pr_auc", "validation_pr_auc"]]
        export(spark.createDataFrame(mm.astype({c: "int64" for c in ["tp", "fp", "tn", "fn"]})), "model_metrics")
        cm_rows = []
        for _, r in METRICS[METRICS.threshold_type == "tuned_on_validation"].iterrows():
            cm_rows += [(r.model, r.feature_set, "Fraud", "Fraud", int(r.tp)), (r.model, r.feature_set, "Legitimate", "Fraud", int(r.fp)),
                        (r.model, r.feature_set, "Legitimate", "Legitimate", int(r.tn)), (r.model, r.feature_set, "Fraud", "Legitimate", int(r.fn))]
        export(spark.createDataFrame(cm_rows, "model string, feature_set string, actual_label string, predicted_label string, count long"), "confusion_matrix")
        export(spark.createDataFrame([(r["model"], r["feature_set"], i["feature"], i["importance"], i["rank"]) for r in RESULTS.values() for i in r["importance"]],
                                     "model string, feature_set string, feature string, importance double, rank int"), "feature_importance")
        export(spark.createDataFrame([(r["model"], r["feature_set"], c["threshold"], c["precision"], c["recall"], c["fpr"], c["recall"])
                                      for r in RESULTS.values() for c in r["test_curve"]],
                                     "model string, feature_set string, threshold double, precision double, recall double, fpr double, tpr double"), "model_curves")
        export(PRED_BY_TYPE.select("type", "actual", "predicted", "count", "model"), "predictions_by_type")
        json.dump({"exported": time.strftime("%Y-%m-%d %H:%M:%S"), "spark": spark.version}, open(marker, "w"))
    print("Files in", PBI, ":", sorted(f for f in os.listdir(PBI) if f.endswith(".csv")))""")
P(r"""# Verify that every table will import into Power BI correctly (Power Query types, keys, relationships, totals)
POWERBI_SCHEMA = {
 "fact_transactions_agg": {"step": "int", "type": "text", "isFraud": "int", "isFlaggedFraud": "int", "amount_bucket": "text", "dest_type": "text",
     "txn_count": "int", "total_amount": "num", "sum_oldbalanceOrg": "num", "sum_newbalanceOrig": "num", "sum_oldbalanceDest": "num",
     "sum_newbalanceDest": "num", "orig_emptied_count": "int", "orig_error_count": "int", "dest_zero_both_count": "int"},
 "dim_time": {"step": "int", "day": "int", "hour_of_day": "int", "week": "int"},
 "dim_type": {"type": "text", "type_order": "int", "is_fraud_prone": "int"},
 "dim_amount_bucket": {"amount_bucket": "text", "bucket_order": "int", "lower_bound": "num", "upper_bound": "num"},
 "dim_fraud_status": {"isFraud": "int", "fraud_status": "text"},
 "fraud_transactions": {"fraud_id": "int", "step": "int", "day": "int", "hour_of_day": "int", "type": "text", "amount": "num", "amount_bucket": "text",
     "oldbalanceOrg": "num", "newbalanceOrig": "num", "oldbalanceDest": "num", "newbalanceDest": "num", "orig_balance_diff": "num",
     "dest_balance_diff": "num", "error_balance_orig": "num", "error_balance_dest": "num", "orig_emptied": "int", "dest_zero_both": "int", "isFlaggedFraud": "int"},
 "suspicious_patterns": {"pattern": "text", "matching_txns": "int", "matching_fraud": "int", "fraud_rate_pct": "num", "fraud_coverage_pct": "num"},
 "balance_patterns": {"type": "text", "isFraud": "int", "txn_count": "int", "avg_amount": "num", "avg_oldbalanceOrg": "num", "avg_orig_balance_diff": "num",
     "avg_dest_balance_diff": "num", "pct_orig_emptied": "num", "pct_dest_zero_both": "num", "pct_orig_error": "num", "pct_dest_error": "num"},
 "model_metrics": {"model": "text", "feature_set": "text", "split": "text", "threshold_type": "text", "threshold": "num", "accuracy": "num", "precision": "num",
     "recall": "num", "f1": "num", "roc_auc": "num", "pr_auc": "num", "tp": "int", "fp": "int", "tn": "int", "fn": "int", "train_pr_auc": "num", "validation_pr_auc": "num"},
 "confusion_matrix": {"model": "text", "feature_set": "text", "actual_label": "text", "predicted_label": "text", "count": "int"},
 "feature_importance": {"model": "text", "feature_set": "text", "feature": "text", "importance": "num", "rank": "int"},
 "model_curves": {"model": "text", "feature_set": "text", "threshold": "num", "precision": "num", "recall": "num", "fpr": "num", "tpr": "num"},
 "predictions_by_type": {"type": "text", "actual": "int", "predicted": "int", "count": "int", "model": "text"},
}

def verify_powerbi_folder(folder):
    T = {}
    for name, cols in POWERBI_SCHEMA.items():
        path = os.path.join(folder, f"{name}.csv")
        raw_text = open(path, encoding="utf-8").read()
        t = pd.read_csv(path)
        T[name] = t
        check(list(t.columns) == list(cols), f"{name}: {len(t):,} rows, columns match the Power Query schema")
        for c, kind in cols.items():
            if kind == "int":
                assert pd.api.types.is_integer_dtype(t[c]), f"{name}.{c} is not a whole number"
            elif kind == "num":
                assert pd.api.types.is_numeric_dtype(t[c]), f"{name}.{c} is not numeric"
        assert "E+" not in raw_text and "E-" not in raw_text, f"{name} contains scientific notation"
        assert not {"nameOrig", "nameDest"} & set(t.columns), "identifiers must not be exported"
    f_ = T["fact_transactions_agg"]
    for dim, key in [("dim_time", "step"), ("dim_type", "type"), ("dim_amount_bucket", "amount_bucket"), ("dim_fraud_status", "isFraud")]:
        check(T[dim][key].is_unique and set(f_[key]) <= set(T[dim][key]),
              f"relationship fact_transactions_agg[{key}] -> {dim}[{key}]: keys unique, every fact key found")
    check(set(T["fraud_transactions"].step) <= set(T["dim_time"].step), "relationship fraud_transactions[step] -> dim_time[step]")
    check(int(f_.txn_count.sum()) == 6_362_620, "Fact table total = 6,362,620 transactions (no rows lost)")
    check(int(f_[f_.isFraud == 1].txn_count.sum()) == 8213 and len(T["fraud_transactions"]) == 8213, "Fraud = 8,213 in fact and detail tables")
    k_ = pd.read_csv(os.path.join(folder, "kpi_summary.csv")).iloc[0]
    check(abs(f_.total_amount.sum() - k_.total_amount) / k_.total_amount < 1e-9, "Fact total amount = Spark SQL KPI total amount")
    return T

with timed("11b Power BI import verification"):
    PBI_TABLES = verify_powerbi_folder(PBI)
    print(f"\nParquet copies: {len(glob.glob(os.path.join(PBQ, '*.parquet')))} files in {PBQ}")""")
P(r"""# Power Query script + expected DAX values for checking the report in Power BI Desktop
PQ = {"int": "Int64.Type", "num": "type number", "text": "type text"}
with open(os.path.join(POWERBI_DOCS, "power_query.m"), "w") as fh:
    fh.write("// Power Query (M). Create a Text parameter DataFolder = Windows path of data\\powerbi\\ WITH trailing backslash.\n"
             "// New Source > Blank Query > Advanced Editor > paste one block > rename the query to the name in the comment.\n\n")
    for name, cols in POWERBI_SCHEMA.items():
        types = ", ".join(f'{{"{c}", {PQ[k]}}}' for c, k in cols.items())
        fh.write(f"// ===== Query name: {name}\nlet\n    Source = Csv.Document(File.Contents(DataFolder & \"{name}.csv\"), "
                 f"[Delimiter = \",\", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),\n"
                 f"    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),\n"
                 f"    Typed = Table.TransformColumnTypes(Promoted, {{{types}}}, \"en-US\")\nin\n    Typed\n\n")
f_ = PBI_TABLES["fact_transactions_agg"]; tot, fr = f_.txn_count.sum(), f_[f_.isFraud == 1].txn_count.sum()
amt, famt = f_.total_amount.sum(), f_[f_.isFraud == 1].total_amount.sum()
lines = ["# Expected values for the DAX measures (no filters)", "", "Generated in Colab from the Spark export. Power BI cards must show exactly these values.", "",
         "| Measure | Expected |", "|---|---|", f"| Total Transactions | {tot:,} |", f"| Fraud Transactions | {fr:,} |",
         f"| Legitimate Transactions | {tot - fr:,} |", f"| Fraud Rate | {100 * fr / tot:.4f} % |", f"| Total Transaction Amount | {amt:,.2f} |",
         f"| Average Transaction Amount | {amt / tot:,.2f} |", f"| Fraud Amount | {famt:,.2f} |", f"| Fraud Amount Share | {100 * famt / amt:.4f} % |",
         f"| Flagged Transactions | {f_[f_.isFlaggedFraud == 1].txn_count.sum():,} |", "", "| type | Transactions | Fraud | Fraud Rate |", "|---|---|---|---|"]
for t_name, g_ in f_.groupby("type"):
    a1, b1 = g_.txn_count.sum(), g_[g_.isFraud == 1].txn_count.sum()
    lines.append(f"| {t_name} | {a1:,} | {b1:,} | {100 * b1 / a1:.4f} % |")
lines += ["", "| model | feature_set | Precision | Recall | F1 | PR-AUC | FN | FP |", "|---|---|---|---|---|---|---|---|"]
for _, r in METRICS[METRICS.threshold_type == "tuned_on_validation"].iterrows():
    lines.append(f"| {r.model} | {r.feature_set} | {r.precision:.4f} | {r.recall:.4f} | {r.f1:.4f} | {r.pr_auc:.4f} | {int(r.fn)} | {int(r.fp)} |")
open(os.path.join(POWERBI_DOCS, "expected_values.md"), "w").write("\n".join(lines) + "\n")
print(open(os.path.join(POWERBI_DOCS, "expected_values.md")).read())""")
P(r"""# Rebuild the interactive HTML twin dashboard and run the project's automated tests (needs the project bundle)
if os.path.exists(P_("dashboard", "build_dashboard.py")):
    print(sh(f'cd "{PROJECT}" && {sys.executable} dashboard/build_dashboard.py'))
    print(sh(f'cd "{PROJECT}" && {sys.executable} -m pip install -q pytest > /dev/null; '
             f'{sys.executable} -m pytest -q -p no:cacheprovider tests/test_outputs.py tests/test_consistency.py 2>&1 | tail -15'))
else:
    print("Project bundle not found: HTML dashboard and tests skipped.")""")
M(r"""**Explaining the actual output:**
* Every table passed the **Power Query schema check** (same columns and types `powerbi/power_query.m` declares), so Power BI will load them without type errors.
* **Relationship checks:** every key in the fact table exists in its dimension, and dimension keys are unique. The *many-to-one* relationships in `powerbi/data_model.md` will therefore work, and no row falls into a "(Blank)" category.
* **Totals:** the fact table sums to exactly 6,362,620 transactions and 8,213 frauds, the same as Spark SQL, so Power BI KPIs will agree with Spark.
* `expected_values.md` lists the numbers your Power BI cards must show.
* The **tests** compare these Spark results with the independent reference run shipped in the bundle (`tests/test_consistency.py`). `passed` means Spark reproduced every descriptive result.
* `dashboard/fraud_dashboard.html` is rebuilt from the Spark output. Use it as a backup during the demo.""")

M(r"""---
## 11c · Integration: export the ML feature inputs (Spark → Machine Learning project)
**What this section does:** computes, with **Spark Window functions**, each destination account's *history from earlier steps* (how many transactions it had received, how much, and when last). Spark writes it to `04_Datasets_and_Artifacts/Processed_Datasets/dest_step_history.parquet`. The ML notebook (`02_Machine_Learning.ipynb`) loads this file for its sequence-anomaly features, and checks that it matches the shared Python definition (`fraud_assistant.features.destination_step_history`).

**Why it is necessary:** it is the hand-over point between the Big Data and the Machine Learning projects. The heavy, account-level windowing over all 6.36M rows is done by Spark, once.

**Leakage rule:** only **strictly earlier steps** count (`rangeBetween(unboundedPreceding, -1)` on `step`), because the order of transactions within the same hour is unknown. No label is used.

**Expected output:** about 6.05M `(nameDest, step)` rows, and ✅ for the brute-force check on random destinations.""")
P(r"""with timed("11c ML feature export"):
    INTEGRATION_ROOT = os.path.dirname(PROJECT)                       # .../FraudLens_AI
    HIST_OUT = os.path.join(INTEGRATION_ROOT, "04_Datasets_and_Artifacts", "Processed_Datasets", "dest_step_history.parquet")
    if done(HIST_OUT) and DEMO_MODE:
        print("Destination history already exported:", HIST_OUT)
    else:
        per_step = df.groupBy("nameDest", "step").agg(F.count("*").alias("n"), F.sum("amount").alias("s"))
        w_prev = Window.partitionBy("nameDest").orderBy("step").rangeBetween(Window.unboundedPreceding, -1)
        w_lag = Window.partitionBy("nameDest").orderBy("step")
        hist_sdf = (per_step
            .withColumn("dest_prior_txn_count", F.coalesce(F.sum("n").over(w_prev), F.lit(0)).cast("double"))
            .withColumn("dest_prior_amount_sum", F.coalesce(F.sum("s").over(w_prev), F.lit(0.0)))
            .withColumn("dest_last_step", F.lag("step").over(w_lag).cast("double"))
            .select("nameDest", "step", "dest_prior_txn_count", "dest_prior_amount_sum", "dest_last_step"))
        tmp_hist = L_("dest_step_history.parquet")
        hist_sdf.repartition(8).write.mode("overwrite").parquet(tmp_hist)
        copy_to_drive(tmp_hist, HIST_OUT)
    hist_check = spark.read.parquet(HIST_OUT)
    n_hist = hist_check.count(); fact("dest_step_history_rows", n_hist)
    print(f"(nameDest, step) history rows: {n_hist:,}")
    # brute-force check on 3 random destinations: count transactions strictly before each step
    # brute-force check: count, amount and last step from strictly earlier steps, for 5 destinations with several steps
    multi = hist_check.groupBy("nameDest").count().filter("count >= 3")
    sample_dests = [r["nameDest"] for r in multi.sample(False, 0.01, SEED).limit(5).collect()]
    for d in sample_dests:
        rows_ = df.filter(F.col("nameDest") == d).select("step", "amount").toPandas()
        got = hist_check.filter(F.col("nameDest") == d).toPandas().set_index("step")
        for st_ in got.index:
            past = rows_[rows_.step < st_]
            assert int(got.loc[st_, "dest_prior_txn_count"]) == len(past), (d, st_, "count")
            assert abs(float(got.loc[st_, "dest_prior_amount_sum"]) - float(past.amount.sum())) < 1e-6 * max(1.0, float(past.amount.sum())), (d, st_, "amount")
            last_ = got.loc[st_, "dest_last_step"]
            assert (pd.isna(last_) and past.empty) or (not past.empty and int(last_) == int(past.step.max())), (d, st_, "last step")
    check(len(sample_dests) > 0, f"Spark history = brute-force (count, amount, last step; same-step rows excluded) for {sample_dests}")""")

# ------------------------------------------------------------------ SECTION 12
M(r"""---
# 12. Final Results and Conclusions
**What this section does:** summarises the verified facts from this run, lists every output file and where it is stored on Google Drive, and states the conclusions.

**Expected output:** a results table, an inventory of files on Drive, and the run log with the time of each section.""")
P(r"""with timed("12 Final Results"):
    f = RUNLOG["facts"]; bm = f.get("best_test_metrics", {})
    summary = pd.DataFrame([
        ("Rows processed by Spark", f"{f.get('rows', 0):,}"), ("Columns", f.get("columns")),
        ("Missing values / duplicate rows", f"{f.get('missing_values_total')} / {f.get('duplicate_rows')}"),
        ("Rows discarded by cleaning", f.get("rows_discarded")), ("Fraud transactions", f"{f.get('fraud_rows', 0):,}"),
        ("Fraud rate", f"{f.get('fraud_rate_pct')} %"), ("Total amount", f"{f.get('total_amount', 0):,.2f}"),
        ("Fraud amount", f"{f.get('fraud_amount', 0):,.2f}"), ("Rows used for ML (TRANSFER+CASH_OUT)", f"{f.get('ml_rows', 0):,}"),
        ("Best model (validation PR-AUC)", f.get("best_model")),
        ("Best model test precision / recall / F1", f"{bm.get('precision', 0):.4f} / {bm.get('recall', 0):.4f} / {bm.get('f1', 0):.4f}"),
        ("Best model test PR-AUC / ROC-AUC", f"{bm.get('pr_auc', 0):.4f} / {bm.get('roc_auc', 0):.4f}"),
        ("Frauds caught / missed / false alarms", f"{int(bm.get('tp', 0)):,} / {int(bm.get('fn', 0))} / {int(bm.get('fp', 0))}"),
        ("Best model without balance features", f.get("best_model_no_balance")),
        ("Spark / cores / driver memory", f"{f.get('spark_version')} / {f.get('cpu_cores')} / {f.get('driver_memory_gb')} GB")],
        columns=["Result", "Value"])
    display(summary)
    print("\nOutput files on Google Drive:")
    for folder, what in [("01_Big_Data_Project/data/processed", "clean Parquet + EDA aggregates"),
                         ("04_Datasets_and_Artifacts/Dashboard_Data", "Power BI tables (CSV + parquet/)"),
                         ("04_Datasets_and_Artifacts/Processed_Datasets", "dest_step_history.parquet → ML project"),
                         ("01_Big_Data_Project/models/spark", "saved MLlib PipelineModels, results, model card"),
                         ("01_Big_Data_Project/reports/figures", "EDA and ML figures"),
                         ("01_Big_Data_Project/reports/spark_sql_results", "Spark SQL query results + queries.sql"),
                         ("03_Integrated_System/Power_BI", "Power BI guide, DAX, Power Query, expected values"),
                         ("01_Big_Data_Project/dashboard", "interactive HTML twin dashboard")]:
        p = os.path.join(INTEGRATION_ROOT, folder)
        if os.path.exists(p):
            size = sum(os.path.getsize(os.path.join(dp, fn)) for dp, _, fns in os.walk(p) for fn in fns)
            n = sum(len(fns) for _, _, fns in os.walk(p))
            print(f"  📁 {PROJECT_NAME}/{folder:<28} {n:>4} files {size/1e6:8.1f} MB  {what}")
    print("\nRun log (seconds per section):")
    for s_name, v in RUNLOG["sections"].items():
        print(f"  {s_name:<40} {v['seconds']:>8.1f}s  ({v['finished']}{', demo mode' if v.get('demo_mode') else ''})")""")
M(r"""## Conclusions
1. **Big data processing:** Spark loaded, profiled, cleaned and enriched all **6,362,620 transactions** with **no row lost**, stored them as partitioned Parquet, and answered 12 Spark SQL queries, including two joins.
2. **Where fraud happens:** only **TRANSFER and CASH_OUT**. Fraud is constant over time, so at night up to about **22 %** of transactions are fraud; the fraud rate also grows with the amount.
3. **How fraud happens:** fraudsters **empty the account**: in 97.6 % of frauds the amount equals the whole origin balance. The simulator's built-in rule catches only 0.19 % of fraud.
4. **Machine learning:** with class weights and a validation-tuned threshold, the selected MLlib model detects almost all test fraud with very few false alarms.
5. **Honest caveat:** without balance features, performance drops to about one third recall. PaySim's balance signature makes this dataset easier than real life, so the full-feature result is an **upper bound**.
6. **Communication:** Spark exported a verified star schema that powers the **Power BI dashboard** on Windows (see `03_Integrated_System/Power_BI/powerbi_guide.md` and `05_Documentation_and_Demo/BIG_DATA_DEMO_GUIDE.md`).

### Save the evidence
* **File › Save a copy in Drive** (or **File › Download › .ipynb**) *after* the run. This keeps all outputs inside the notebook as execution evidence.
* `reports/colab_run_log.json` holds the timings and key numbers of every run.

**Next:** run `02_Machine_Learning_Project/02_Machine_Learning.ipynb` (it uses the Section 11c export). Then open Power BI Desktop on Windows and follow `03_Integrated_System/Power_BI/powerbi_guide.md`.""")
