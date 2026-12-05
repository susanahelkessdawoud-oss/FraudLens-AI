"""Phase 4C/4D - train, tune the threshold, evaluate and save Spark MLlib models.

Run (after spark_processing.py):  python src/model_training.py
Outputs:
  models/spark/<model>/            saved PipelineModels (all four + ablation)
  models/spark/best_model/         copy of the selected model
  models/spark/model_card.json     selected model, threshold, features, class weights
  data/powerbi/model_metrics.csv, confusion_matrix.csv, feature_importance.csv,
  data/powerbi/model_curves.csv, predictions_by_type.csv
"""
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pyspark.ml import PipelineModel
from pyspark.ml.classification import (DecisionTreeClassifier, GBTClassifier,
                                       LogisticRegression, RandomForestClassifier)
from pyspark.sql import functions as F

import config as C
from evaluation import (auc_metrics, best_threshold, confusion_at_thresholds, evaluate,
                        with_score)
from feature_engineering import add_class_weights, add_ml_features, build_pipeline
from spark_processing import get_spark, write_single_csv


def make_classifier(name):
    common = dict(labelCol="label", weightCol="class_weight")
    if name == "Logistic Regression":
        return LogisticRegression(maxIter=100, regParam=1e-4, elasticNetParam=0.0, **common), True
    if name == "Decision Tree":
        return DecisionTreeClassifier(maxDepth=10, minInstancesPerNode=20, seed=C.SEED, **common), False
    if name == "Random Forest":
        return RandomForestClassifier(numTrees=50, maxDepth=12, subsamplingRate=0.5,
                                      featureSubsetStrategy="sqrt", seed=C.SEED, **common), False
    if name == "Gradient Boosting":
        return GBTClassifier(maxIter=60, maxDepth=5, stepSize=0.1, seed=C.SEED, **common), False
    raise ValueError(name)


def feature_importance(model, name, features):
    last = model.stages[-1]
    if name == "Logistic Regression":
        # |standardised coefficient|, normalised to sum to 1
        vals = [abs(v) for v in last.coefficients.toArray()]
    else:
        vals = list(last.featureImportances.toArray())
    s = sum(vals) or 1.0
    ranked = sorted(zip(features, [v / s for v in vals]), key=lambda x: -x[1])
    return [(name, f, float(v), i + 1) for i, (f, v) in enumerate(ranked)]


def slug(name):
    return name.lower().replace(" ", "_")


