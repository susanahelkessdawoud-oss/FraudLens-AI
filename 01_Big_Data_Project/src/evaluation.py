"""Phase 4D - model evaluation with Spark (metrics, confusion matrix, curves)."""
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from pyspark.ml.functions import vector_to_array
from pyspark.sql import functions as F

THRESHOLDS = [round(0.01 * i, 2) for i in range(1, 100)]


def with_score(pred_df):
    """Fraud probability p(fraud) as a plain double column `score`."""
    return pred_df.withColumn("score", vector_to_array(F.col("probability")).getItem(1))


def confusion_at_thresholds(scored, thresholds=THRESHOLDS):
    """TP/FP/TN/FN for every threshold in ONE distributed pass (one aggregation)."""
    aggs = []
    for i, t in enumerate(thresholds):
        pred = F.col("score") >= t
        pos = F.col("label") == 1.0
        aggs += [F.sum((pred & pos).cast("long")).alias(f"tp_{i}"),
                 F.sum((pred & ~pos).cast("long")).alias(f"fp_{i}")]
    aggs += [F.sum((F.col("label") == 1.0).cast("long")).alias("P"), F.count("*").alias("N_all")]
    row = scored.agg(*aggs).first()
    P, N = row["P"], row["N_all"] - row["P"]
    out = []
    for i, t in enumerate(thresholds):
        tp, fp = row[f"tp_{i}"], row[f"fp_{i}"]
        out.append(metrics_from_counts(tp, fp, N - fp, P - tp, threshold=t))
    return out


def metrics_from_counts(tp, fp, tn, fn, threshold=None):
    total = tp + fp + tn + fn
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"threshold": threshold, "tp": tp, "fp": fp, "tn": tn, "fn": fn,
            "accuracy": (tp + tn) / total, "precision": precision, "recall": recall, "f1": f1,
            "fpr": fp / (fp + tn) if fp + tn else 0.0}


def best_threshold(curve):
    """Threshold maximising F1 (chosen on the VALIDATION split only)."""
    return max(curve, key=lambda m: m["f1"])["threshold"]


def auc_metrics(pred_df):
    roc = BinaryClassificationEvaluator(labelCol="label", rawPredictionCol="rawPrediction",
                                        metricName="areaUnderROC").evaluate(pred_df)
    pr = BinaryClassificationEvaluator(labelCol="label", rawPredictionCol="rawPrediction",
                                       metricName="areaUnderPR").evaluate(pred_df)
    return {"roc_auc": roc, "pr_auc": pr}


def evaluate(pred_df, threshold):
    scored = with_score(pred_df)
    m = confusion_at_thresholds(scored, [threshold])[0]
    m.update(auc_metrics(pred_df))
    return m