def main():
    t0 = time.time()
    spark = get_spark("FraudDetection-ML", driver_memory="6g")
    data = add_ml_features(spark.read.parquet(str(C.CLEAN_PARQUET)))
    train = data.filter("split = 'train'")
    valid = data.filter("split = 'validation'")
    test = data.filter("split = 'test'")
    (train, valid, test), weights = add_class_weights(train, [valid, test])
    for d in (train, valid, test):
        d.cache()
    sizes = {n: {int(r["label"]): r["count"] for r in d.groupBy("label").count().collect()}
             for n, d in [("train", train), ("validation", valid), ("test", test)]}
    print("Split sizes:", sizes, "\nClass weights:", weights)
    # Overlap check: the three splits must be disjoint (split is a function of nameOrig)
    assert sum(sum(v.values()) for v in sizes.values()) == data.count()

    models_dir = C.MODELS_DIR / "spark"
    models_dir.mkdir(parents=True, exist_ok=True)
    metric_rows, curve_rows, fi_rows, results = [], [], [], {}

    runs = [(n, C.FULL_FEATURES, "full") for n in C.MODEL_NAMES] + \
           [(n, C.NO_BALANCE_FEATURES, "no_balance") for n in C.MODEL_NAMES]
    for name, features, fset in runs:
        t = time.time()
        clf, scale = make_classifier(name)
        model = build_pipeline(features, clf, scale).fit(train)
        # 1) choose the threshold on VALIDATION only
        p_val = model.transform(valid)
        thr = best_threshold(confusion_at_thresholds(with_score(p_val)))
        val_auc = auc_metrics(p_val)
        # 2) final, untouched TEST evaluation
        p_test = model.transform(test)
        test_def = evaluate(p_test, 0.5)
        test_tuned = evaluate(p_test, thr)
        train_auc = auc_metrics(model.transform(train))  # overfitting check
        results[(fset, name)] = {"model": model, "threshold": thr, "val_pr_auc": val_auc["pr_auc"],
                                 "train_pr_auc": train_auc["pr_auc"], "test": test_tuned}
        for thr_type, m in [("default_0.5", test_def), ("tuned_on_validation", test_tuned)]:
            metric_rows.append((name, fset, "test", thr_type, float(m["threshold"]), m["accuracy"], m["precision"],
                                m["recall"], m["f1"], m["roc_auc"], m["pr_auc"], m["tp"], m["fp"], m["tn"], m["fn"],
                                train_auc["pr_auc"], val_auc["pr_auc"]))
        for m in confusion_at_thresholds(with_score(p_test)):
            curve_rows.append((name, fset, m["threshold"], m["precision"], m["recall"], m["fpr"], m["recall"]))
        fi_rows += [(r[0], fset) + r[1:] for r in feature_importance(model, name, features)]
        suffix = "" if fset == "full" else "_no_balance"
        model.write().overwrite().save(str(models_dir / (slug(name) + suffix)))
        print(f"[{fset}] {name}: thr={thr} test={ {k: round(v, 4) for k, v in test_tuned.items() if isinstance(v, float)} }"
              f" ({time.time() - t:.0f}s)")

    # Model selection on VALIDATION PR-AUC (never on the test set)
    best = max(C.MODEL_NAMES, key=lambda n: results[("full", n)]["val_pr_auc"])
    best_nb = max(C.MODEL_NAMES, key=lambda n: results[("no_balance", n)]["val_pr_auc"])
    results[best] = results[("full", best)]
    shutil.rmtree(models_dir / "best_model", ignore_errors=True)
    shutil.copytree(models_dir / slug(best), models_dir / "best_model")

    # Save-and-reload verification of the selected model
    reloaded = PipelineModel.load(str(models_dir / "best_model"))
    assert abs(evaluate(reloaded.transform(test), results[best]["threshold"])["f1"]
               - results[best]["test"]["f1"]) < 1e-9, "Reloaded model gives different results!"

    # Predictions vs actual labels by type (best model, test split, tuned threshold)
    pbt = (with_score(results[best]["model"].transform(test))
           .withColumn("predicted", (F.col("score") >= results[best]["threshold"]).cast("int"))
           .groupBy("type", F.col("isFraud").alias("actual"), "predicted").count()
           .withColumn("model", F.lit(best)).orderBy("type", "actual", "predicted"))

    out = C.POWERBI_DIR
    cols = ["model", "feature_set", "split", "threshold_type", "threshold", "accuracy", "precision", "recall",
            "f1", "roc_auc", "pr_auc", "tp", "fp", "tn", "fn", "train_pr_auc", "validation_pr_auc"]
    schema = ("model string, feature_set string, split string, threshold_type string, threshold double, "
              "accuracy double, precision double, recall double, f1 double, roc_auc double, pr_auc double, "
              "tp long, fp long, tn long, fn long, train_pr_auc double, validation_pr_auc double")
    write_single_csv(spark.createDataFrame(metric_rows, schema), out / "model_metrics.csv")
    cm = []
    for r in metric_rows:
        if r[3] == "tuned_on_validation":
            tp, fp, tn, fn = r[11:15]
            cm += [(r[0], r[1], "Fraud", "Fraud", tp), (r[0], r[1], "Legitimate", "Fraud", fp),
                   (r[0], r[1], "Legitimate", "Legitimate", tn), (r[0], r[1], "Fraud", "Legitimate", fn)]
    write_single_csv(spark.createDataFrame(cm, "model string, feature_set string, actual_label string, "
                                           "predicted_label string, count long"), out / "confusion_matrix.csv")
    write_single_csv(spark.createDataFrame(fi_rows, "model string, feature_set string, feature string, "
                                           "importance double, rank int"), out / "feature_importance.csv")
    write_single_csv(spark.createDataFrame(curve_rows, "model string, feature_set string, threshold double, "
                                           "precision double, recall double, fpr double, tpr double"),
                     out / "model_curves.csv")
    write_single_csv(pbt, out / "predictions_by_type.csv")

    card = {"best_model": best, "selection_metric": "validation PR-AUC", "threshold": results[best]["threshold"],
            "features": C.FULL_FEATURES, "best_model_no_balance_features": best_nb,
            "threshold_no_balance": results[("no_balance", best_nb)]["threshold"],
            "no_balance_features": C.NO_BALANCE_FEATURES, "class_weights": weights, "split_sizes": sizes,
            "runtime_seconds": round(time.time() - t0, 1)}
    with open(models_dir / "model_card.json", "w") as fh:
        json.dump(card, fh, indent=2, default=str)
    print(json.dumps(card, indent=2, default=str))
    spark.stop()


if __name__ == "__main__":
    main()
